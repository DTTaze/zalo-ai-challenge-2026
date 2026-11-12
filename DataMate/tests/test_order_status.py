"""Shared order status evidence for common and legacy normalization."""

from __future__ import annotations

import pickle

import pandas as pd
import pytest

from src.data.common_normalizer import normalize_common_tables
from src.data.data_store import BusinessStore
from src.data.order_status import order_status
from src.data.query_tools import ToolPlanError, execute_tool


def test_order_status_keeps_unfamiliar_labels_unresolved() -> None:
    assert order_status("Đã lấy") == "hoàn thành"
    assert order_status("khách mang trả") == "trả hàng"
    assert order_status("Đang vận chuyển") == "đang giao"
    assert order_status("Chờ giao") == "đang giao"
    assert order_status("đã hủy") == "huỷ"
    assert order_status("đợi đối soát") is None


def test_common_catalog_reports_unknown_order_status_with_source_address(tmp_path) -> None:
    frame = pd.DataFrame({
        "Mã đơn hàng": ["001", "002", "003"],
        "Trạng thái giao": ["đã giao", "đợi đối soát", None],
        "__source_file__": ["orders.csv"] * 3,
        "__sheet__": ["csv"] * 3,
        "__source_row__": [2, 3, 4],
    })
    tables, manifest = normalize_common_tables({"orders": frame})
    assert tables["orders"]["Trạng thái giao"].tolist() == frame["Trạng thái giao"].tolist()
    profile = manifest["tables"]["orders"]["status_profile"]
    assert profile["counts"]["hoàn thành"] == 1
    assert profile["unknown_rows"] == 1
    assert profile["empty_rows"] == 1
    assert profile["unknown_examples"] == [
        {"value": "đợi đối soát", "file": "orders.csv", "sheet": "csv", "row": 3},
    ]

    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": tables, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path), "schema_manifest": manifest})
    catalog = execute_tool(store, {"tool": "catalog", "args": {"tables": ["orders"]}})["value"]
    mapping = execute_tool(store, {"tool": "column_mapping", "args": {"table": "orders"}})["value"]
    assert catalog["orders"]["status_profile"]["unknown_rows"] == 1
    assert "unknown_examples" not in catalog["orders"]["status_profile"]
    assert mapping["orders"]["status_profile"]["unknown_examples"] == profile["unknown_examples"]


def test_revenue_refuses_unknown_order_status_only_when_it_affects_selection(tmp_path) -> None:
    frame = pd.DataFrame({
        "Mã đơn hàng": ["A", "B"],
        "Ngày đặt hàng": ["2026-07-01", "2026-07-02"],
        "Trạng thái đơn hàng": ["hoàn thành", "đợi đối soát"],
        "Thành tiền": [100, 200],
    })
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"sales": frame}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path)})
    base = {
        "tables": ["sales"], "order_id_col": "Mã đơn hàng",
        "date_col": "Ngày đặt hàng", "status_col": "Trạng thái đơn hàng",
        "amount_col": "Thành tiền", "mode": "revenue",
        "period": {"from": "2026-07-01", "to": "2026-07-31"},
    }

    unresolved = execute_tool(store, {"tool": "revenue_clean", "args": base})
    assert unresolved["value"] is None
    assert unresolved["suggested_type"] == "unanswerable"
    assert unresolved["evidence"]["unanswerable_reason"] == "unresolved_order_status"
    assert unresolved["evidence"]["unknown_status_orders"] == 1

    known = execute_tool(store, {"tool": "revenue_clean", "args": {
        **base, "filters": [{"column": "Mã đơn hàng", "op": "eq", "value": "A"}],
    }})
    assert known["value"] == 100

    compared = execute_tool(store, {"tool": "revenue_clean", "args": {
        **base, "mode": "compare_diff", "variants": [
            {"filters": [{"column": "Mã đơn hàng", "op": "eq", "value": "A"}]},
            {"filters": [{"column": "Mã đơn hàng", "op": "eq", "value": "B"}]},
        ],
    }})
    assert compared["value"] is None
    assert compared["suggested_type"] == "unanswerable"


def test_revenue_excludes_unaccented_return_label_using_shared_classifier(tmp_path) -> None:
    frame = pd.DataFrame({
        "Mã đơn hàng": ["A", "B"],
        "Ngày đặt hàng": ["2026-07-01", "2026-07-02"],
        "Trạng thái đơn hàng": ["da giao", "khach mang tra"],
        "Thành tiền": [100, 200],
    })
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"sales": frame}, "combined_tables": {}}, stream)
    result = execute_tool(BusinessStore({"bundle_pkl": str(path)}), {"tool": "revenue_clean", "args": {
        "tables": ["sales"], "order_id_col": "Mã đơn hàng", "date_col": "Ngày đặt hàng",
        "status_col": "Trạng thái đơn hàng", "amount_col": "Thành tiền", "mode": "revenue",
        "period": {"from": "2026-07-01", "to": "2026-07-31"},
    }})
    assert result["value"] == 100


def test_revenue_keeps_status_evidence_when_order_id_is_missing(tmp_path) -> None:
    frame = pd.DataFrame({
        "Mã đơn hàng": [None, "A"],
        "Ngày đặt hàng": ["2026-07-01", "2026-07-02"],
        "Trạng thái đơn hàng": ["đợi đối soát", "hoàn thành"],
        "Thành tiền": [50, 100],
    })
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"sales": frame}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path)})
    args = {
        "tables": ["sales"], "order_id_col": "Mã đơn hàng", "date_col": "Ngày đặt hàng",
        "status_col": "Trạng thái đơn hàng", "amount_col": "Thành tiền", "mode": "revenue",
        "period": {"from": "2026-07-01", "to": "2026-07-31"},
    }
    unresolved = execute_tool(store, {"tool": "revenue_clean", "args": args})
    assert unresolved["suggested_type"] == "unanswerable"
    assert unresolved["evidence"]["unknown_status_rows"] == 1

    frame.loc[0, "Trạng thái đơn hàng"] = "huy"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"sales": frame}, "combined_tables": {}}, stream)
    cancelled = execute_tool(BusinessStore({"bundle_pkl": str(path)}), {"tool": "revenue_clean", "args": args})
    assert cancelled["value"] == 100


@pytest.mark.parametrize("explicit_code", [False, True])
def test_revenue_rank_excludes_cancelled_returned_and_walkin_orders(tmp_path, explicit_code) -> None:
    orders = pd.DataFrame({
        "Mã đơn": ["A", "B", "C", "D", "E"],
        "Mã KH": ["C1", "C1", "C2", "C3", None],
        "Khách hàng": ["An", "An", "Bình", "Cẩm", "Khách lẻ"],
        "Tình trạng đơn": ["Đã giao", "Huỷ", "Đã giao", "Chờ giao", "Đã giao"],
        "Tiền hàng": [100, 500, 300, 150, 1000],
    })
    returns = pd.DataFrame({"Mã đơn trả": ["C"]})
    tables, manifest = normalize_common_tables({"orders": orders, "returns": returns})
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": tables, "combined_tables": {}}, stream)
    args = {
        "tables": ["orders"], "order_id_col": "Mã đơn",
        "amount_col": "Tiền hàng", "return_table": "returns",
        "return_order_id_col": "Mã đơn trả",
        "entity_col": "Khách hàng", "entity_type": "customer",
        "mode": "rank", "output_format": "table", "k": 10,
    }
    if explicit_code:
        args["code_col"] = "Mã KH"
        args["status_col"] = "Tình trạng đơn"
    result = execute_tool(BusinessStore({"bundle_pkl": str(path), "schema_manifest": manifest}), {
        "tool": "revenue_clean", "args": args,
    })
    assert result["value"]["rows"] == [["Cẩm", 150], ["An", 100]]
    assert result["evidence"]["valid_orders"] == 3
    assert result["evidence"]["total_entities"] == 2
    assert result["evidence"]["excluded_uncoded_customer_rows"] == 1
    if explicit_code:
        with pytest.raises(ToolPlanError, match="does not support comparison variants"):
            execute_tool(BusinessStore({"bundle_pkl": str(path), "schema_manifest": manifest}), {
                "tool": "revenue_clean", "args": {**args, "variants": [{"filters": []}]},
            })
        with pytest.raises(ToolPlanError, match="comparisons require numeric modes"):
            execute_tool(BusinessStore({"bundle_pkl": str(path), "schema_manifest": manifest}), {
                "tool": "revenue_clean", "args": {
                    **args, "mode": "compare_diff", "metric_mode": "rank", "variants": [{}, {}],
                },
            })


def test_revenue_rank_uses_base_quantity_and_checks_selected_rows(tmp_path) -> None:
    sales = pd.DataFrame({
        "Mã đơn": ["A", "B", "C", "D", "E"],
        "Mặt hàng": ["Sữa", "Bánh", "Kẹo", "Trà", "Phí phục vụ"],
        "Trạng thái": ["Đã giao", "Đã giao", "Huỷ", "Trả hàng", "Đã giao"],
        "Số lượng lẻ": [10, 2, "không rõ", 40, 100],
        "Tiền hàng": [100, 500, 100, 100, 100],
        "__source_file__": ["sales.csv"] * 5,
        "__sheet__": ["csv"] * 5,
        "__source_row__": [2, 3, 4, 5, 6],
    })
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path)})
    args = {
        "tables": ["sales"], "order_id_col": "Mã đơn", "status_col": "Trạng thái",
        "entity_col": "Mặt hàng", "entity_type": "item", "mode": "rank",
        "metric": {"op": "sum", "column": "Số lượng lẻ", "number_kind": "qty"},
        "output_format": "table", "k": 10,
    }
    ranked = execute_tool(store, {"tool": "revenue_clean", "args": args})
    assert ranked["value"]["rows"] == [["Sữa", 10], ["Bánh", 2]]
    by_revenue = execute_tool(store, {"tool": "revenue_clean", "args": {
        **args, "metric": None, "amount_col": "Tiền hàng",
    }})
    assert by_revenue["value"]["rows"] == [["Bánh", 500], ["Sữa", 100]]

    sales.loc[1, "Số lượng lẻ"] = "không rõ"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales}, "combined_tables": {}}, stream)
    unresolved = execute_tool(BusinessStore({"bundle_pkl": str(path)}), {
        "tool": "revenue_clean", "args": args,
    })
    assert unresolved["suggested_type"] == "unanswerable"
    assert unresolved["evidence"]["unanswerable_reason"] == "invalid_quantity_values"
    assert unresolved["evidence"]["invalid_quantity_rows"] == 1
    assert unresolved["evidence"]["invalid_quantity_examples"][0]["__source_row__"] == 3
