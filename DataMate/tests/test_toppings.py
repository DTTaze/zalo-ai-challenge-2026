"""Composite cafe items keep source totals and rank toppings separately."""

from __future__ import annotations

import pickle

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.query_tools import execute_tool


def _store(tmp_path, sales: pd.DataFrame) -> BusinessStore:
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales}, "combined_tables": {}}, stream)
    return BusinessStore({"bundle_pkl": str(bundle)})


def _args(metric: dict) -> dict:
    return {
        "tables": ["sales"], "order_id_col": "Mã đơn", "status_col": "Trạng thái",
        "entity_col": "Tên sản phẩm", "entity_type": "item", "mode": "rank",
        "metric": metric, "output_format": "table", "k": 10,
        "topping_split": {"product_column": "Tên sản phẩm",
                          "quantity_column": "Số lượng", "amount_column": "Tổng tiền"},
    }


def test_topping_rank_preserves_money_and_excludes_cancelled_bad_row(tmp_path) -> None:
    sales = pd.DataFrame({
        "Mã đơn": ["A", "B", "C"],
        "Tên sản phẩm": [
            "Trà đào (L) + 2 Trân châu đen (7.000đ)",
            "Trân châu đen",
            "Trà đào + Topping không rõ",
        ],
        "Số lượng": [1, 1, 1], "Tổng tiền": [45_000, 5_000, 20_000],
        "Trạng thái": ["Đã giao", "Đã giao", "Đã huỷ"],
        "__source_file__": ["sales.csv"] * 3, "__sheet__": ["csv"] * 3,
        "__source_row__": [2, 3, 4],
    })
    store = _store(tmp_path, sales)
    qty = execute_tool(store, {"tool": "revenue_clean", "args": _args({
        "op": "sum", "column": "Số lượng", "number_kind": "qty",
    })})
    assert qty["value"]["rows"] == [["Trân châu đen", 3], ["Trà đào (L)", 1]]
    assert qty["evidence"]["composite_source_rows"] == 1
    assert qty["evidence"]["topping_rows"] == 1

    money = execute_tool(store, {"tool": "revenue_clean", "args": _args({
        "op": "sum", "column": "Tổng tiền", "number_kind": "money",
    })})
    assert money["value"]["rows"] == [["Trà đào (L)", 38_000], ["Trân châu đen", 12_000]]
    assert sum(row[1] for row in money["value"]["rows"]) == 50_000


def test_unrecognized_topping_reports_selected_source_row(tmp_path) -> None:
    sales = pd.DataFrame({
        "Mã đơn": ["A"], "Tên sản phẩm": ["Trà đào + Topping không rõ"],
        "Số lượng": [1], "Tổng tiền": [20_000], "Trạng thái": ["Đã giao"],
        "__source_file__": ["sales.csv"], "__sheet__": ["csv"], "__source_row__": [7],
    })
    result = execute_tool(_store(tmp_path, sales), {"tool": "revenue_clean", "args": _args({
        "op": "sum", "column": "Số lượng", "number_kind": "qty",
    })})
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "unrecognized_topping"
    assert result["evidence"]["topping_source"]["row"] == 7
