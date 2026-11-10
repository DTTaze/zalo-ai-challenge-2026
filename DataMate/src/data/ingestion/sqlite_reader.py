"""Read SQLite source tables with the same column and row provenance as other readers."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


def load_sqlite_tables(path: Path) -> list[tuple[str, pd.DataFrame]]:
    connection = sqlite3.connect(path)
    try:
        names = [row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'",
        ).fetchall()]
        tables: list[tuple[str, pd.DataFrame]] = []
        for name in names:
            quoted_name = name.replace('"', '""')
            frame = pd.read_sql_query(f'SELECT * FROM "{quoted_name}"', connection)
            source_columns = list(frame.columns)
            frame["__source_file__"] = path.name
            frame["__sheet__"] = name
            frame["__source_row__"] = range(1, len(frame) + 1)
            frame.attrs["source_columns"] = [
                {"position": index + 1, "header_row": None, "raw_header": column, "column": column}
                for index, column in enumerate(source_columns) if not column.startswith("__")
            ]
            frame.attrs["source"] = {"file": path.name, "sheet": name}
            frame.attrs["source_row_audit"] = {
                "records_total": len(frame), "header_row": None,
                "kept": len(frame), "removed": 0, "unaccounted": 0,
            }
            tables.append((name, frame))
        return tables
    finally:
        connection.close()
