"""Write a queryable SQLite copy of a normalized business bundle."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.sqlite_columns import BUSINESSES_WITH_CUSTOMER_CODES, sqlite_column_map


def _quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def write_business_sqlite(
    path: Path, tables: dict[str, pd.DataFrame], manifest: dict[str, Any]
) -> None:
    """Create and check a database inside an unpublished cache generation."""
    business = manifest["business"]
    order_key = _quote(sqlite_column_map(business, "DonHang_Chuan", ["Khóa đơn"])["Khóa đơn"])
    order_rows = tables.get("DonHang_Chuan")
    display_names = None
    customer_columns = ["Định danh khách", "Tên khách chuẩn"]
    if (
        business not in BUSINESSES_WITH_CUSTOMER_CODES
        and order_rows is not None
        and set(customer_columns).issubset(order_rows)
    ):
        display_names = (
            order_rows[customer_columns].dropna()
            .drop_duplicates("Định danh khách").set_index("Định danh khách")["Tên khách chuẩn"]
        )
    if "column_mapping" in tables:
        raise ValueError("column_mapping is reserved for source lineage")
    with closing(sqlite3.connect(path)) as con:
        con.execute("PRAGMA foreign_keys = ON")
        mapping_rows = []
        for table in sorted(tables, key=lambda key: key != "DonHang_Chuan"):
            details = manifest["tables"][table]
            original = tables[table]
            names = sqlite_column_map(business, table, original.columns, primary_key=details["primary_key"])
            lineage = {item["column"]: item for item in details.get("column_mapping", [])}
            for logical, physical in names.items():
                entry = lineage.get(logical, {})
                candidates = entry.get("source_candidates") or [None]
                for candidate in candidates:
                    candidate = candidate or {}
                    source_file = candidate.get("file")
                    source_format = Path(source_file).suffix.lstrip(".").lower() if source_file else None
                    mapping_rows.append((
                        business, table, physical, logical,
                        entry.get("status", "derived_or_unresolved"), source_format,
                        f"{business}/{source_file}" if source_file else None,
                        candidate.get("sheet") if source_format != "sqlite" else None,
                        candidate.get("sheet") if source_format == "sqlite" else None,
                        candidate.get("raw_header"), candidate.get("header_row"), candidate.get("position"),
                        entry.get("transform", "unknown"),
                    ))
            frame = original[list(names)].rename(columns=names)
            if display_names is not None and set(customer_columns).issubset(original):
                chosen = original["Định danh khách"].map(display_names)
                frame["ten_khach_hang"] = chosen.fillna(frame["ten_khach_hang"])
            name = _quote(table)
            primary = names[details["primary_key"]]
            ref = details.get("order_foreign_key")
            money = {names[col] for col in details.get("money_columns", ()) if col in names}
            definitions = []
            for col in frame.columns:
                dtype = frame[col].dtype
                affinity = (
                    "INTEGER" if pd.api.types.is_integer_dtype(dtype) or pd.api.types.is_bool_dtype(dtype)
                    else "REAL" if pd.api.types.is_numeric_dtype(dtype)
                    else "TEXT"
                )
                required = " NOT NULL" if col == primary else ""
                quoted = _quote(col)
                if col in money and affinity not in {"INTEGER", "REAL"}:
                    raise ValueError(f"Money column is not numeric: {table}/{col}")
                numeric = f" CHECK ({quoted} IS NULL OR typeof({quoted}) IN ('integer', 'real'))" if col in money else ""
                definitions.append(f"{quoted} {affinity}{required}{numeric}")
            definitions.append(f"PRIMARY KEY ({_quote(primary)})")
            if ref:
                definitions.append(f'FOREIGN KEY ({order_key}) REFERENCES "DonHang_Chuan" ({order_key})')
            con.execute(f"CREATE TABLE {name} ({', '.join(definitions)})")
            frame.to_sql(table, con, if_exists="append", index=False)
            if con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] != len(frame):
                raise ValueError(f"Row count mismatch: {table}")
            for logical in ("Ngày chuẩn", "Tháng chuẩn", "Khóa đơn", "Định danh khách"):
                col = names.get(logical)
                if col and col != primary:
                    index = _quote(f"idx_{table}_{col}")
                    con.execute(f"CREATE INDEX {index} ON {name} ({_quote(col)})")
        con.execute(
            """CREATE TABLE column_mapping (
                business_id TEXT NOT NULL, table_name TEXT NOT NULL,
                sql_column TEXT NOT NULL, logical_name TEXT NOT NULL,
                origin TEXT NOT NULL, source_format TEXT, source_file TEXT,
                source_sheet TEXT, source_table TEXT, source_header TEXT,
                header_row INTEGER, header_column INTEGER,
                transform TEXT NOT NULL
            )"""
        )
        con.executemany("INSERT INTO column_mapping VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", mapping_rows)
        con.execute("CREATE INDEX idx_column_mapping_lookup ON column_mapping (table_name, sql_column)")
        if con.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError(f"Foreign key check failed: {path}")
        if con.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError(f"Integrity check failed: {path}")
        con.commit()


def write_combined_sqlite(path: Path, sources: dict[str, Path]) -> int:
    """Copy standalone refactored exports with business-qualified schema names."""
    for source in sources.values():
        if not source.is_file():
            raise FileNotFoundError(source)

    total = 0
    mapping_rows: list[tuple[Any, ...]] = []
    with closing(sqlite3.connect(path, uri=True)) as con:
        con.execute("PRAGMA foreign_keys = ON")
        for business, source in sources.items():
            prefix = f"{business}_"
            con.execute("ATTACH DATABASE ? AS source", (source.resolve().as_uri() + "?mode=ro",))
            with con:
                con.execute("BEGIN")
                con.execute("PRAGMA defer_foreign_keys = ON")
                tables = con.execute(
                    "SELECT name, sql FROM source.sqlite_schema WHERE type = 'table' "
                    "AND name NOT IN ('__schema_metadata', 'column_mapping')"
                ).fetchall()
                for table, ddl in tables:
                    # The standalone writer quotes REFERENCES targets and separates the definition with ' ('.
                    definition = re.sub(r'\bREFERENCES "([^"]+)"', lambda m: 'REFERENCES ' + _quote(prefix + m[1]), ddl.partition(" (")[2])
                    con.execute(f"CREATE TABLE {_quote(prefix + table)} ({definition}")
                for table, _ in tables:
                    original = f"source.{_quote(table)}"
                    copied = con.execute(f"INSERT INTO {_quote(prefix + table)} SELECT * FROM {original}").rowcount
                    if copied != con.execute(f"SELECT count(*) FROM {original}").fetchone()[0]:
                        raise ValueError(f"Row count mismatch: {business}/{table}")
                indexes = con.execute(
                    "SELECT name, tbl_name, sql FROM source.sqlite_schema WHERE type = 'index' "
                    "AND sql IS NOT NULL AND tbl_name NOT IN ('__schema_metadata', 'column_mapping')"
                )
                for index, table, ddl in indexes:
                    kind = "UNIQUE INDEX" if ddl.startswith("CREATE UNIQUE INDEX") else "INDEX"
                    definition = ddl.partition(" (")[2]
                    con.execute(f"CREATE {kind} {_quote(prefix + index)} ON {_quote(prefix + table)} ({definition}")
                has_mapping = con.execute(
                    "SELECT 1 FROM source.sqlite_schema WHERE type='table' AND name='column_mapping'"
                ).fetchone()
                if has_mapping:
                    mapping_columns = [row[1] for row in con.execute("PRAGMA source.table_info(column_mapping)")]
                    if "transform" in mapping_columns:
                        mapping_rows.extend(con.execute("SELECT * FROM source.column_mapping").fetchall())
                    else:
                        mapping_rows.extend((*row, "unknown") for row in con.execute("SELECT * FROM source.column_mapping"))
            con.execute("DETACH DATABASE source")
            total += len(tables)

        con.execute(
            """CREATE TABLE column_mapping (
                business_id TEXT NOT NULL, table_name TEXT NOT NULL,
                sql_column TEXT NOT NULL, logical_name TEXT NOT NULL,
                origin TEXT NOT NULL, source_format TEXT, source_file TEXT,
                source_sheet TEXT, source_table TEXT, source_header TEXT,
                header_row INTEGER, header_column INTEGER,
                transform TEXT NOT NULL
            )"""
        )
        con.executemany("INSERT INTO column_mapping VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", mapping_rows)
        con.execute("CREATE INDEX idx_column_mapping_lookup ON column_mapping (business_id, table_name, sql_column)")

        if con.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError(f"Foreign key check failed: {path}")
        if con.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError(f"Integrity check failed: {path}")
        con.commit()
    return total
