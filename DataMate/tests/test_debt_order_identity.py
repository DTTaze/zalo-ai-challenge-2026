"""Debt calculations must not silently choose one conflicting order row."""

from __future__ import annotations

import pickle

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.query_tools import execute_tool


def _run_debt(tmp_path, orders: pd.DataFrame, *, mode: str = "total_outstanding") -> dict:
    bundle = tmp_path / "bundle.pkl"
    payments = pd.DataFrame({
        "order_id": ["A"], "date": ["2026-01-10"], "amount": [20],
    })
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"orders": orders, "payments": payments}, "combined_tables": {}}, stream)
    args = {
        "order_table": "orders", "payment_table": "payments",
        "order_id_col": "order_id", "payment_order_id_col": "order_id",
        "order_date_col": "date", "payment_date_col": "date",
        "order_total_col": "amount", "payment_amount_col": "amount",
        "status_col": "status", "mode": mode,
    }
    if mode == "total_outstanding":
        args["cutoff_date"] = "2026-01-31"
    else:
        args["period"] = {"from": "2026-01-01", "to": "2026-01-31"}
    return execute_tool(BusinessStore({"bundle_pkl": str(bundle)}), {"tool": "debt_flow", "args": args})


def test_cancelled_detail_row_excludes_whole_order(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A", "A", "B"],
        "date": ["2026-01-01"] * 3,
        "amount": [100, 100, 50],
        "status": ["complete", "void", "complete"],
    })

    result = _run_debt(tmp_path, orders)

    assert result["value"] == 50
    assert result["evidence"]["considered_orders"] == 1


def test_conflicting_order_totals_are_unanswerable(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A", "A"],
        "date": ["2026-01-01", "2026-01-01"],
        "amount": [100, 150],
        "status": ["complete", "complete"],
    })

    result = _run_debt(tmp_path, orders)

    assert result["suggested_type"] == "unanswerable"
    assert result["value"] is None
    assert result["evidence"]["unanswerable_reason"] == "conflicting_order_rows"
    assert result["evidence"]["conflicting_order_ids"] == ["A"]


def test_conflict_after_cutoff_does_not_block_historical_debt(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A", "A", "B"],
        "date": ["2026-02-01", "2026-02-01", "2026-01-01"],
        "amount": [100, 150, 50],
        "status": ["complete"] * 3,
    })

    result = _run_debt(tmp_path, orders)

    assert result["value"] == 50
    assert result["evidence"]["considered_orders"] == 1


def test_unknown_status_blocks_only_contributing_debt_orders(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A", "B"],
        "date": ["2026-01-01", "2026-02-01"],
        "amount": [100, 50],
        "status": ["complete", "đang chuẩn bị"],
    })
    historical = _run_debt(tmp_path, orders)
    assert historical["value"] == 80
    period = _run_debt(tmp_path, orders, mode="both")
    assert period["value"] == [100, 20]

    orders.loc[0, "status"] = "đang chuẩn bị"
    unresolved = _run_debt(tmp_path, orders)
    assert unresolved["suggested_type"] == "unanswerable"
    assert unresolved["evidence"]["unanswerable_reason"] == "unresolved_order_status"
    assert unresolved["evidence"]["unknown_order_ids"] == ["A"]
