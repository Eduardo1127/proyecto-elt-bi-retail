"""Utilidad compartida para abrir y cerrar conexiones SQLite de forma segura."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator


@contextmanager
def connect_db(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Abre una conexión SQLite, hace commit al salir y garantiza su cierre."""
    conn = sqlite3.connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
