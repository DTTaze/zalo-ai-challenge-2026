"""Grouping preserves distinct Vietnamese names without customer codes."""

from __future__ import annotations

import pickle

import pandas as pd
import pytest

from src.data.data_store import BusinessStore
from src.data.common_normalizer import normalize_common_tables
from src.data.query_tools import ToolPlanError, execute_tool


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


def test_rank_keeps_distinct_accented_names_without_customer_codes(tmp_path) -> None:
    sales = pd.DataFrame({
        "Khách hàng": ["Tống An", "Tông An", "TỐNG, AN", "Tong An", "Nguyễn Văn A", "Nguyen Van A"],
        "Tổng tiền": [100, 200, 50, 25, 30, 70],
    })
    result = execute_tool(_store(tmp_path, {"sales": sales}), {"tool": "rank", "args": {
        "tables": ["sales"], "entity_col": "Khách hàng", "entity_type": "customer",
        "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money"},
        "output_format": "table", "k": 10,
    }})
    assert result["total_entities"] == 4
    assert result["value"]["rows"] == [
        ["Tông An", 200], ["Tống An", 150], ["Nguyễn Văn A", 100], ["Tong An", 25],
    ]


def test_rank_keeps_uncoded_items_and_attaches_only_unique_names(tmp_path) -> None:
    sales = pd.DataFrame({
        "Mã hàng": ["C1", None, "C2", None],
        "Tên hàng": ["Nguyễn Văn A", "Nguyen Van A", "Tống An", "Tông An"],
        "Tổng tiền": [100, 50, 200, 25],
    })
    result = execute_tool(_store(tmp_path, {"sales": sales}), {"tool": "rank", "args": {
        "tables": ["sales"], "entity_col": "Tên hàng", "code_col": "Mã hàng",
        "entity_type": "item", "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money"},
        "output_format": "table", "k": 10,
    }})
    assert result["value"]["rows"] == [["Tống An", 200], ["Nguyễn Văn A", 150], ["Tông An", 25]]
    assert result["total_entities"] == 3
    assert result["evidence"]["missing_code_rows"] == 2
    assert result["evidence"]["resolved_missing_code_rows"] == 1


def test_rank_reports_item_name_shared_by_multiple_codes_when_code_is_missing(tmp_path) -> None:
    sales = pd.DataFrame({
        "Mã hàng": ["C1", "C2", None],
        "Tên hàng": ["Nguyễn Văn A", "Nguyễn Văn A", "Nguyen Van A"],
        "Tổng tiền": [100, 200, 50],
    })
    result = execute_tool(_store(tmp_path, {"sales": sales}), {"tool": "rank", "args": {
        "tables": ["sales"], "entity_col": "Tên hàng", "code_col": "Mã hàng",
        "entity_type": "item", "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money"},
    }})
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "ambiguous_missing_entity_code"
    assert result["evidence"]["candidate_codes"] == ["C1", "C2"]


@pytest.mark.parametrize("code_col", [None, "Mã KH"])
def test_rank_excludes_uncoded_customers_even_when_names_match(tmp_path, code_col) -> None:
    source = pd.DataFrame({
        "Mã KH": ["C1", None, "C2", None],
        "Khách hàng": ["Nguyễn Văn A", "Nguyen Van A", "Tống An", "Tông An"],
        "Tổng tiền": [100, 50, 200, 25],
    })
    tables, manifest = normalize_common_tables({"sales": source})
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": tables, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(bundle), "schema_manifest": manifest})
    args = {
        "tables": ["sales"], "entity_col": "Khách hàng", "entity_type": "customer",
        "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money"},
        "output_format": "table", "k": 10,
    }
    if code_col:
        args["code_col"] = code_col
    result = execute_tool(store, {"tool": "rank", "args": args})
    assert result["value"]["rows"] == [["Tống An", 200], ["Nguyễn Văn A", 100]]
    assert result["total_entities"] == 2
    assert result["evidence"]["excluded_uncoded_customer_rows"] == 2


def test_rank_keeps_coded_customer_without_name(tmp_path) -> None:
    sales = pd.DataFrame({
        "Mã KH": ["C1", "C2", None], "Khách hàng": [None, "Bình", "An"],
        "Tổng tiền": [300, 200, 400],
    })
    result = execute_tool(_store(tmp_path, {"sales": sales}), {"tool": "rank", "args": {
        "tables": ["sales"], "entity_col": "Khách hàng", "code_col": "Mã KH",
        "entity_type": "customer", "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money"},
        "output_format": "table", "k": 10,
    }})
    assert result["value"]["rows"] == [["C1", 300], ["Bình", 200]]
    assert result["evidence"]["excluded_uncoded_customer_rows"] == 1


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


def test_debt_customer_filter_preserves_distinct_accents(tmp_path) -> None:
    orders = pd.DataFrame({
        "Mã đơn": ["A", "B"], "Ngày": ["2026-01-01", "2026-01-02"],
        "Tổng tiền": [100, 200], "Trạng thái": ["hoàn thành"] * 2,
        "Khách hàng": ["Tống An", "Tông An"],
    })
    payments = pd.DataFrame({"Mã đơn": [], "Ngày thu": [], "Tiền thu": []})
    store = _store(tmp_path, {"orders": orders, "payments": payments})
    base = {
        "order_table": "orders", "payment_table": "payments",
        "order_id_col": "Mã đơn", "payment_order_id_col": "Mã đơn",
        "order_date_col": "Ngày", "payment_date_col": "Ngày thu",
        "order_total_col": "Tổng tiền", "payment_amount_col": "Tiền thu",
        "status_col": "Trạng thái", "customer_col": "Khách hàng",
        "period": {"from": "2026-01-01", "to": "2026-01-31"},
        "mode": "debt_added",
    }
    exact = execute_tool(store, {"tool": "debt_flow", "args": {
        **base, "customer_filter": "Tống An",
    }})
    assert exact["value"] == 100
    with pytest.raises(ToolPlanError, match="Ambiguous spelling"):
        execute_tool(store, {"tool": "debt_flow", "args": {
            **base, "customer_filter": "Tong An",
        }})
    with pytest.raises(ToolPlanError, match="customer_filter requires customer_col"):
        execute_tool(store, {"tool": "debt_flow", "args": {
            **base, "customer_col": None, "customer_filter": "Tống An",
        }})


def test_debt_customer_lookup_requires_unique_customer_code(tmp_path) -> None:
    orders = pd.DataFrame({
        "Mã đơn": ["A", "B"], "Ngày": ["2026-01-01", "2026-01-02"],
        "Tổng tiền": [100, 200], "Trạng thái": ["hoàn thành"] * 2,
        "Mã KH": ["C1", "C2"],
    })
    customers = pd.DataFrame({"Mã KH": ["C1", "C2"], "Tên khách": ["Tống An", "Tống An"]})
    payments = pd.DataFrame({"Mã đơn": [], "Ngày thu": [], "Tiền thu": []})
    store = _store(tmp_path, {"orders": orders, "payments": payments, "customers": customers})
    base = {
        "order_table": "orders", "payment_table": "payments",
        "order_id_col": "Mã đơn", "payment_order_id_col": "Mã đơn",
        "order_date_col": "Ngày", "payment_date_col": "Ngày thu",
        "order_total_col": "Tổng tiền", "payment_amount_col": "Tiền thu",
        "status_col": "Trạng thái", "customer_col": "Mã KH",
        "customer_filter": "Tống An",
        "customer_lookup": {"table": "customers", "id_col": "Mã KH", "name_col": "Tên khách"},
        "period": {"from": "2026-01-01", "to": "2026-01-31"},
        "mode": "debt_added",
    }
    with pytest.raises(ToolPlanError, match="Ambiguous customer name"):
        execute_tool(store, {"tool": "debt_flow", "args": base})

    customers.loc[1, "Tên khách"] = "Tông An"
    store = _store(tmp_path, {"orders": orders, "payments": payments, "customers": customers})
    exact = execute_tool(store, {"tool": "debt_flow", "args": base})
    assert exact["value"] == 100


def test_exact_name_filter_keeps_accent_collision_separate(tmp_path) -> None:
    sales = pd.DataFrame({
        "Khách hàng": ["Tống An", "Tông An", "Nguyễn Văn A", "Nguyen Van A"],
        "Tổng tiền": [100, 200, 30, 70],
    })
    store = _store(tmp_path, {"sales": sales})
    args = {
        "tables": ["sales"],
        "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money"},
    }

    exact = execute_tool(store, {"tool": "aggregate", "args": {
        **args, "filters": [{"column": "Khách hàng", "op": "eq", "value": "Tống An"}],
    }})
    assert exact["value"] == 100

    unique_variant = execute_tool(store, {"tool": "aggregate", "args": {
        **args, "filters": [{"column": "Khách hàng", "op": "eq", "value": "Nguyen Van A"}],
    }})
    assert unique_variant["value"] == 100

    named_pair = execute_tool(store, {"tool": "aggregate", "args": {
        **args, "filters": [{"column": "Khách hàng", "op": "in", "value": ["Tống An", "Tông An"]}],
    }})
    assert named_pair["value"] == 300

    contains = execute_tool(store, {"tool": "aggregate", "args": {
        **args, "filters": [{"column": "Khách hàng", "op": "contains", "value": "Tống"}],
    }})
    assert contains["value"] == 100

    with pytest.raises(ToolPlanError, match="Ambiguous spelling"):
        execute_tool(store, {"tool": "aggregate", "args": {
            **args, "filters": [{"column": "Khách hàng", "op": "eq", "value": "Tong An"}],
        }})
    with pytest.raises(ToolPlanError, match="Ambiguous spelling"):
        execute_tool(store, {"tool": "aggregate", "args": {
            **args, "filters": [{"column": "Khách hàng", "op": "contains", "value": "Tong"}],
        }})


def test_name_matching_does_not_change_codes_or_signed_numbers(tmp_path) -> None:
    rows = pd.DataFrame({"Mã": ["A-1", "A1"], "Số lượng": [-1, 1]})
    store = _store(tmp_path, {"rows": rows})
    args = {"tables": ["rows"], "metric": {"op": "count_rows"}}

    code = execute_tool(store, {"tool": "aggregate", "args": {
        **args, "filters": [{"column": "Mã", "op": "eq", "value": "A-1"}],
    }})
    assert code["value"] == 1

    negative = execute_tool(store, {"tool": "aggregate", "args": {
        **args, "filters": [{"column": "Số lượng", "op": "eq", "value": -1}],
    }})
    assert negative["value"] == 1


def test_status_grouping_still_uses_status_spelling_normalization(tmp_path) -> None:
    rows = pd.DataFrame({
        "Trạng thái": ["Đã huỷ", "Đã hủy"], "Số lượng": [1, 2],
    })
    result = execute_tool(_store(tmp_path, {"rows": rows}), {"tool": "aggregate", "args": {
        "tables": ["rows"], "group_by": ["Trạng thái"],
        "metric": {"op": "sum", "column": "Số lượng", "number_kind": "qty"},
    }})
    assert len(result["value"]) == 1
    assert result["value"][0]["value"] == 3
