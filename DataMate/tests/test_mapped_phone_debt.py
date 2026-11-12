"""Source-mapped phone debt works without the public export schema."""

import pickle
from pathlib import Path

import pandas as pd
import pytest

from src.data.data_store import BusinessStore
from src.data.profiler import compile_business_bundle
from src.data.query_tools import execute_tool


def _store(tmp_path, frame):
    path = tmp_path / "phone_bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"agreements": frame}, "combined_tables": {}}, stream)
    return BusinessStore({"bundle_pkl": str(path)})


def _args(date):
    return {
        "as_of_date": date, "contracts_table": "agreements",
        "order_id_col": "Agreement", "purchase_date_col": "Bought",
        "total_col": "Price", "down_payment_col": "Deposit",
        "payment_date_col": "PaidOn", "payment_amount_col": "Paid",
        "installment_count_col": "Periods", "installment_amount_col": "Monthly",
        "due_day_col": "DueDay",
    }


def test_mapped_phone_debt_allocates_partial_payments_to_oldest_installment(tmp_path):
    frame = pd.DataFrame({
        "Agreement": ["A", "A", "A"],
        "Bought": ["2026-01-01", None, None],
        "Price": ["400.000 đ", None, None], "Deposit": ["100k", None, None],
        "PaidOn": [None, "2026-02-01", "2026-04-02"],
        "Paid": [None, "150k", "150k"],
        "Periods": [3, None, None], "Monthly": ["100k", None, None],
        "DueDay": [2, None, None],
    })
    store = _store(tmp_path, frame)
    march = execute_tool(store, {"tool": "phone_debt_as_of", "args": _args("2026-03-03")})
    assert march["value"] == {
        "outstanding": 150000, "outstanding_orders": 1,
        "overdue_periods": 1, "overdue_amount": 50000,
    }
    april = execute_tool(store, {"tool": "phone_debt_as_of", "args": _args("2026-04-02")})
    assert april["value"] == {
        "outstanding": 0, "outstanding_orders": 0,
        "overdue_periods": 0, "overdue_amount": 0,
    }


def test_mapped_phone_debt_reports_undated_payment(tmp_path):
    frame = pd.DataFrame({
        "Agreement": ["A", "A"], "Bought": ["2026-01-01", None],
        "Debt": [300, None], "PaidOn": [None, None], "Paid": [None, 50],
    })
    store = _store(tmp_path, frame)
    args = {key: value for key, value in _args("2026-03-03").items()
            if key not in {"total_col", "down_payment_col", "installment_count_col", "installment_amount_col", "due_day_col"}}
    args["initial_debt_col"] = "Debt"
    result = execute_tool(store, {"tool": "phone_debt_as_of", "args": args})
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "missing_payment_date"


def test_mapped_phone_debt_joins_separate_payment_ledger_by_order(tmp_path):
    contracts = pd.DataFrame({
        "Contract": ["STT 34", "STT 35"],
        "Bought": ["2026-01-01", "2026-01-01"], "Debt": [300, 400],
    })
    payments = pd.DataFrame({
        "Reference": ["34", "35"], "PaidOn": ["2026-02-01", "2026-02-01"], "Paid": [100, 200],
    })
    path = tmp_path / "separate_ledgers.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"agreements": contracts, "repayments": payments}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path)})
    result = execute_tool(store, {"tool": "phone_debt_as_of", "args": {
        "as_of_date": "2026-03-01", "contracts_table": "agreements", "payments_table": "repayments",
        "order_id_col": "Contract", "payment_order_id_col": "Reference",
        "purchase_date_col": "Bought", "initial_debt_col": "Debt",
        "payment_date_col": "PaidOn", "payment_amount_col": "Paid", "order_id": "34",
    }})
    assert result["value"]["outstanding"] == 200
    assert result["value"]["outstanding_orders"] == 1


def test_mapped_phone_debt_reports_unlinked_payment(tmp_path):
    frame = pd.DataFrame({
        "Agreement": ["A", None], "Bought": ["2026-01-01", None],
        "Debt": [300, None], "PaidOn": [None, "2026-02-01"], "Paid": [None, 50],
    })
    store = _store(tmp_path, frame)
    args = {key: value for key, value in _args("2026-03-03").items()
            if key not in {"total_col", "down_payment_col", "installment_count_col", "installment_amount_col", "due_day_col"}}
    args["initial_debt_col"] = "Debt"
    result = execute_tool(store, {"tool": "phone_debt_as_of", "args": args})
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "payment_without_order_id"

    frame.loc[1, "PaidOn"] = "2026-04-01"
    future = execute_tool(_store(tmp_path, frame), {"tool": "phone_debt_as_of", "args": args})
    assert future["value"]["outstanding"] == 300


def test_mapped_phone_debt_matches_public_source_snapshot(tmp_path):
    split = Path(__file__).resolve().parents[1] / "datasets/public_test"
    if not (split / "data/dev_014/SoNo.xlsx").is_file():
        pytest.skip("public phone ledgers are not present")
    store = BusinessStore(compile_business_bundle(split, "dev_014", tmp_path / "cache"))
    debt_args = {
        "as_of_date": "2026-03-03", "contracts_table": "SoNo__Sổ nợ",
        "order_id_col": "Ghi chú", "purchase_date_col": "Ngày", "initial_debt_col": "Nợ",
        "payment_date_col": "Ngày trả", "payment_amount_col": "Đã trả",
    }
    installment_args = {
        "as_of_date": "2026-03-03", "contracts_table": "SoNo__Trả góp",
        "order_id_col": "STT", "purchase_date_col": "Ngày",
        "total_col": "Giá", "down_payment_col": "Trả trước",
        "payment_date_col": "Ngày góp", "payment_amount_col": "Đã góp",
        "installment_count_col": "Số kỳ", "installment_amount_col": "Góp/tháng",
        "due_day_col": "Hạn góp (ngày)",
    }
    for cutoff, expected in (
        ("2026-03-03", (652945167, 106, 14, 31700000)),
        ("2026-09-30", (831793918, 143, 43, 83600000)),
    ):
        debt = execute_tool(store, {"tool": "phone_debt_as_of", "args": {**debt_args, "as_of_date": cutoff}})["value"]
        installment = execute_tool(store, {"tool": "phone_debt_as_of", "args": {**installment_args, "as_of_date": cutoff}})["value"]
        assert (
            debt["outstanding"] + installment["outstanding"],
            debt["outstanding_orders"] + installment["outstanding_orders"],
            installment["overdue_periods"], installment["overdue_amount"],
        ) == expected
