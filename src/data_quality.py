"""Validaciones de calidad, conciliación de filas e integridad referencial."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from src.db import connect_db

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "warehouse.db"
REPORT_PATH = BASE_DIR / "docs" / "reporte_calidad.md"


@dataclass(frozen=True)
class QualityCheckResult:
    name: str
    passed: bool
    detail: str


def _scalar(conn: sqlite3.Connection, query: str) -> int | float:
    row = conn.execute(query).fetchone()
    return 0 if row is None or row[0] is None else row[0]


def run_quality_checks(db_path: Path = DB_PATH) -> tuple[list[QualityCheckResult], dict[str, object]]:
    """Ejecuta controles de conciliación, integridad referencial y consistencia financiera."""
    results: list[QualityCheckResult] = []

    with connect_db(db_path) as conn:
        # 1. Conciliación Ventas: Bronze == Silver + Cuarentena
        b_ventas = int(_scalar(conn, "SELECT COUNT(*) FROM bronze_ventas_pos"))
        s_ventas = int(_scalar(conn, "SELECT COUNT(*) FROM silver_ventas"))
        q_ventas = int(_scalar(conn, "SELECT COUNT(*) FROM silver_ventas_quarantine"))
        results.append(
            QualityCheckResult(
                name="Conciliación Ventas (Bronze = Silver + Cuarentena)",
                passed=(b_ventas == s_ventas + q_ventas and s_ventas > 0),
                detail=f"Bronze={b_ventas}, Silver={s_ventas}, Cuarentena={q_ventas}",
            )
        )

        # 2. Conciliación Inventario: Bronze == Silver + Cuarentena
        b_inv = int(_scalar(conn, "SELECT COUNT(*) FROM bronze_inventario_diario"))
        s_inv = int(_scalar(conn, "SELECT COUNT(*) FROM silver_inventario"))
        q_inv = int(_scalar(conn, "SELECT COUNT(*) FROM silver_inventario_quarantine"))
        results.append(
            QualityCheckResult(
                name="Conciliación Inventario (Bronze = Silver + Cuarentena)",
                passed=(b_inv == s_inv + q_inv and s_inv > 0),
                detail=f"Bronze={b_inv}, Silver={s_inv}, Cuarentena={q_inv}",
            )
        )

        # 3. Unicidad de llaves primarias en Dimensiones Gold
        dup_prod = int(_scalar(conn, "SELECT COUNT(*) - COUNT(DISTINCT sku) FROM gold_dim_productos"))
        dup_tda = int(_scalar(conn, "SELECT COUNT(*) - COUNT(DISTINCT id_tienda) FROM gold_dim_tiendas"))
        dup_cal = int(_scalar(conn, "SELECT COUNT(*) - COUNT(DISTINCT fecha) FROM gold_dim_calendario"))
        results.append(
            QualityCheckResult(
                name="Unicidad de llaves primarias en Dimensiones",
                passed=(dup_prod == 0 and dup_tda == 0 and dup_cal == 0),
                detail=f"Duplicados -> productos={dup_prod}, tiendas={dup_tda}, calendario={dup_cal}",
            )
        )

        # 4. Integridad referencial en Hechos (sin huérfanos)
        orphan_sku = int(
            _scalar(
                conn,
                """
                SELECT COUNT(*) FROM gold_fact_ventas f
                LEFT JOIN gold_dim_productos p ON f.sku = p.sku
                WHERE p.sku IS NULL
                """,
            )
        )
        orphan_tda = int(
            _scalar(
                conn,
                """
                SELECT COUNT(*) FROM gold_fact_ventas f
                LEFT JOIN gold_dim_tiendas t ON f.id_tienda = t.id_tienda
                WHERE t.id_tienda IS NULL
                """,
            )
        )
        orphan_cal = int(
            _scalar(
                conn,
                """
                SELECT COUNT(*) FROM gold_fact_ventas f
                LEFT JOIN gold_dim_calendario c ON f.fecha = c.fecha
                WHERE c.fecha IS NULL
                """,
            )
        )
        results.append(
            QualityCheckResult(
                name="Integridad referencial en gold_fact_ventas",
                passed=(orphan_sku == 0 and orphan_tda == 0 and orphan_cal == 0),
                detail=f"Huérfanos -> sku={orphan_sku}, tienda={orphan_tda}, fecha={orphan_cal}",
            )
        )

        # 5. Consistencia financiera en Gold Ventas
        bad_fin = int(
            _scalar(
                conn,
                """
                SELECT COUNT(*) FROM gold_fact_ventas
                WHERE venta_neta IS NULL
                   OR venta_neta <= 0
                   OR costo_total < 0
                   OR ABS((venta_bruta - descuento_monto) - venta_neta) > 0.01
                """,
            )
        )
        results.append(
            QualityCheckResult(
                name="Consistencia financiera (venta_neta > 0, cuadre aritmético)",
                passed=(bad_fin == 0),
                detail=f"Registros con anomalía financiera={bad_fin}",
            )
        )

        # Métricas de resumen para el reporte
        kpis = conn.execute(
            """
            SELECT
                COUNT(DISTINCT id_ticket) AS tickets,
                ROUND(SUM(venta_neta), 2) AS venta_neta_total,
                ROUND(SUM(margen_bruto), 2) AS margen_total
            FROM gold_fact_ventas
            """
        ).fetchone()

        quarantine_breakdown = conn.execute(
            """
            SELECT dataset, motivo_rechazo, total_registros
            FROM gold_kpi_resumen_calidad
            WHERE estado = 'RECHAZADO'
            ORDER BY dataset, total_registros DESC
            """
        ).fetchall()

    summary = {
        "bronze_ventas": b_ventas,
        "silver_ventas": s_ventas,
        "quarantine_ventas": q_ventas,
        "bronze_inventario": b_inv,
        "silver_inventario": s_inv,
        "quarantine_inventario": q_inv,
        "tickets": int(kpis[0] or 0),
        "venta_neta_total": float(kpis[1] or 0.0),
        "margen_total": float(kpis[2] or 0.0),
        "quarantine_breakdown": quarantine_breakdown,
    }
    return results, summary


def write_quality_report(
    results: list[QualityCheckResult],
    summary: dict[str, object],
    report_path: Path = REPORT_PATH,
) -> None:
    """Genera un reporte Markdown con los resultados de la última ejecución."""
    report_path.parent.mkdir(parents=True, exist_ok=True)
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines = [
        "# Reporte de Calidad de Datos y Conciliación ELT",
        "",
        f"- **Última ejecución:** {now_str}",
        f"- **Estado general:** {'APROBADO' if all(r.passed for r in results) else 'CON ERRORES'}",
        "",
        "## Controles Automáticos",
        "",
        "| Control | Estado | Detalle |",
        "|---|---|---|",
    ]
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        lines.append(f"| {r.name} | {status} | {r.detail} |")

    lines.extend(
        [
            "",
            "## Resumen Ejecutivo (Capa Gold)",
            "",
            f"- **Tickets válidos:** {summary['tickets']:,}",
            f"- **Venta neta total:** ${summary['venta_neta_total']:,.2f}",
            f"- **Margen bruto total:** ${summary['margen_total']:,.2f}",
            "",
            "## Desglose de Registros en Cuarentena",
            "",
            "| Dataset | Motivo de rechazo | Registros |",
            "|---|---|---:|",
        ]
    )
    for dataset, motivo, count in summary["quarantine_breakdown"]:  # type: ignore[union-attr]
        lines.append(f"| {dataset} | `{motivo}` | {count} |")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def validate_and_report(
    db_path: Path = DB_PATH,
    report_path: Path = REPORT_PATH,
) -> list[QualityCheckResult]:
    """Ejecuta controles, escribe el reporte y falla si algún control crítico no pasa."""
    results, summary = run_quality_checks(db_path=db_path)
    write_quality_report(results, summary, report_path=report_path)

    failed = [r for r in results if not r.passed]
    if failed:
        msgs = "; ".join(f"{r.name} ({r.detail})" for r in failed)
        raise ValueError(f"Fallaron controles de calidad de datos: {msgs}")
    return results


if __name__ == "__main__":
    checks = validate_and_report()
    print("Controles de calidad de datos:")
    for c in checks:
        print(f"  [{'PASS' if c.passed else 'FAIL'}] {c.name} -> {c.detail}")
    print(f"Reporte generado en: {REPORT_PATH}")
