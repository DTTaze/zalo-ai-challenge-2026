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
