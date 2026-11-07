"""Business-rule regression checks for the local DB query tools."""

from __future__ import annotations

import pickle

import pandas as pd
import pytest

from src.data.data_store import BusinessStore
from src.data.query_tools import ToolPlanError, execute_tool


@pytest.fixture
def store(tmp_path):
    sales = pd.DataFrame(
        [
            ["A", "X", "01/06", "hoàn thành", 100],
            ["A", "X", None, None, 50],
            ["A", "X", None, None, 50],  # duplicate export row in the same order
            ["B", "X", "02/06", "huỷ", 200],
            ["C", "Y", "03/06", "hoàn thành", 70],
            ["D", "X", "01/07", "hoàn thành", 300],
        ],
        columns=["HĐ", "Tên hàng", "Ngày", "Trạng thái", "TT"],
    )
    sales["__source_file__"] = "sales.xlsx"
    sales["__sheet__"] = "T06-2026"
    sales["__sheet_year__"] = 2026
    sales["SL"] = [1, 2, 2, 1, 1, 3]
    catalog = pd.DataFrame({"Tên hàng": ["X", "Y"], "Nhóm": ["đồ dùng", "đồ chơi"], "Quy đổi": [2, 3]})
    payments = pd.DataFrame({"Ngày trả": ["15/06", "15/07"], "Tiền trả": [200, 220], "__sheet_year__": [2026, 2026]})
    order_lines = pd.DataFrame({"MaHoaDon": ["A", "B", "C"], "MaHangHoa": ["RX", "RX", "OTC"], "TriGia": [100, 200, 300]})
    orders = pd.DataFrame({"MaHoaDon": ["A", "B", "C"], "NgayLap": pd.to_datetime(["2025-12-03", "2025-12-04", "2025-12-05"]), "TinhTrang": ["completed", "cancelled", "completed"]})
    medicines = pd.DataFrame({"MaHangHoa": ["RX", "OTC"], "BanTheoDon": [1, 0]})
    bundle_path = tmp_path / "bundle.pkl"
    with bundle_path.open("wb") as fh:
        pickle.dump({"tables": {"sales": sales, "products": catalog, "payments": payments,
                                "chi_tiet_don": order_lines, "don_hang": orders,
                                "thong_tin_thuoc": medicines}, "combined_tables": {}}, fh)
    return BusinessStore({"bundle_pkl": str(bundle_path)})


def _base_args():
    return {
        "tables": ["sales"],
        "prep": {"ffill_group_by": "HĐ", "ffill": ["Ngày", "Trạng thái"], "dedupe_exact": True},
        "join": {"table": "products", "left_on": "Tên hàng", "right_on": "Tên hàng", "columns": ["Nhóm"]},
        "filters": [{"column": "Trạng thái", "op": "not_contains", "value": "huỷ"}],
        "period": {"column": "Ngày", "from": "2026-06-01", "to": "2026-06-30"},
        "metric": {"op": "sum", "column": "TT", "round_decimals": 0},
    }


def test_sales_total_uses_sheet_year_and_deduplicates_within_order(store):
    args = _base_args()
    args["filters"].append({"column": "dim__Nhóm", "op": "eq", "value": "đồ dùng"})
    result = execute_tool(store, {"tool": "aggregate", "args": args})
    assert result["value"] == 150
    assert result["evidence"]["rows_in_period"] == 2
    assert result["evidence"]["data_date_min"] == "2026-06-01"


def test_compare_ratio_and_outside_range(store):
    args = _base_args()
    ratio = execute_tool(store, {"tool": "ratio", "args": {
        **args,
        "variants": [
            {"filters": [{"column": "dim__Nhóm", "op": "eq", "value": "đồ dùng"}]},
            {},
        ],
    }})
    assert ratio["value"] == 68.18  # 150 / (150 + 70)

    args["filters"].append({"column": "dim__Nhóm", "op": "eq", "value": "đồ dùng"})
    compared = execute_tool(store, {"tool": "compare", "args": {
        **args,
        "variants": [
            {"period": {"column": "Ngày", "from": "2026-06-01", "to": "2026-06-30"}},
            {"period": {"column": "Ngày", "from": "2026-07-01", "to": "2026-07-31"}},
        ],
    }})
    assert compared["value"] == -150

    args["period"] = {"column": "Ngày", "from": "2027-01-01", "to": "2027-01-31"}
    outside = execute_tool(store, {"tool": "aggregate", "args": args})
    assert outside["suggested_type"] == "unanswerable"
    assert outside["value"] is None


def test_unknown_column_is_rejected(store):
    args = _base_args()
    args["metric"] = {"op": "sum", "column": "imaginary"}
    with pytest.raises(ToolPlanError, match="not present"):
        execute_tool(store, {"tool": "aggregate", "args": args})


def test_unit_conversion_and_balance_across_sources(store):
    args = _base_args()
    args["join"]["columns"].append("Quy đổi")
    args["filters"].append({"column": "dim__Nhóm", "op": "eq", "value": "đồ dùng"})
    converted = execute_tool(store, {"tool": "convert_units", "args": {
        **args, "quantity_column": "SL", "factor_column": "dim__Quy đổi",
    }})
    assert converted["value"] == 6

    sales_query = _base_args()
    sales_query["period"] = {"column": "Ngày", "from": "2026-01-01", "to": "2026-12-31"}
    payment_query = {
        "tables": ["payments"],
        "period": {"column": "Ngày trả", "from": "2026-01-01", "to": "2026-12-31"},
        "metric": {"op": "sum", "column": "Tiền trả"},
    }
    balance = execute_tool(store, {"tool": "balance", "args": {"terms": [
        {"sign": 1, "query": sales_query},
        {"sign": -1, "query": payment_query},
    ]}})
    assert balance["value"] == 100  # 520 in valid sales - 420 paid


def test_entity_resolution_keeps_original_spelling(store):
    result = execute_tool(store, {"tool": "resolve_entity", "args": {
        "tables": ["products"], "column": "Nhóm", "query": "do dung",
    }})
    assert result["value"][0]["value"] == "đồ dùng"
    assert result["value"][0]["normalized_exact"] is True


def test_two_ordered_joins_filter_prescription_revenue(store):
    args = {
        "tables": ["chi_tiet_don"],
        "join": [
            {"table": "don_hang", "left_on": "MaHoaDon", "right_on": "MaHoaDon",
             "columns": ["NgayLap", "TinhTrang"]},
            {"table": "thong_tin_thuoc", "left_on": "MaHangHoa", "right_on": "MaHangHoa",
             "columns": ["BanTheoDon"]},
        ],
        "filters": [
            {"column": "dim__TinhTrang", "op": "neq", "value": "cancelled"},
            {"column": "dim__BanTheoDon", "op": "eq", "value": 1},
        ],
        "period": {"column": "dim__NgayLap", "from": "2025-12-01", "to": "2025-12-31"},
        "metric": {"op": "sum", "column": "TriGia", "number_kind": "money"},
    }
    result = execute_tool(store, {"tool": "aggregate", "args": args})
    assert result["value"] == 100
    assert result["evidence"]["rows_in_period"] == 1

    args["join"][1]["columns"] = ["BanTheoDon", "MaHangHoa"]
    result = execute_tool(store, {"tool": "aggregate", "args": args})
    assert result["value"] == 100


def test_lookup_timestamp_is_json_serializable(store):
    import json

    result = execute_tool(store, {"tool": "lookup", "args": {
        "tables": ["don_hang"], "columns": ["MaHoaDon", "NgayLap"], "limit": 1,
    }})
    assert json.loads(json.dumps(result))["value"][0]["NgayLap"] == "2025-12-03T00:00:00"
