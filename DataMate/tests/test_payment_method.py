"""Payment labels have one meaning on the public export and shared query path."""

import pickle

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.payment_method import payment_method
from src.data.query_tools import execute_tool
from src.data.schema_normalizer import annotate_orders, payment_method as public_payment_method
from src.data.sales_channel import is_marketplace_channel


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
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"orders": orders, "payments": payments}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path)})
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
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"orders": orders, "payments": payments}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path)})
    args = {
        "order_table": "orders", "payment_table": "payments",
        "order_id_col": "Mã đơn", "payment_order_id_col": "Mã đơn",
        "order_date_col": "Ngày", "payment_date_col": "Ngày thu",
        "order_total_col": "Tổng", "payment_amount_col": "Tiền thu",
        "payment_method_col": "PTTT", "channel_col": "Kênh bán",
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
