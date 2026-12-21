"""Ejecutor de transformaciones SQL (Silver y Gold) y exportador para Power BI."""

from __future__ import annotations

from pathlib import Path
import pandas as pd

from src.db import connect_db

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "warehouse.db"
SQL_DIR = BASE_DIR / "sql"
GOLD_DIR = BASE_DIR / "data" / "gold"

GOLD_TABLES = [
    "gold_dim_productos",
    "gold_dim_tiendas",
    "gold_dim_calendario",
    "gold_fact_ventas",
    "gold_fact_inventario",
    "gold_kpi_resumen_calidad",
]


def run_sql_transforms(db_path: Path = DB_PATH, sql_dir: Path = SQL_DIR) -> None:
    """Ejecuta en orden los scripts SQL de Silver y Gold sobre SQLite."""
    sql_files = [
        sql_dir / "01_silver_transform.sql",
        sql_dir / "02_gold_model.sql",
    ]
    with connect_db(db_path) as conn:
        for sql_file in sql_files:
            if not sql_file.exists():
                raise FileNotFoundError(f"No se encontró el script SQL: {sql_file}")
            conn.executescript(sql_file.read_text(encoding="utf-8"))


def export_gold_csvs(db_path: Path = DB_PATH, gold_dir: Path = GOLD_DIR) -> dict[str, int]:
    """Exporta todas las tablas Gold a CSV UTF-8 BOM para consumo directo en Power BI."""
    gold_dir.mkdir(parents=True, exist_ok=True)
    exported: dict[str, int] = {}

    with connect_db(db_path) as conn:
        for table_name in GOLD_TABLES:
            df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
            out_path = gold_dir / f"{table_name}.csv"
            df.to_csv(out_path, index=False, encoding="utf-8-sig")
            exported[table_name] = len(df)

    return exported


if __name__ == "__main__":
    run_sql_transforms()
    counts = export_gold_csvs()
    print("Transformaciones Silver/Gold ejecutadas y exportadas a data/gold/:")
    for table, count in counts.items():
        print(f"  - {table}.csv: {count} filas")
