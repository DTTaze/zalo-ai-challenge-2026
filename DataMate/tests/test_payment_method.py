"""Payment labels have one meaning on the public export and shared query path."""

import pickle

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.common_normalizer import normalize_common_tables
from src.data.payment_method import payment_method
from src.data.query_tools import execute_tool
from src.data.schema_normalizer import annotate_orders, payment_method as public_payment_method
from src.data.sales_channel import is_marketplace_channel
from src.data.semantic_columns import semantic_aliases


def test_payment_method_variants_and_unknown():
    labels = {
        "Trả góp": "Ghi nợ",
        "Mua chịu": "Ghi nợ",
        "Công nợ": "Ghi nợ",
        "Thu hộ (COD)": "COD",
        "Tiền mặt": "Tiền mặt",
        "Chuyển khoản": "Chuyển khoản",
        "Chờ đối soát": None,
        None: None,
    }
    for source, expected in labels.items():
        assert payment_method(source) == expected
        assert public_payment_method(source) == expected


def test_debt_flow_uses_shared_payment_classifier(tmp_path):
    orders = pd.DataFrame({
        "Mã đơn": ["GOP", "CHIU", "COD", "CASH", "LATER"],
        "Ngày": ["2026-07-01", "2026-07-02", "2026-07-03", "2026-07-04", "2026-08-01"],
        "Tổng": [100, 80, 200, 50, 70],
        "PTTT": ["Trả góp", "Mua chịu", "Thu hộ (COD)", "Tiền mặt", "Chờ đối soát"],
    })
    payments = pd.DataFrame({
        "Mã đơn": ["GOP", "GOP", "CHIU"],
        "Ngày thu": ["2026-07-01", "2026-07-10", "2026-07-11"],
        "Tiền thu": [20, 30, 10],
    })
    tables, manifest = normalize_common_tables({"orders": orders, "payments": payments})
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": tables, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path), "schema_manifest": manifest})
    args = {
        "order_table": "orders", "payment_table": "payments",
        "order_id_col": "Mã đơn", "payment_order_id_col": "Mã đơn",
        "order_date_col": "Ngày", "payment_date_col": "Ngày thu",
        "order_total_col": "Tổng", "payment_amount_col": "Tiền thu",
        "payment_method_col": "PTTT",
        "period": {"from": "2026-07-01", "to": "2026-07-31"},
        "mode": "both",
    }
    result = execute_tool(store, {"tool": "debt_flow", "args": args})
    assert result["value"] == [160, 40]

    orders.loc[orders["Mã đơn"] == "LATER", "Ngày"] = "2026-07-05"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"orders": orders, "payments": payments}, "combined_tables": {}}, stream)
    result = execute_tool(BusinessStore({"bundle_pkl": str(path)}), {"tool": "debt_flow", "args": args})
    assert result["suggested_type"] == "unanswerable"
    assert result["evidence"]["unanswerable_reason"] == "unresolved_payment_method"

    repayment = execute_tool(BusinessStore({"bundle_pkl": str(path)}), {"tool": "debt_flow", "args": {
        **args, "mode": "repayment",
    }})
    assert repayment["value"] == 40


def test_marketplace_channel_applies_to_both_debt_modes(tmp_path):
    assert is_marketplace_channel("Sàn TMĐT")
    assert is_marketplace_channel("Bán qua Shopee")
    assert not is_marketplace_channel("Sản phẩm tại quầy")

    orders = pd.DataFrame({
        "Mã đơn": ["MARKET", "COUNTER"],
        "Ngày": ["2026-07-01", "2026-07-01"],
        "Tổng": [100, 70],
        "PTTT": ["Ghi nợ", "Ghi nợ"],
        "Kênh bán": ["Sàn TMĐT", "Sản phẩm tại quầy"],
    })
    payments = pd.DataFrame({
        "Mã đơn": ["COUNTER"], "Ngày thu": ["2026-07-10"], "Tiền thu": [10],
    })
    tables, manifest = normalize_common_tables({"orders": orders, "payments": payments})
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": tables, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path), "schema_manifest": manifest})
    args = {
        "order_table": "orders", "payment_table": "payments",
        "order_id_col": "Mã đơn", "payment_order_id_col": "Mã đơn",
        "order_date_col": "Ngày", "payment_date_col": "Ngày thu",
        "order_total_col": "Tổng", "payment_amount_col": "Tiền thu",
        "payment_method_col": "phuong_thuc_thanh_toan", "channel_col": "kenh_ban",
    }
    period_result = execute_tool(store, {"tool": "debt_flow", "args": {
        **args, "period": {"from": "2026-07-01", "to": "2026-07-31"}, "mode": "both",
    }})
    assert period_result["value"] == [70, 10]
    cumulative_result = execute_tool(store, {"tool": "debt_flow", "args": {
        **args, "cutoff_date": "2026-07-31", "mode": "total_outstanding",
    }})
    assert cumulative_result["value"] == 60


def test_public_export_uses_same_marketplace_rule():
    orders = pd.DataFrame({
        "Mã đơn": ["COUNTER", "MARKET"],
        "Trạng thái": ["xong", "xong"],
        "Hình thức thanh toán": ["Ghi nợ", "Ghi nợ"],
        "Kênh": ["Sản phẩm tại quầy", "Sàn TMĐT"],
    })
    annotate_orders(orders, "Mã đơn", "Trạng thái")
    assert orders["Được tính công nợ"].tolist() == [1, 0]


def test_common_catalog_profiles_payment_labels_without_changing_source(tmp_path):
    frame = pd.DataFrame({
        "PTTT": ["Trả góp", "Thu hộ (COD)", "Chờ đối soát", None],
        "Kênh bán": ["Tại quầy", "Shopee", "Tại quầy", "Tại quầy"],
        "__source_file__": ["orders.csv"] * 4,
        "__sheet__": ["csv"] * 4,
        "__source_row__": [2, 3, 4, 5],
    })
    tables, manifest = normalize_common_tables({"orders": frame})
    details = manifest["tables"]["orders"]
    assert tables["orders"]["PTTT"].tolist() == frame["PTTT"].tolist()
    assert details["semantic_aliases"]["phuong_thuc_thanh_toan"] == "PTTT"
    assert details["semantic_aliases"]["kenh_ban"] == "Kênh bán"
    profile = details["payment_method_profile"]
    assert profile["counts"]["Ghi nợ"] == 1
    assert profile["counts"]["COD"] == 1
    assert profile["unknown_rows"] == 1
    assert profile["empty_rows"] == 1
    assert profile["unknown_examples"] == [
        {"value": "Chờ đối soát", "file": "orders.csv", "sheet": "csv", "row": 4},
    ]

    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": tables, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path), "schema_manifest": manifest})
    catalog = execute_tool(store, {"tool": "catalog", "args": {"tables": ["orders"]}})["value"]
    mapping = execute_tool(store, {"tool": "column_mapping", "args": {"table": "orders"}})["value"]
    assert catalog["orders"]["payment_method_profile"]["unknown_rows"] == 1
    assert "unknown_examples" not in catalog["orders"]["payment_method_profile"]
    assert mapping["orders"]["payment_method_profile"]["unknown_examples"] == profile["unknown_examples"]


def test_payment_alias_conflict_does_not_select_a_column():
    frame = pd.DataFrame({"PTTT": ["Ghi nợ"], "Hình thức thanh toán": ["Tiền mặt"]})
    aliases, conflicts, _ = semantic_aliases(frame)
    assert "phuong_thuc_thanh_toan" not in aliases
    assert conflicts["phuong_thuc_thanh_toan"] == ["PTTT", "Hình thức thanh toán"]
