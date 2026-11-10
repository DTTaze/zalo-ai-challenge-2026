"""Grouping preserves distinct Vietnamese names without customer codes."""

from __future__ import annotations

import pickle

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.query_tools import execute_tool


def _store(tmp_path, tables: dict[str, pd.DataFrame]) -> BusinessStore:
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": tables, "combined_tables": {}}, stream)
    return BusinessStore({"bundle_pkl": str(bundle)})


def test_aggregate_groups_spelling_variants_without_merging_distinct_accents(tmp_path) -> None:
    sales = pd.DataFrame({
        "Khách hàng": ["Tống An", "Tông An", "TỐNG, AN", "Tong An", "Nguyễn Văn A", "Nguyen Van A"],
        "Tổng tiền": [100, 200, 50, 25, 30, 70],
    })
    result = execute_tool(_store(tmp_path, {"sales": sales}), {"tool": "aggregate", "args": {
        "tables": ["sales"], "group_by": ["Khách hàng"],
        "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money"},
    }})

    grouped = {row["group"]["Khách hàng"]: row["value"] for row in result["value"]}
    assert len(grouped) == 4
    assert grouped["Tống An"] == 150
    assert grouped["Tông An"] == 200
    assert grouped["Tong An"] == 25
    assert grouped["Nguyễn Văn A"] == 100


def test_debt_counts_distinct_accented_names_without_codes(tmp_path) -> None:
    orders = pd.DataFrame({
        "Mã đơn": ["A", "B"],
        "Ngày": ["2026-01-01", "2026-01-02"],
        "Tổng tiền": [100, 200],
        "Trạng thái": ["hoàn thành", "hoàn thành"],
        "Khách hàng": ["Tống An", "Tông An"],
    })
    payments = pd.DataFrame({"Mã đơn": [], "Ngày thu": [], "Tiền thu": []})
    result = execute_tool(_store(tmp_path, {"orders": orders, "payments": payments}), {
        "tool": "debt_flow", "args": {
            "order_table": "orders", "payment_table": "payments",
            "order_id_col": "Mã đơn", "payment_order_id_col": "Mã đơn",
            "order_date_col": "Ngày", "payment_date_col": "Ngày thu",
            "order_total_col": "Tổng tiền", "payment_amount_col": "Tiền thu",
            "status_col": "Trạng thái", "customer_col": "Khách hàng",
            "cutoff_date": "2026-01-31", "mode": "debtor_count",
        },
    })
    assert result["value"] == 2
