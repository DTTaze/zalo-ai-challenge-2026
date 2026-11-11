"""Shared order status evidence for common and legacy normalization."""

from __future__ import annotations

import pickle

import pandas as pd

from src.data.common_normalizer import normalize_common_tables
from src.data.data_store import BusinessStore
from src.data.order_status import order_status
from src.data.query_tools import execute_tool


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
