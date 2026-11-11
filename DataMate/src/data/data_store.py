"""Persistent, read-only query store built from the profiler's cleaned tables."""

from __future__ import annotations

import hashlib
import json
import os
import pickle
import re
import threading
import uuid
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from src.data.sqlite_columns import sqlite_column_map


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
        self.schema_stamp = biz_meta.get("schema_stamp", "legacy")
        self.schema_manifest = biz_meta.get("schema_manifest", {})
        self.readme_text = biz_meta.get("readme_text", "")

    def ensure_ready(self) -> None:
        stamp = f"v3:{self.schema_stamp}:{self.bundle_path.stat().st_mtime_ns}:{self.bundle_path.stat().st_size}"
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
                    con.execute("INSERT INTO __meta VALUES ('bundle_stamp', ?), ('schema_stamp', ?)", [stamp, self.schema_stamp])
                os.replace(temp, self.path)
            finally:
                if temp.exists():
                    temp.unlink()

    def catalog(self) -> dict[str, dict[str, Any]]:
        self.ensure_ready()
        with duckdb.connect(str(self.path), read_only=True) as con:
            rows = con.execute("SELECT table_key, sql_name, columns_json, row_count FROM __catalog").fetchall()
        manifests = self.schema_manifest.get("tables", {})
        business = self.schema_manifest.get("business")
        catalog = {}
        for key, sql_name, columns_json, count in rows:
            details = manifests.get(key, {})
            aliases = dict(details.get("column_aliases", {}))
            members = self.schema_manifest.get("combined_tables", {}).get(key, {}).get("source_tables", [])
            semantic = dict(details.get("semantic_aliases", {}))
            if members:
                first = manifests.get(members[0], {}).get("semantic_aliases", {})
                semantic = {
                    role: column for role, column in first.items()
                    if all(manifests.get(member, {}).get("semantic_aliases", {}).get(role) == column for member in members)
                }
            aliases.update(semantic)
            if business and key in manifests:
                names = sqlite_column_map(business, key, details["columns"], primary_key=details.get("primary_key"))
                aliases.update({physical: logical for logical, physical in names.items() if physical != logical})
            catalog[key] = {
                "sql_name": sql_name, "columns": json.loads(columns_json), "rows": count,
                "column_aliases": aliases,
                "semantic_aliases": semantic,
                "semantic_conflicts": details.get("semantic_conflicts", {}),
                "semantic_review": details.get("semantic_review", {}),
                "status_profile": details.get("status_profile", {}),
                "payment_method_profile": details.get("payment_method_profile", {}),
                "empty_columns": details.get("empty_columns", []),
                "money_columns": details.get("money_columns", []),
                "money_role_review": details.get("money_role_review", {}),
                "ambiguous_money": details.get("ambiguous_money", {}),
                "quantity_review": details.get("quantity_review", {}),
                "profile": details.get("profile", {}),
                "relationship_candidates": [
                    item for item in self.schema_manifest.get("relationships", []) if item["left_table"] == key
                ],
                "source_tables": members,
            }
        return catalog

    def read_table(self, key: str, catalog: dict[str, dict[str, Any]] | None = None) -> pd.DataFrame:
        cat = catalog or self.catalog()
        entry = cat.get(key)
        if entry is None:
            clean_key = str(key).strip()
            # If wrapped in COMBINED_TABLES[...] or quotes
            m = re.search(r"['\"]([^'\"]+)['\"]", clean_key)
            candidate = m.group(1) if m else clean_key
            if candidate in cat:
                entry = cat[candidate]
            elif candidate.endswith((".xlsx", ".csv")) and candidate.rsplit(".", 1)[0] in cat:
                entry = cat[candidate.rsplit(".", 1)[0]]
            else:
                norm_cand = re.sub(r"[^a-zA-Z0-9_]", "", candidate.lower().replace(".xlsx", "").replace(".csv", ""))
                for k, v in cat.items():
                    norm_k = re.sub(r"[^a-zA-Z0-9_]", "", k.lower().replace(".xlsx", "").replace(".csv", ""))
                    if norm_k == norm_cand:
                        entry = v
                        break
        if entry is None:
            raise ValueError(f"Unknown table {key!r}; use an exact name from the catalog.")
        with duckdb.connect(str(self.path), read_only=True) as con:
            frame = con.execute(f'SELECT * FROM "{entry["sql_name"]}"').df()
        frame.attrs["column_aliases"] = entry.get("column_aliases", {})
        return frame
