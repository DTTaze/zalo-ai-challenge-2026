"""SQLite source-reader contract checks."""

from __future__ import annotations

import sqlite3

from src.data.ingestion.sqlite_reader import load_sqlite_tables


def test_sqlite_reader_preserves_identifiers_and_source_columns(tmp_path):
    path = tmp_path / "source.sqlite"
    connection = sqlite3.connect(path)
    try:
        connection.execute('CREATE TABLE "sales""2026" ("mã" TEXT, "số tiền" REAL)')
        connection.execute('INSERT INTO "sales""2026" VALUES (?, ?)', ("001", 125.5))
        connection.commit()
    finally:
        connection.close()

    [(name, frame)] = load_sqlite_tables(path)

    assert name == 'sales"2026'
    assert frame["mã"].tolist() == ["001"]
    assert frame["số tiền"].tolist() == [125.5]
    assert frame["__source_row__"].tolist() == [1]
    assert frame.attrs["source"] == {"file": "source.sqlite", "sheet": name}
    assert frame.attrs["source_columns"] == [
        {"position": 1, "header_row": None, "raw_header": "mã", "column": "mã"},
        {"position": 2, "header_row": None, "raw_header": "số tiền", "column": "số tiền"},
    ]
    assert frame.attrs["source_row_audit"]["unaccounted"] == 0
