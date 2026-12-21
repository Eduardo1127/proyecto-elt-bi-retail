"""Capa Extract & Load (Bronze) del pipeline ELT.

Lee los archivos CSV crudos de `data/raw/` como texto puro (sin inferir tipos)
para evitar fallos por datos sucios y los carga en SQLite (`data/warehouse.db`)
con columnas de auditoría (`_loaded_at`, `_source_file`, `_row_number`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

from src.db import connect_db

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
DB_PATH = BASE_DIR / "data" / "warehouse.db"

BRONZE_SOURCES = {
    "bronze_catalogo_productos": "catalogo_productos.csv",
    "bronze_tiendas": "tiendas.csv",
    "bronze_ventas_pos": "ventas_pos.csv",
    "bronze_inventario_diario": "inventario_diario.csv",
}


def extract_and_load(raw_dir: Path = RAW_DIR, db_path: Path = DB_PATH) -> dict[str, int]:
    """Extrae los CSVs crudos y los carga en tablas Bronze dentro de SQLite."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    loaded_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    counts: dict[str, int] = {}

    with connect_db(db_path) as conn:
        for table_name, filename in BRONZE_SOURCES.items():
            file_path = raw_dir / filename
            if not file_path.exists():
                raise FileNotFoundError(f"No se encontró el archivo fuente: {file_path}")

            df = pd.read_csv(
                file_path,
                dtype=str,
                keep_default_na=False,
                encoding="utf-8-sig",
            )
            df["_row_number"] = range(1, len(df) + 1)
            df["_source_file"] = filename
            df["_loaded_at"] = loaded_at

            df.to_sql(table_name, conn, if_exists="replace", index=False)
            counts[table_name] = len(df)

    return counts


if __name__ == "__main__":
    result = extract_and_load()
    print("Carga Bronze completada en data/warehouse.db:")
    for table, count in result.items():
        print(f"  - {table}: {count} filas")
