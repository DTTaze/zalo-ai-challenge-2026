"""Snapshot-only columns must not be reused at another as-of date."""

import pickle

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.query_tools import execute_tool


def test_snapshot_guard_covers_variants_balance_and_rank(tmp_path):
    path = tmp_path / "snapshot.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"balances": pd.DataFrame({"Customer": ["A", "B"], "Nợ": [100, 200]})},
                     "combined_tables": {}}, stream)
    store = BusinessStore({
        "bundle_pkl": str(path),
        "schema_manifest": {"snapshot_dates": {"Nợ": "2026-06-24"},
                            "tables": {"balances": {"empty_columns": []}}},
    })
    base = {"tables": ["balances"], "metric": {"op": "sum", "column": "Nợ", "number_kind": "money"}}
    correct = {**base, "as_of_date": "2026-06-24"}
    stale = {**base, "as_of_date": "2026-06-25"}
    assert execute_tool(store, {"tool": "aggregate", "args": correct})["value"] == 300

    variants = [{"as_of_date": "2026-06-24"}, {"as_of_date": "2026-06-25"}]
    for tool in ("aggregate", "compare", "ratio"):
        result = execute_tool(store, {"tool": tool, "args": {**base, "variants": variants}})
        assert result["suggested_type"] == "unanswerable"
        assert result["parts"][0]["value"] == 300
        assert "2026-06-24" in result["parts"][1]["evidence"]["reason"]

    balance = execute_tool(store, {"tool": "balance", "args": {"terms": [
        {"sign": 1, "query": correct}, {"sign": -1, "query": stale},
    ]}})
    assert balance["suggested_type"] == "unanswerable"
    assert "2026-06-24" in balance["parts"][1]["evidence"]["reason"]

    rank = execute_tool(store, {"tool": "rank", "args": {**stale, "entity_col": "Customer"}})
    assert rank["suggested_type"] == "unanswerable"
    assert "2026-06-24" in rank["evidence"]["reason"]
