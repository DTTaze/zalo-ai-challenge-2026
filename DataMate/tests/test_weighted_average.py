"""Quantity weighted receipt prices follow the train inventory rulebook."""

import pickle

import pandas as pd
import pytest

from src.data.data_store import BusinessStore
from src.data.query_tools import ToolPlanError, execute_tool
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


@pytest.mark.parametrize("price, quantity", [(None, 1), ("10.000 đ", None), ("10.000 đ", 0)])
def test_weighted_average_rejects_incomplete_receipt_values(tmp_path, price, quantity):
    store = _store(tmp_path, pd.DataFrame({
        "UnitPrice": [price], "Qty": [quantity], "Status": ["received"],
    }))
    with pytest.raises(ToolPlanError, match="valid prices and positive quantities"):
        _query(store)


def test_average_unit_cost_example_uses_weighted_metric():
    example = next(item for item in _EXEMPLAR_BANK if item["id"] == "avg_unit_cost")
    metric = example["exemplar"]["args"]["metric"]
    assert metric["op"] == "weighted_avg"
    assert len(metric["columns"]) == 2
    assert any("trạng_thái" in item["column"] for item in example["exemplar"]["args"]["filters"])
