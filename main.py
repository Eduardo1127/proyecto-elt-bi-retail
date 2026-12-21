"""Orquestador principal del pipeline ELT de Autoservicio.

Uso:
    python main.py                  # Ejecuta Extract/Load -> SQL Silver/Gold -> Export CSV -> Calidad
    python main.py --regenerate-raw # Regenera primero los CSV crudos y luego corre todo el ELT
"""

from __future__ import annotations

import argparse

from src.data_quality import validate_and_report
from src.extract_load import extract_and_load
from src.generate_raw_data import generate_all
from src.transform import export_gold_csvs, run_sql_transforms


def run_pipeline(regenerate_raw: bool = False) -> None:
    if regenerate_raw:
        print("[1/4] Generando datos crudos de autoservicio en data/raw/...")
        raw_counts = generate_all()
        for name, count in raw_counts.items():
            print(f"      - {name}.csv: {count} filas")
    else:
        print("[1/4] Usando archivos existentes en data/raw/...")

    print("[2/4] Extract & Load -> Cargando capa Bronze en SQLite...")
    bronze_counts = extract_and_load()
    for table, count in bronze_counts.items():
        print(f"      - {table}: {count} filas")

    print("[3/4] Transform -> Ejecutando SQL Silver y Gold + exportando CSVs...")
    run_sql_transforms()
    gold_counts = export_gold_csvs()
    for table, count in gold_counts.items():
        print(f"      - data/gold/{table}.csv: {count} filas")

    print("[4/4] Quality Gate -> Ejecutando conciliación y pruebas de integridad...")
    checks = validate_and_report()
    for check in checks:
        print(f"      [PASS] {check.name}: {check.detail}")

    print("\nPipeline ELT completado con éxito. Ya puedes conectar Power BI a data/gold/.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline ELT para analítica de autoservicio.")
    parser.add_argument(
        "--regenerate-raw",
        action="store_true",
        help="Regenera los datos crudos en data/raw/ antes de correr el ELT.",
    )
    args = parser.parse_args()
    run_pipeline(regenerate_raw=args.regenerate_raw)
