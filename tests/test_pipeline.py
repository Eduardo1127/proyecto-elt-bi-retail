"""Pruebas automatizadas del pipeline ELT (Bronze -> Silver -> Gold -> Calidad)."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from src.data_quality import validate_and_report
from src.db import connect_db
from src.extract_load import extract_and_load
from src.generate_raw_data import RAW_DIR, generate_all
from src.transform import export_gold_csvs, run_sql_transforms

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


class TestELTPipeline(unittest.TestCase):
    def test_end_to_end_elt_and_quarantine(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_path = tmp_path / "warehouse.db"
            gold_dir = tmp_path / "gold"
            report_path = tmp_path / "reporte_calidad.md"

            # Asegura que los archivos raw existan
            if not (RAW_DIR / "ventas_pos.csv").exists():
                generate_all()

            bronze_counts = extract_and_load(raw_dir=RAW_DIR, db_path=db_path)
            self.assertGreater(bronze_counts["bronze_ventas_pos"], 3000)

            run_sql_transforms(db_path=db_path, sql_dir=SQL_DIR)
            gold_counts = export_gold_csvs(db_path=db_path, gold_dir=gold_dir)

            # Validar exportación de todos los CSV Gold
            for table_name in gold_counts:
                self.assertTrue((gold_dir / f"{table_name}.csv").exists())

            # Validar calidad y conciliación
            checks = validate_and_report(db_path=db_path, report_path=report_path)
            self.assertTrue(all(c.passed for c in checks))
            self.assertTrue(report_path.exists())

            # Verificar que los 10 casos sucios + 25 duplicados cayeron en cuarentena
            with connect_db(db_path) as conn:
                motivos = dict(
                    conn.execute(
                        """
                        SELECT motivo_rechazo, COUNT(*)
                        FROM silver_ventas_quarantine
                        GROUP BY motivo_rechazo
                        """
                    ).fetchall()
                )

            expected_reasons = {
                "SKU_NULO",
                "SKU_NO_EXISTE_EN_CATALOGO",
                "TIENDA_NO_EXISTE",
                "FECHA_INVALIDA",
                "CANTIDAD_NO_VALIDA",
                "PRECIO_NO_VALIDO",
                "DESCUENTO_INVALIDO",
                "DUPLICADO_EXACTO",
            }
            self.assertTrue(expected_reasons.issubset(motivos.keys()))
            self.assertEqual(motivos["DUPLICADO_EXACTO"], 25)

    def test_quality_gate_fails_on_broken_reconciliation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            db_path = tmp_path / "warehouse.db"
            report_path = tmp_path / "reporte_calidad.md"

            extract_and_load(raw_dir=RAW_DIR, db_path=db_path)
            run_sql_transforms(db_path=db_path, sql_dir=SQL_DIR)

            with connect_db(db_path) as conn:
                conn.execute("DELETE FROM silver_ventas WHERE rowid IN (SELECT rowid FROM silver_ventas LIMIT 1)")

            with self.assertRaises(ValueError):
                validate_and_report(db_path=db_path, report_path=report_path)


if __name__ == "__main__":
    unittest.main()
