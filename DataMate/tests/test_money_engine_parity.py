"""Cross-engine checks on a real public input bundle (no answer files)."""

from __future__ import annotations

import pickle
import sqlite3
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from src.data.data_store import BusinessStore
from src.data.profiler import compile_business_bundle
from src.data.sqlite_columns import sqlite_column_map
from src.domain.sanitizer import round_half_up


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def test_public_money_values_match_dataframe_sqlite_duckdb(tmp_path: Path) -> None:
    split = Path(__file__).resolve().parents[1] / "datasets" / "public_test"
    if not (split / "data" / "dev_011").is_dir():
        pytest.skip("Public test inputs are not installed")

    meta = compile_business_bundle(
        split, "dev_011", tmp_path / "cache", normalization_mode="legacy_public_export",
    )
    with Path(meta["bundle_pkl"]).open("rb") as stream:
        bundle = pickle.load(stream)
    store = BusinessStore(meta)
    catalog = store.catalog()
    checked = 0
    with sqlite3.connect(meta["normalized_sqlite"]) as sqlite, duckdb.connect(
        str(store.path), read_only=True,
    ) as duck:
        for table, details in meta["schema_manifest"]["tables"].items():
            columns = details.get("money_columns", [])
            if not columns:
                continue
            frame = bundle["tables"][table]
            names = sqlite_column_map("dev_011", table, frame.columns, primary_key=details["primary_key"])
            duck_name = catalog[table]["sql_name"]
            for column in columns:
                expected = pd.to_numeric(frame[column], errors="coerce")
                assert expected.notna().any(), (table, column)
                sql_column = names[column]
                sqlite_sum, sqlite_nulls = sqlite.execute(
                    f"SELECT SUM({_quoted(sql_column)}), "
                    f"SUM({_quoted(sql_column)} IS NULL) FROM {_quoted(table)}"
                ).fetchone()
                duck_sum, duck_nulls = duck.execute(
                    f"SELECT SUM({_quoted(column)}), "
                    f"SUM({_quoted(column)} IS NULL) FROM {_quoted(duck_name)}"
                ).fetchone()
                assert sqlite_nulls == duck_nulls == int(expected.isna().sum())
                assert sqlite_sum == duck_sum == expected.sum()
                checked += 1
    assert checked >= 2


def test_fractional_money_uses_same_final_rounding_across_engines() -> None:
    values = pd.DataFrame({"amount": [2.675, None]})
    expected = round_half_up(float(values["amount"].sum()), 2)
    with sqlite3.connect(":memory:") as sqlite, duckdb.connect() as duck:
        sqlite.execute("CREATE TABLE amounts (amount REAL)")
        sqlite.executemany("INSERT INTO amounts VALUES (?)", [(2.675,), (None,)])
        duck.register("amounts", values)
        sqlite_value = sqlite.execute("SELECT SUM(amount) FROM amounts").fetchone()[0]
        duck_value = duck.execute("SELECT SUM(amount) FROM amounts").fetchone()[0]
    assert expected == 2.68
    assert round_half_up(sqlite_value, 2) == expected
    assert round_half_up(duck_value, 2) == expected
