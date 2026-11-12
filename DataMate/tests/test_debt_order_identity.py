"""Debt calculations must not silently choose one conflicting order row."""

from __future__ import annotations

import pickle

import pandas as pd

from src.data.common_normalizer import normalize_common_tables
from src.data.data_store import BusinessStore
from src.data.query_tools import execute_tool


def _run_debt(
    tmp_path, orders: pd.DataFrame, *, mode: str = "total_outstanding",
    payments: pd.DataFrame | None = None,
) -> dict:
    bundle = tmp_path / "bundle.pkl"
    if payments is None:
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


def _run_profiled_debt(tmp_path, orders: pd.DataFrame, payments: pd.DataFrame, mode: str) -> dict:
    tables, manifest = normalize_common_tables({"orders": orders, "payments": payments})
    bundle = tmp_path / "profiled_bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": tables, "combined_tables": {}}, stream)
    args = {
        "order_table": "orders", "payment_table": "payments",
        "order_id_col": "order_id", "payment_order_id_col": "order_id",
        "order_date_col": "date", "payment_date_col": "date",
        "order_total_col": "amount", "payment_amount_col": "amount",
        "status_col": "status", "mode": mode,
        "period": {"from": "2026-01-01", "to": "2026-01-31"},
    }
    store = BusinessStore({"bundle_pkl": str(bundle), "schema_manifest": manifest})
    return execute_tool(store, {"tool": "debt_flow", "args": args})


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


def test_overpayment_on_one_order_does_not_cancel_another_orders_new_debt(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A", "B"],
        "date": ["2026-01-01", "2026-01-02"],
        "amount": [100, 80],
        "status": ["complete", "complete"],
    })
    payments = pd.DataFrame({
        "order_id": ["A", "B"],
        "date": ["2026-01-01", "2026-01-02"],
        "amount": [150, 20],
    })

    period = _run_debt(tmp_path, orders, mode="both", payments=payments)
    cumulative = _run_debt(tmp_path, orders, payments=payments)

    assert period["value"] == [60, 0]
    assert period["evidence"]["order_total_sum"] == 180
    assert period["evidence"]["same_day_paid_sum"] == 170
    assert cumulative["value"] == 60


def test_repayment_uses_order_date_even_when_order_total_conflicts(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A", "A"], "date": ["2026-01-01", "2026-01-01"],
        "amount": [100, 200], "status": ["complete", "complete"],
    })
    payments = pd.DataFrame({
        "order_id": ["A"], "date": ["2026-01-10"], "amount": [25],
    })
    repayment = _run_debt(tmp_path, orders, mode="repayment", payments=payments)
    assert repayment["value"] == 25


def test_period_debt_modes_ignore_invalid_money_outside_their_payment_scope(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A"], "date": ["2026-01-01"], "amount": [100],
        "status": ["complete"], "__source_file__": ["orders.csv"],
        "__sheet__": ["csv"], "__source_row__": [2],
    })
    payments = pd.DataFrame({
        "order_id": ["A", "A"], "date": ["2026-01-01", "2026-01-10"],
        "amount": [20, "unreadable"], "__source_file__": ["payments.csv"] * 2,
        "__sheet__": ["csv"] * 2, "__source_row__": [2, 3],
    })
    added = _run_profiled_debt(tmp_path, orders, payments, "debt_added")
    assert added["value"] == 80
    assert added["evidence"]["repayment_received"] is None

    bad_orders = orders.assign(amount=["unreadable"])
    bad_payments = payments.assign(amount=["unreadable", 25])
    repaid = _run_profiled_debt(tmp_path, bad_orders, bad_payments, "repayment")
    assert repaid["value"] == 25
    assert repaid["evidence"]["new_debt_added"] is None


def test_blank_money_is_unanswerable_only_when_the_mode_needs_it(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A"], "date": ["2026-01-01"],
        "amount": [None], "status": ["complete"],
    })
    payments = pd.DataFrame({
        "order_id": ["A"], "date": ["2026-01-10"], "amount": [20],
    })
    added = _run_debt(tmp_path, orders, mode="debt_added", payments=payments)
    assert added["suggested_type"] == "unanswerable"
    assert added["evidence"]["unanswerable_reason"] == "missing_order_total"
    assert _run_debt(tmp_path, orders, mode="repayment", payments=payments)["value"] == 20
    cumulative = _run_debt(tmp_path, orders, payments=payments)
    assert cumulative["evidence"]["unanswerable_reason"] == "missing_order_total"

    orders["amount"] = [100]
    payments["amount"] = [None]
    assert _run_debt(tmp_path, orders, mode="debt_added", payments=payments)["value"] == 100
    repaid = _run_debt(tmp_path, orders, mode="repayment", payments=payments)
    assert repaid["evidence"]["unanswerable_reason"] == "missing_payment_amount"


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


def test_missing_order_key_blocks_only_orders_before_cutoff(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A", None],
        "date": ["2026-01-01", "2026-02-01"],
        "amount": [100, 50],
        "status": ["complete", "complete"],
    })
    assert _run_debt(tmp_path, orders)["value"] == 80

    orders.loc[1, "date"] = "2026-01-02"
    unresolved = _run_debt(tmp_path, orders)
    assert unresolved["suggested_type"] == "unanswerable"
    assert unresolved["evidence"]["unanswerable_reason"] == "missing_order_id"


def test_missing_payment_key_blocks_only_payments_before_cutoff(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A"], "date": ["2026-01-01"],
        "amount": [100], "status": ["complete"],
    })
    payments = pd.DataFrame({
        "order_id": [None], "date": ["2026-02-01"], "amount": [20],
    })
    assert _run_debt(tmp_path, orders, payments=payments)["value"] == 100

    payments.loc[0, "date"] = "2026-01-10"
    unresolved = _run_debt(tmp_path, orders, payments=payments)
    assert unresolved["suggested_type"] == "unanswerable"
    assert unresolved["evidence"]["unanswerable_reason"] == "missing_payment_order_id"


def test_period_debt_checks_keys_needed_by_each_mode(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A", ""],
        "date": ["2026-01-01", "2026-01-02"],
        "amount": [100, 50],
        "status": ["complete", "complete"],
    })
    both = _run_debt(tmp_path, orders, mode="both")
    assert both["suggested_type"] == "unanswerable"
    assert both["evidence"]["unanswerable_reason"] == "missing_order_id"

    repayment = _run_debt(tmp_path, orders, mode="repayment")
    assert repayment["value"] == 20

    payments = pd.DataFrame({
        "order_id": [""], "date": ["2026-01-10"], "amount": [20],
    })
    unpaid = _run_debt(tmp_path, orders.iloc[:1], mode="repayment", payments=payments)
    assert unpaid["suggested_type"] == "unanswerable"
    assert unpaid["evidence"]["unanswerable_reason"] == "missing_payment_order_id"


def test_order_date_fills_only_within_one_order_and_source(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A", "A"],
        "date": ["2026-01-01", None],
        "amount": [100, 100],
        "status": ["complete", "complete"],
        "__source_file__": ["orders.csv", "orders.csv"],
        "__sheet__": ["csv", "csv"],
    })
    assert _run_debt(tmp_path, orders)["value"] == 80

    orders.loc[1, "__source_file__"] = "other.csv"
    unresolved = _run_debt(tmp_path, orders)
    assert unresolved["suggested_type"] == "unanswerable"
    assert unresolved["evidence"]["unanswerable_reason"] == "missing_order_date"

    orders.loc[1, "__source_file__"] = "orders.csv"
    orders.loc[1, "date"] = "không rõ"
    malformed = _run_debt(tmp_path, orders)
    assert malformed["suggested_type"] == "unanswerable"
    assert malformed["evidence"]["unanswerable_reason"] == "missing_order_date"


def test_undated_payment_matters_only_for_selected_order(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A"], "date": ["2026-01-01"],
        "amount": [100], "status": ["complete"],
    })
    payments = pd.DataFrame({
        "order_id": ["B"], "date": [None], "amount": [20],
    })
    assert _run_debt(tmp_path, orders, payments=payments)["value"] == 100

    payments.loc[0, "order_id"] = "A"
    unresolved = _run_debt(tmp_path, orders, payments=payments)
    assert unresolved["suggested_type"] == "unanswerable"
    assert unresolved["evidence"]["unanswerable_reason"] == "missing_payment_date"


def test_repayment_needs_order_date_to_separate_same_day_payment(tmp_path) -> None:
    orders = pd.DataFrame({
        "order_id": ["A"], "date": [None],
        "amount": [100], "status": ["complete"],
    })
    result = _run_debt(tmp_path, orders, mode="repayment")
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "missing_order_date"
