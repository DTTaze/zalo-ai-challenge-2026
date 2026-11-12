"""Cross-sheet returns must stay within a proven source group."""

from __future__ import annotations

import pickle

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.query_tools import execute_tool


def test_negative_return_does_not_cross_into_unrelated_table(tmp_path) -> None:
    columns = ["Mã đơn", "Ngày", "Trạng thái", "Số lượng", "Thành tiền"]
    january = pd.DataFrame([
        ["X", "2026-01-05", "Hoàn thành", 1, 100],
        ["Y", "2026-01-06", "Hoàn thành", 1, 200],
    ], columns=columns)
    february = pd.DataFrame([
        ["X", "2026-02-02", "Trả hàng", -1, -100],
    ], columns=columns)
    unrelated = pd.DataFrame([
        ["Y", "2026-02-03", "Trả hàng", -1, -200],
    ], columns=columns)
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({
            "tables": {"Sales_Jan": january, "Sales_Feb": february, "OtherSales": unrelated},
            "combined_tables": {"Sales__ALL": pd.concat([january, february], ignore_index=True)},
        }, stream)
    store = BusinessStore({
        "bundle_pkl": str(bundle),
        "schema_manifest": {
            "pipeline": "common", "tables": {},
            "combined_tables": {"Sales__ALL": {"source_tables": ["Sales_Jan", "Sales_Feb"]}},
        },
    })

    result = execute_tool(store, {"tool": "revenue_clean", "args": {
        "tables": ["Sales_Jan"], "order_id_col": "Mã đơn", "date_col": "Ngày",
        "status_col": "Trạng thái", "amount_col": "Thành tiền", "mode": "revenue",
        "period": {"from": "2026-01-01", "to": "2026-01-31"},
    }})

    assert result["value"] == 200
