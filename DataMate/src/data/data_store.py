"""Persistent, read-only query store built from the profiler's cleaned tables."""

from __future__ import annotations

import hashlib
import json
import os
import pickle
import threading
import uuid
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd


_BUILD_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_LOCK = threading.Lock()


def _build_lock(path: Path) -> threading.Lock:
    with _LOCKS_LOCK:
        return _BUILD_LOCKS.setdefault(str(path), threading.Lock())


class BusinessStore:
    """Expose exact profiler table names while using safe internal SQL identifiers."""

    def __init__(self, biz_meta: dict[str, Any]) -> None:
        self.bundle_path = Path(biz_meta["bundle_pkl"])
        self.path = self.bundle_path.with_name("query.duckdb")

    def ensure_ready(self) -> None:
        stamp = f"v2:{self.bundle_path.stat().st_mtime_ns}:{self.bundle_path.stat().st_size}"
        with _build_lock(self.path):
            if self.path.exists():
                try:
                    with duckdb.connect(str(self.path), read_only=True) as con:
                        recorded = con.execute("SELECT value FROM __meta WHERE key = 'bundle_stamp'").fetchone()
                        if recorded and recorded[0] == stamp:
                            return
                except (duckdb.Error, OSError):
                    pass

            with self.bundle_path.open("rb") as fh:
                bundle = pickle.load(fh)
            temp = self.path.with_name(f"query.{uuid.uuid4().hex}.duckdb")
            try:
                with duckdb.connect(str(temp)) as con:
                    con.execute("CREATE TABLE __meta (key VARCHAR PRIMARY KEY, value VARCHAR)")
                    con.execute("CREATE TABLE __catalog (table_key VARCHAR PRIMARY KEY, sql_name VARCHAR, columns_json VARCHAR, row_count BIGINT)")
                    all_tables = {**bundle["tables"], **bundle["combined_tables"]}
                    if len(all_tables) != len(bundle["tables"]) + len(bundle["combined_tables"]):
                        raise ValueError("Raw and combined table names collide")
                    for key, original in all_tables.items():
                        sql_name = "raw_" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:20]
                        frame = original.copy().reset_index(drop=True)
                        frame.insert(0, "__dm_row__", range(len(frame)))
                        for col in frame.columns:
                            if pd.api.types.is_object_dtype(frame[col].dtype):
                                frame[col] = frame[col].map(lambda value: None if pd.isna(value) else str(value))
                        con.register("_incoming", frame)
                        try:
                            con.execute(f'CREATE TABLE "{sql_name}" AS SELECT * FROM _incoming')
                        finally:
                            con.unregister("_incoming")
                        con.execute(
                            "INSERT INTO __catalog VALUES (?, ?, ?, ?)",
                            [key, sql_name, json.dumps(list(frame.columns), ensure_ascii=False), len(frame)],
                        )
                    con.execute("INSERT INTO __meta VALUES ('bundle_stamp', ?)", [stamp])
                os.replace(temp, self.path)
            finally:
                if temp.exists():
                    temp.unlink()

    def catalog(self) -> dict[str, dict[str, Any]]:
        self.ensure_ready()
        with duckdb.connect(str(self.path), read_only=True) as con:
            rows = con.execute("SELECT table_key, sql_name, columns_json, row_count FROM __catalog").fetchall()
        return {
            key: {"sql_name": sql_name, "columns": json.loads(columns_json), "rows": count}
            for key, sql_name, columns_json, count in rows
        }

    def read_table(self, key: str, catalog: dict[str, dict[str, Any]] | None = None) -> pd.DataFrame:
        entry = (catalog or self.catalog()).get(key)
        if entry is None:
            raise ValueError(f"Unknown table {key!r}; use an exact name from the catalog.")
        with duckdb.connect(str(self.path), read_only=True) as con:
            return con.execute(f'SELECT * FROM "{entry["sql_name"]}"').df()
