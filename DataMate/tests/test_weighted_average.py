"""Quantity weighted receipt prices follow the train inventory rulebook."""

import pickle

import pandas as pd
import pytest

from src.data.data_store import BusinessStore
from src.data.query_tools import execute_tool
from src.domain.few_shot_router import _EXEMPLAR_BANK


def _store(tmp_path, frame):
    path = tmp_path / "receipts.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"receipts": frame}, "combined_tables": {}}, stream)
    return BusinessStore({"bundle_pkl": str(path)})


def _query(store):
    return execute_tool(store, {"tool": "aggregate", "args": {
        "tables": ["receipts"],
        "filters": [{"column": "Status", "op": "neq", "value": "cancelled"}],
        "metric": {"op": "weighted_avg", "columns": ["UnitPrice", "Qty"],
                   "number_kind": "money", "second_number_kind": "qty"},
    }})


def test_weighted_average_uses_receipt_quantities_and_excludes_cancelled(tmp_path):
    store = _store(tmp_path, pd.DataFrame({
        "UnitPrice": ["10.000 đ", "20.000 đ", "100.000 đ"],
        "Qty": [1, 3, 10], "Status": ["received", "received", "cancelled"],
    }))
    assert _query(store)["value"] == 17500


@pytest.mark.parametrize("price, quantity, count_key", [
    (None, 1, "missing_price_rows"),
    ("10.000 đ", None, "missing_quantity_rows"),
    ("10.000 đ", 0, "nonpositive_quantity_rows"),
])
def test_weighted_average_rejects_incomplete_receipt_values(tmp_path, price, quantity, count_key):
    store = _store(tmp_path, pd.DataFrame({
        "UnitPrice": [price], "Qty": [quantity], "Status": ["received"],
        "__source_file__": ["receipts.csv"], "__source_row__": [2],
    }))
    result = _query(store)
    assert result["value"] is None
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "invalid_weighted_average_input"
    assert result["evidence"][count_key] == 1
    assert result["evidence"]["examples"][0]["__source_row__"] == 2


def test_weighted_average_reports_empty_selection(tmp_path):
    store = _store(tmp_path, pd.DataFrame({
        "UnitPrice": [10000], "Qty": [1], "Status": ["cancelled"],
    }))
    result = _query(store)
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "no_weighted_average_rows"


def test_average_unit_cost_example_uses_weighted_metric():
    example = next(item for item in _EXEMPLAR_BANK if item["id"] == "avg_unit_cost")
    metric = example["exemplar"]["args"]["metric"]
    assert metric["op"] == "weighted_avg"
    assert len(metric["columns"]) == 2
    assert any("trạng_thái" in item["column"] for item in example["exemplar"]["args"]["filters"])
