"""Business-rule regression checks for the local DB query tools."""

from __future__ import annotations

import pickle
from pathlib import Path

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
    assert result["evidence"]["joins"][0]["unmatched_non_null_rows"] == 0
    assert result["evidence"]["joins"][0]["matched_non_null_rows"] == result["evidence"]["loaded_rows"]


def test_join_does_not_match_null_keys_and_rejects_ambiguous_names(tmp_path):
    sales = pd.DataFrame({"Mã": [None, "A", "B"], "Tiền": [100, 200, 300]})
    products = pd.DataFrame({"Mã": [None, "A"], "Nhóm": ["unknown", "known"]})
    bundle = tmp_path / "join_bundle.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales, "products": products}, "combined_tables": {}}, stream)
    local = BusinessStore({"bundle_pkl": str(bundle)})
    args = {
        "tables": ["sales"],
        "join": {"table": "products", "left_on": "Mã", "right_on": "Mã", "columns": ["Nhóm"]},
        "columns": ["Mã", "dim__Nhóm"],
    }

    result = execute_tool(local, {"tool": "lookup", "args": args})

    assert result["value"] == [
        {"Mã": None, "dim__Nhóm": None},
        {"Mã": "A", "dim__Nhóm": "known"},
        {"Mã": "B", "dim__Nhóm": None},
    ]
    assert result["evidence"]["joins"][0]["matched_non_null_rows"] == 1
    assert result["evidence"]["joins"][0]["unmatched_non_null_rows"] == 1

    products = pd.DataFrame({"Mã": ["A", "A"], "Nhóm": ["x", "y"]})
    ambiguous_bundle = tmp_path / "ambiguous_bundle.pkl"
    with ambiguous_bundle.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales, "products": products}, "combined_tables": {}}, stream)
    ambiguous = BusinessStore({"bundle_pkl": str(ambiguous_bundle)})
    with pytest.raises(ToolPlanError, match="not unique"):
        execute_tool(ambiguous, {"tool": "lookup", "args": args})


def test_composite_join_matches_product_and_unit_without_multiplying_rows(tmp_path):
    sales = pd.DataFrame({
        "Tên sản phẩm": ["Sữa A", "Sữa A", "Nước B", "Sữa A"],
        "Đơn vị tính": ["lốc", "hộp", "chai", None],
        "Số lượng": [2, 3, 1, 4],
    })
    rules = pd.DataFrame({
        "Tên sản phẩm": ["Sữa A", "Sữa A", "Nước B"],
        "Đơn vị quy đổi": ["lốc", "hộp", "chai"],
        "Hệ số": [6, 1, 12],
    })
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales, "rules": rules}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path)})
    join = {"table": "rules", "left_on": ["Tên sản phẩm", "Đơn vị tính"],
            "right_on": ["Tên sản phẩm", "Đơn vị quy đổi"], "columns": ["Hệ số"]}
    lookup = execute_tool(store, {"tool": "lookup", "args": {
        "tables": ["sales"], "join": join, "columns": ["Tên sản phẩm", "Đơn vị tính", "dim__Hệ số"],
    }})
    assert [row["dim__Hệ số"] for row in lookup["value"]] == [6, 1, 12, None]
    assert lookup["evidence"]["joins"][0]["matched_non_null_rows"] == 3
    assert lookup["evidence"]["joins"][0]["null_left_rows"] == 1

    rules.loc[1, "Đơn vị quy đổi"] = "lốc"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"sales": sales, "rules": rules}, "combined_tables": {}}, stream)
    with pytest.raises(ToolPlanError, match="not unique"):
        execute_tool(BusinessStore({"bundle_pkl": str(path)}), {"tool": "lookup", "args": {
            "tables": ["sales"], "join": join, "columns": ["dim__Hệ số"],
        }})
    with pytest.raises(ToolPlanError, match="same number"):
        execute_tool(store, {"tool": "lookup", "args": {
            "tables": ["sales"], "join": {**join, "right_on": "Tên sản phẩm"},
            "columns": ["dim__Hệ số"],
        }})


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


def test_aggregate_variants_can_return_extreme_period_label(store):
    args = _base_args()
    args["period"] = None
    args["variants"] = [
        {"period": {"column": "Ngày", "from": "2026-06-01", "to": "2026-06-30"}},
        {"period": {"column": "Ngày", "from": "2026-07-01", "to": "2026-07-31"}},
    ]
    args["variant_output"] = "max_period"
    result = execute_tool(store, {"tool": "aggregate", "args": args})
    assert result["value"] == "7/2026"
    assert result["evidence"]["selected_value"] == 300


def test_unknown_column_is_rejected(store):
    args = _base_args()
    args["metric"] = {"op": "sum", "column": "imaginary"}
    with pytest.raises(ToolPlanError, match="not present"):
        execute_tool(store, {"tool": "aggregate", "args": args})


def test_sql_qualified_column_suffix_is_accepted(store):
    args = _base_args()
    args["metric"]["column"] = "sales.TT"
    result = execute_tool(store, {"tool": "aggregate", "args": args})
    assert result["value"] == 220


def test_revenue_rank_mode_is_inferred_from_entity_metric(store):
    result = execute_tool(store, {"tool": "revenue_clean", "args": {
        "tables": ["sales"],
        "prep": {"ffill_group_by": "HĐ", "ffill": ["Ngày", "Trạng thái"], "dedupe_exact": True},
        "order_id_col": "HĐ",
        "date_col": "Ngày",
        "status_col": "Trạng thái",
        "entity_col": "Tên hàng",
        "entity_type": "item",
        "metric": {"op": "sum", "column": "SL", "number_kind": "qty"},
        "period": {"from": "2026-06-01", "to": "2026-06-30"},
        "k": 1,
    }})
    assert result["value"] == ["X"]


def test_debt_flow_reports_all_missing_required_columns(tmp_path):
    bundle = tmp_path / "debt_missing.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"orders": pd.DataFrame(), "payments": pd.DataFrame()}, "combined_tables": {}}, stream)
    local = BusinessStore({"bundle_pkl": str(bundle)})
    with pytest.raises(ToolPlanError, match="order_date_col, payment_date_col"):
        execute_tool(local, {"tool": "debt_flow", "args": {
            "order_table": "orders", "payment_table": "payments",
            "order_id_col": "id", "payment_order_id_col": "id",
            "order_total_col": "total", "payment_amount_col": "amount",
        }})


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


def test_rank_tool_excludes_non_eligible_and_sorts(store):
    args = {
        "tables": ["sales"],
        "entity_col": "Tên hàng",
        "entity_type": "item",
        "metric": {"op": "sum", "column": "TT", "number_kind": "money"},
        "k": 2,
        "output_format": "list"
    }
    result = execute_tool(store, {"tool": "rank", "args": args})
    assert result["value"] == ["X", "Y"]

    # Table format
    args["output_format"] = "table"
    args["table_columns"] = ["hang", "tong_tien"]
    res_table = execute_tool(store, {"tool": "rank", "args": args})
    assert res_table["value"]["columns"] == ["hang", "tong_tien"]
    assert res_table["value"]["rows"][0][0] == "X"


def test_debt_flow_tool(tmp_path):
    orders = pd.DataFrame({
        "MaDon": ["ORD1", "ORD2"],
        "NgayLap": ["2026-07-10", "2026-07-20"],
        "TongTien": [100000, 50000],
        "PTTT": ["Ghi nợ", "Tiền mặt"],
        "TinhTrang": ["xong", "xong"],
        "Khach": ["Khach A", "Khach B"]
    })
    payments = pd.DataFrame({
        "MaDon": ["ORD1", "ORD1", "ORD1"],
        "NgayThu": ["2026-07-10", "2026-07-25", "2026-08-05"],
        "SoTien": [40000, 30000, 30000]
    })
    bundle = tmp_path / "debt_bundle.pkl"
    with bundle.open("wb") as fh:
        pickle.dump({"tables": {"orders": orders, "payments": payments}, "combined_tables": {}}, fh)
    debt_store = BusinessStore({"bundle_pkl": str(bundle)})

    plan = {
        "tool": "debt_flow",
        "args": {
            "order_table": "orders",
            "payment_table": "payments",
            "order_id_col": "MaDon",
            "payment_order_id_col": "MaDon",
            "order_date_col": "NgayLap",
            "payment_date_col": "NgayThu",
            "order_total_col": "TongTien",
            "payment_amount_col": "SoTien",
            "payment_method_col": "PTTT",
            "status_col": "TinhTrang",
            "customer_col": "Khach",
            "customer_filter": "Khach A",
            "period": {"from": "2026-07-01", "to": "2026-07-31"},
            "mode": "both"
        }
    }
    res = execute_tool(debt_store, plan)
    # Order 1 total: 100,000. Same day paid: 40,000. New debt = 60,000.
    # Repayment in July: 30,000 on 2026-07-25.
    assert res["value"] == [60000, 30000]


def test_subtotal_rows_stripped_immediately_with_and_without_group_key(tmp_path):
    dirty = pd.DataFrame({
        "Mã đơn hàng": ["ORD1", None, "ORD2", None],
        "Ngày đặt hàng": ["2025-05-01", None, "2025-05-02", None],
        "Trạng thái đơn hàng": ["Đã hoàn thành", None, "Đã hoàn thành", None],
        "Tên khách hàng": ["Khách A", "Tổng ngày 01/05", "Khách B", "Cộng"],
        "Tổng tiền": ["100,000", "100,000", "200,000", "300,000"],
    })
    bundle = tmp_path / "dirty_bundle.pkl"
    with bundle.open("wb") as fh:
        pickle.dump({"tables": {"DonHang": dirty}, "combined_tables": {}}, fh)
    dirty_store = BusinessStore({"bundle_pkl": str(bundle)})

    # 1. Without group_key
    res_no_gk = execute_tool(dirty_store, {
        "tool": "aggregate",
        "args": {
            "tables": ["DonHang"],
            "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money", "round_decimals": 0},
        },
    })
    assert res_no_gk["value"] == 300000

    # 2. With group_key
    res_with_gk = execute_tool(dirty_store, {
        "tool": "aggregate",
        "args": {
            "tables": ["DonHang"],
            "prep": {"ffill_group_by": "Mã đơn hàng", "ffill": ["Ngày đặt hàng", "Trạng thái đơn hàng"]},
            "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money", "round_decimals": 0},
        },
    })
    assert res_with_gk["value"] == 300000


def test_dedupe_exact_ignores_source_row_locator(tmp_path):
    rows = pd.DataFrame({
        "Mã hóa đơn": ["HD1", "HD1"],
        "Tên hàng": ["Món A", "Món A"],
        "Số lượng": [2, 2],
        "__source_file__": ["sales.xlsx", "sales.xlsx"],
        "__sheet__": ["T09", "T09"],
        "__source_row__": [10, 11],
    })
    bundle = tmp_path / "duplicate_export.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"details": rows}, "combined_tables": {}}, stream)
    local = BusinessStore({"bundle_pkl": str(bundle)})
    result = execute_tool(local, {"tool": "aggregate", "args": {
        "tables": ["details"],
        "prep": {"dedupe_exact": True},
        "metric": {"op": "sum", "column": "Số lượng", "number_kind": "qty"},
    }})
    assert result["value"] == 2


def test_group_having_count_and_top_customer_schema_compiler(tmp_path):
    from src.agents.tool_agent import _repair_common_tool_args

    sales = pd.DataFrame({
        "Mã đơn hàng": ["A1", "A2", "A3", "A4", "B1", "B2", "C1"],
        "Ngày": ["2025-04-01"] * 7,
        "Khách hàng": ["An"] * 4 + ["Bình"] * 2 + ["Khách lẻ"],
        "Trạng thái": ["xong"] * 7,
        "Tổng tiền": [10] * 7,
    })
    bundle = tmp_path / "customer_orders.pkl"
    with bundle.open("wb") as stream:
        pickle.dump({"tables": {"orders": sales}, "combined_tables": {}}, stream)
    local = BusinessStore({"bundle_pkl": str(bundle)})

    grouped = execute_tool(local, {"tool": "aggregate", "args": {
        "tables": ["orders"],
        "group_by": ["Khách hàng"],
        "metric": {"op": "count_distinct", "column": "Mã đơn hàng"},
        "having": {"op": "gte", "value": 3},
        "group_result": "count",
        "limit": None,
    }})
    assert grouped["value"] == 1

    decision = {"mode": "tool", "tool": "rank", "args": {"tables": ["orders"]}}
    _repair_common_tool_args(
        decision, "Ai là khách có số đơn mua nhiều nhất trong tháng 4 năm 2025?", "2025-05-01", local,
    )
    result = execute_tool(local, decision)
    assert result["value"] == [{"group": {"Khách hàng": "An"}, "value": 4}]


def test_revenue_clean_and_negative_return_log_rows(tmp_path):
    # Simulates multi-row orders with partial return, negative cross-month return log row, and subtotal row
    raw = pd.DataFrame({
        "Mã hóa đơn": ["ORD0", "ORD1", None, "ORD2", "ORD2", "ORD3", None],
        "Ngày giao dịch": ["01/03/2026", "01/03/2026", None, "02/03/2026", "03/03/2026", "04/03/2026", None],
        "Status": ["Trả hàng", "đã lấy", None, "đã lấy", "Trả hàng", "Đã hủy đơn", None],
        "Hàng": ["Cà phê", "Trà đào", "Bánh ngọt", "Trà sữa", "Trà sữa", "Sinh tố", "Cộng"],
        "so_luong": [-1.0, 1.0, 1.0, 2.0, -1.0, 1.0, None],
        "Trị giá": ["-30.000đ", "40.000đ", "60.000đ", "80.000đ", "-40.000đ", "50.000đ", "190tr000"],
    })
    bundle = tmp_path / "rev_bundle.pkl"
    with bundle.open("wb") as fh:
        pickle.dump({"tables": {"SoBanHang": raw}, "combined_tables": {}}, fh)
    rev_store = BusinessStore({"bundle_pkl": str(bundle)})

    # ORD0: negative-only return log row from previous month -> stripped from March placements
    # ORD1: valid order (40k + 60k = 100k)
    # ORD2: has a return row (-1.0 / Trả hàng) -> entire order ORD2 excluded from revenue, but counted in cancel_rate denominator
    # ORD3: cancelled order -> excluded from revenue, counted as numerator & denominator in cancel_rate
    rev = execute_tool(rev_store, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["SoBanHang"],
            "order_id_col": "Mã hóa đơn",
            "date_col": "Ngày giao dịch",
            "amount_col": "Trị giá",
            "status_col": "Status",
            "period": {"from": "2026-03-01", "to": "2026-03-31"},
            "mode": "revenue",
        },
    })
    assert rev["value"] == 100000

    cnt = execute_tool(rev_store, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["SoBanHang"],
            "order_id_col": "Mã hóa đơn",
            "date_col": "Ngày giao dịch",
            "status_col": "Status",
            "period": {"from": "2026-03-01", "to": "2026-03-31"},
            "mode": "order_count",
        },
    })
    assert cnt["value"] == 1

    cancel_rate = execute_tool(rev_store, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["SoBanHang"],
            "order_id_col": "Mã hóa đơn",
            "date_col": "Ngày giao dịch",
            "status_col": "Status",
            "period": {"from": "2026-03-01", "to": "2026-03-31"},
            "mode": "cancel_rate",
        },
    })
    # Denominator = 3 orders placed in March (ORD1, ORD2, ORD3; ORD0 is cross-month return log). Numerator = 1 (ORD3).
    assert cancel_rate["value"] == 33.33


def test_three_failed_train_questions_regression():
    """Verify q_a383091ec4c7, q_b710460c01da, and q_f4966c224caa match gold answers 100%."""
    from pathlib import Path
    from src.domain.evaluator import score_single_prediction

    cache_root = Path(".cache/train")
    if not (cache_root / "biz_104" / "meta.pkl").exists():
        pytest.skip("Train cache not available")

    # 1. q_a383091ec4c7 (biz_104): June 2025 vs May 2025 revenue % change -> Gold: -4.62
    with (cache_root / "biz_104" / "meta.pkl").open("rb") as fh:
        st104 = BusinessStore(pickle.load(fh))

    res_a38_compare = execute_tool(st104, {
        "tool": "compare",
        "args": {
            "tables": ["DonHang_ChiTiet"],
            "prep": {
                "ffill_group_by": "Mã đơn hàng",
                "ffill": ["Ngày đặt hàng", "Trạng thái đơn hàng"],
                "dedupe_exact": True,
            },
            "filters": [
                {"column": "Trạng thái đơn hàng", "op": "neq", "value": "Đã hủy"},
                {"column": "Trạng thái đơn hàng", "op": "neq", "value": "Đã hoàn hàng"},
            ],
            "metric": {"op": "sum", "column": "Tổng tiền", "number_kind": "money", "round_decimals": 0},
            "variants": [
                {"period": {"column": "Ngày đặt hàng", "from": "2025-06-01", "to": "2025-06-30"}},
                {"period": {"column": "Ngày đặt hàng", "from": "2025-05-01", "to": "2025-05-31"}},
            ],
            "mode": "percent_change",
        },
    })
    assert res_a38_compare["value"] == -4.62

    res_a38_rev_clean = execute_tool(st104, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["DonHang_ChiTiet"],
            "order_id_col": "Mã đơn hàng",
            "date_col": "Ngày đặt hàng",
            "amount_col": "Tổng tiền",
            "status_col": "Trạng thái đơn hàng",
            "variants": [
                {"period": {"from": "2025-06-01", "to": "2025-06-30"}},
                {"period": {"from": "2025-05-01", "to": "2025-05-31"}},
            ],
            "mode": "compare_percent",
        },
    })
    assert res_a38_rev_clean["value"] == -4.62
    s1, _ = score_single_prediction(
        {"id": "q_a383091ec4c7", "type": "percent", "answer": res_a38_rev_clean["value"]},
        {"id": "q_a383091ec4c7", "type": "percent", "answer": -4.62, "alias": []},
    )
    assert s1 == 1

    # 2. q_b710460c01da (biz_106): Cao Thu Hạnh July 2026 [nợ thêm, trả được] -> Gold: [17000, 8500]
    with (cache_root / "biz_106" / "meta.pkl").open("rb") as fh:
        st106 = BusinessStore(pickle.load(fh))

    res_b71 = execute_tool(st106, {
        "tool": "debt_flow",
        "args": {
            "order_table": "DanhSachHoaDon",
            "payment_table": "SoQuy",
            "order_id_col": "Mã hóa đơn",
            "payment_order_id_col": "Mã hóa đơn",
            "order_date_col": "Thời gian",
            "payment_date_col": "Thời gian",
            "order_total_col": "Tổng sau giảm giá",
            "payment_amount_col": "Giá trị",
            "payment_method_col": "Phương thức thanh toán",
            "status_col": "Trạng thái",
            "customer_col": "Khách hàng",
            "customer_filter": "Cao Thu Hạnh",
            "period": {"from": "2026-07-01", "to": "2026-07-31"},
            "mode": "both",
        },
    })
    assert res_b71["value"] == [17000, 8500]
    s2, _ = score_single_prediction(
        {"id": "q_b710460c01da", "type": "list", "answer": res_b71["value"]},
        {"id": "q_b710460c01da", "type": "list", "answer": [17000, 8500], "alias": []},
    )
    assert s2 == 1

    # 3. q_f4966c224caa (biz_105): March 2026 cancel rate % -> Gold: 2.2
    with (cache_root / "biz_105" / "meta.pkl").open("rb") as fh:
        st105 = BusinessStore(pickle.load(fh))

    res_f49_ratio = execute_tool(st105, {
        "tool": "ratio",
        "args": {
            "tables": ["SoBanHang_2026__Thang 03 2026"],
            "prep": {
                "ffill_group_by": "Mã hóa đơn",
                "ffill": ["Status", "Ngày giao dịch"],
            },
            "period": {
                "column": "Ngày giao dịch",
                "from": "2026-03-01",
                "to": "2026-03-31",
            },
            "metric": {
                "op": "count_distinct",
                "column": "Mã hóa đơn",
                "number_kind": "plain",
                "round_decimals": 2,
            },
            "variants": [
                {"filters": [{"column": "Status", "op": "contains", "value": "hủy"}]},
                {},
            ],
        },
    })
    assert res_f49_ratio["value"] == 2.2

    res_f49_rev_clean = execute_tool(st105, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["SoBanHang_2026__Thang 03 2026"],
            "order_id_col": "Mã hóa đơn",
            "date_col": "Ngày giao dịch",
            "status_col": "Status",
            "period": {"from": "2026-03-01", "to": "2026-03-31"},
            "mode": "cancel_rate",
        },
    })
    assert res_f49_rev_clean["value"] == 2.2
    s3, _ = score_single_prediction(
        {"id": "q_f4966c224caa", "type": "percent", "answer": res_f49_rev_clean["value"]},
        {"id": "q_f4966c224caa", "type": "percent", "answer": 2.2, "alias": []},
    )
    assert s3 == 1


def test_six_new_tool_improvements_synthetic(tmp_path):
    """Test accent/whitespace folding, shift filter, cumulative debt, daily peak/count, cross-sheet returns, and list mode."""
    # 1. Accent & whitespace folding + Shift filter + Daily peak/count + List mode
    sales_jan = pd.DataFrame({
        "Mã đơn": ["HD1", "HD2", "HD3", "HD4", "HD5"],
        "Ngày": ["2026-01-10", "2026-01-10", "2026-01-11", "2026-01-12", "2026-01-15"],
        "Thời gian tạo": ["08:15:00", "09:30:00", "15:20:00", "16:45:00", "10:00:00"],
        "Trạng thái": ["Hoàn thành", "Hoàn thành", "Hoàn thành", "Hoàn thành", "Hoàn thành"],
        "Kênh bán": ["Điện thoại", "Tại quầy", "Tại quầy", "Điện thoại", "Tại quầy"],
        "Mặt hàng": [
            "Thép cuộn phi 8 Hòa Phát",
            "Thép Cuộn Phi 8 Hòa Phát",
            "Thep cuon phi 8 Hoa Phat",
            "Ổ  cắm đôi 3 chấu Panasonic",
            "O cam doi 3 chau Panasonic",
        ],
        "Số lượng hàng": ["50 kg", "70 kg", "7 kg", "10 cái", "5 cái"],
        "Thành tiền": ["500,000", "700,000", "70,000", "1,000,000", "500,000"],
    })
    # Cross-sheet return in February for HD5
    sales_feb = pd.DataFrame({
        "Mã đơn": ["HD5", "HD6"],
        "Ngày": ["2026-02-02", "2026-02-05"],
        "Thời gian tạo": ["11:00:00", "14:10:00"],
        "Trạng thái": ["Trả hàng", "Hoàn thành"],
        "Kênh bán": ["Tại quầy", "Tại quầy"],
        "Mặt hàng": ["Ổ cắm đôi 3 chấu Panasonic", "Thép cuộn phi 8 Hòa Phát"],
        "Số lượng hàng": ["-5 cái", "20 kg"],
        "Thành tiền": ["-500,000", "200,000"],
    })
    combined = pd.concat([sales_jan, sales_feb], ignore_index=True)

    # Cumulative debt tables
    orders_debt = pd.DataFrame({
        "Mã HĐ": ["O1", "O2", "O3", "O4", "O5"],
        "Ngày": ["2026-01-05", "2026-01-10", "2026-01-12", "2026-01-15", "2026-01-18"],
        "Mã KH": ["KH01", "KH02", "KH01", None, "KH03"],
        "Khách hàng": ["Nguyễn Văn A", "Trần Thị B", "Nguyen Van A", "Khách lẻ", "Lê Văn C"],
        "PTTT": ["Ghi nợ", "Chuyển khoản", "Thu hộ (COD)", "Ghi nợ", "Ghi nợ"],
        "Trạng thái": ["Hoàn thành", "Đã trả hàng", "Hoàn thành", "Hoàn thành", "Đã hủy"],
        "Tổng bill": [200000, 300000, 150000, 50000, 400000],
    })
    payments_debt = pd.DataFrame({
        "Mã HĐ": ["O1", "O2"],
        "Ngày thu": ["2026-01-10", "2026-01-12"],
        "Tiền thu": [80000, 100000],
    })

    bundle = tmp_path / "six_improvements.pkl"
    with bundle.open("wb") as fh:
        pickle.dump({
            "tables": {
                "Sales_Jan": sales_jan,
                "Sales_Feb": sales_feb,
                "OrdersDebt": orders_debt,
                "PaymentsDebt": payments_debt,
            },
            "combined_tables": {
                "COMBINED_Sales": combined,
            },
        }, fh)
    st = BusinessStore({"bundle_pkl": str(bundle)})

    # Gap 1: Diacritic & whitespace-folded filter matches all 3 spellings (50 + 70 + 7 = 127)
    res_qty = execute_tool(st, {
        "tool": "aggregate",
        "args": {
            "tables": ["Sales_Jan"],
            "filters": [{"column": "Mặt hàng", "op": "eq", "value": "Thép cuộn phi 8 Hòa Phát"}],
            "metric": {"op": "sum", "column": "Số lượng hàng", "number_kind": "qty", "round_decimals": 0},
        },
    })
    assert res_qty["value"] == 127

    # Gap 5: Cross-sheet return on HD5 propagates to Sales_Jan even when querying only Sales_Jan!
    # Valid orders in Jan = HD1 (500k), HD2 (700k), HD3 (70k), HD4 (1000k). HD5 (500k) excluded due to Feb return!
    res_jan_rev = execute_tool(st, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["Sales_Jan"],
            "order_id_col": "Mã đơn",
            "date_col": "Ngày",
            "amount_col": "Thành tiền",
            "status_col": "Trạng thái",
            "period": {"from": "2026-01-01", "to": "2026-01-31"},
            "mode": "revenue",
        },
    })
    assert res_jan_rev["value"] == 2270000

    # Gap 1 in rank: groups accentless & multi-space variants and outputs clean accented canonical name
    res_rank = execute_tool(st, {
        "tool": "rank",
        "args": {
            "tables": ["Sales_Jan"],
            "filters": [{"column": "Trạng thái", "op": "neq", "value": "Trả hàng"}],
            "entity_col": "Mặt hàng",
            "entity_type": "item",
            "metric": {"op": "sum", "column": "Số lượng hàng", "number_kind": "qty"},
            "k": 2,
        },
    })
    assert res_rank["value"] == ["Thép cuộn phi 8 Hòa Phát", "Ổ cắm đôi 3 chấu Panasonic"]

    # Gap 2: Shift filtering (morning 06:00-13:59 vs afternoon 14:00-21:59)
    # Valid Jan orders: HD1 (08:15, 500k), HD2 (09:30, 700k) -> morning = 1,200,000
    # HD3 (15:20, 70k), HD4 (16:45, 1000k) -> afternoon = 1,070,000
    res_morning = execute_tool(st, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["Sales_Jan"],
            "order_id_col": "Mã đơn",
            "date_col": "Ngày",
            "amount_col": "Thành tiền",
            "status_col": "Trạng thái",
            "period": {"from": "2026-01-01", "to": "2026-01-31"},
            "shift": {"column": "Thời gian tạo", "kind": "morning"},
            "mode": "revenue",
        },
    })
    assert res_morning["value"] == 1200000

    # Gap 4: peak_day and count_days_gte
    # Daily valid totals in Jan: 2026-01-10: 1,200,000; 2026-01-11: 70,000; 2026-01-12: 1,000,000
    res_peak = execute_tool(st, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["Sales_Jan"],
            "order_id_col": "Mã đơn",
            "date_col": "Ngày",
            "amount_col": "Thành tiền",
            "status_col": "Trạng thái",
            "period": {"from": "2026-01-01", "to": "2026-01-31"},
            "mode": "peak_day",
        },
    })
    assert res_peak["value"] == "2026-01-10"

    res_days_gte = execute_tool(st, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["Sales_Jan"],
            "order_id_col": "Mã đơn",
            "date_col": "Ngày",
            "amount_col": "Thành tiền",
            "status_col": "Trạng thái",
            "period": {"from": "2026-01-01", "to": "2026-01-31"},
            "threshold": 1000000,
            "mode": "count_days_gte",
        },
    })
    assert res_days_gte["value"] == 2

    # Gap 6: Multi-variant list mode (Điện thoại = 500k + 1000k = 1500k; Tại quầy = 700k + 70k = 770k)
    res_list = execute_tool(st, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["Sales_Jan"],
            "order_id_col": "Mã đơn",
            "date_col": "Ngày",
            "amount_col": "Thành tiền",
            "status_col": "Trạng thái",
            "period": {"from": "2026-01-01", "to": "2026-01-31"},
            "variants": [
                {"filters": [{"column": "Kênh bán", "op": "eq", "value": "Điện thoại"}]},
                {"filters": [{"column": "Kênh bán", "op": "eq", "value": "Tại quầy"}]},
            ],
            "mode": "list",
        },
    })
    assert res_list["value"] == [1500000, 770000]

    # Gap 3: Cumulative debt modes (O1: 200k - 80k = 120k; O2 returned but unpaid: 300k - 100k = 200k;
    # O3 COD excluded; O4 walk-in 50k included in total_outstanding but excluded from debtor_count/top_k; O5 cancelled excluded)
    res_tot_debt = execute_tool(st, {
        "tool": "debt_flow",
        "args": {
            "order_table": "OrdersDebt",
            "payment_table": "PaymentsDebt",
            "order_id_col": "Mã HĐ",
            "payment_order_id_col": "Mã HĐ",
            "order_date_col": "Ngày",
            "payment_date_col": "Ngày thu",
            "order_total_col": "Tổng bill",
            "payment_amount_col": "Tiền thu",
            "cutoff_date": "2026-01-31",
            "mode": "total_outstanding",
        },
    })
    assert res_tot_debt["value"] == 370000  # 120k + 200k + 50k

    res_debtor_cnt = execute_tool(st, {
        "tool": "debt_flow",
        "args": {
            "order_table": "OrdersDebt",
            "payment_table": "PaymentsDebt",
            "order_id_col": "Mã HĐ",
            "payment_order_id_col": "Mã HĐ",
            "order_date_col": "Ngày",
            "payment_date_col": "Ngày thu",
            "order_total_col": "Tổng bill",
            "payment_amount_col": "Tiền thu",
            "cutoff_date": "2026-01-31",
            "mode": "debtor_count",
        },
    })
    assert res_debtor_cnt["value"] == 2  # KH01, KH02

    res_top_debtors = execute_tool(st, {
        "tool": "debt_flow",
        "args": {
            "order_table": "OrdersDebt",
            "payment_table": "PaymentsDebt",
            "order_id_col": "Mã HĐ",
            "payment_order_id_col": "Mã HĐ",
            "order_date_col": "Ngày",
            "payment_date_col": "Ngày thu",
            "order_total_col": "Tổng bill",
            "payment_amount_col": "Tiền thu",
            "cutoff_date": "2026-01-31",
            "k": 2,
            "mode": "outstanding_top_k",
        },
    })
    assert res_top_debtors["value"] == {
        "columns": ["khach_hang", "so_tien_no"],
        "rows": [["Trần Thị B", 200000], ["Nguyễn Văn A", 120000]],
    }


def test_codex_pilot_missed_question_and_hard_cases_regression():
    """Verify q_db2e7a620398 (missed by Codex in biz_113) and representative hard questions across train cache."""
    import json
    from pathlib import Path
    from src.agents.tool_agent import _repair_common_tool_args
    from src.domain.evaluator import load_jsonl_map, score_single_prediction

    cache_root = Path(".cache/train")
    if not (cache_root / "biz_113" / "meta.pkl").exists():
        pytest.skip("Train cache not available")

    refs = load_jsonl_map(Path("datasets/train/answers.jsonl"))

    def load_store(biz_id: str) -> BusinessStore:
        with (cache_root / biz_id / "meta.pkl").open("rb") as fh:
            return BusinessStore(pickle.load(fh))

    # 1. q_db2e7a620398 (biz_113): The single question Codex missed (120 vs Gold 127)
    st113 = load_store("biz_113")
    res_113 = execute_tool(st113, {
        "tool": "aggregate",
        "args": {
            "tables": ["SoBanHang"],
            "filters": [
                {"column": "Ghi chú TT", "op": "in", "value": ["xong", "đang vận chuyển"]},
                {"column": "Mặt hàng", "op": "eq", "value": "Thép cuộn phi 8 Hòa Phát"},
            ],
            "period": {"column": "Ngày mua", "from": "2026-01-01", "to": "2026-01-31"},
            "metric": {"op": "sum", "column": "Số lượng lẻ", "number_kind": "qty", "round_decimals": 0},
        },
    })
    assert res_113["value"] == 127
    pts, _ = score_single_prediction({"id": "q_db2e7a620398", "type": "number", "answer": res_113["value"]}, refs["q_db2e7a620398"])
    assert pts == 1

    st123 = load_store("biz_123")
    broken_123 = {
        "mode": "tool", "tool": "aggregate", "args": {
            "tables": ["chi_tiet_nhap"],
            "filters": [
                {"column": "MaHangHoa", "op": "eq", "value": "Telfast HD 180mg hộp 3 vỉ x 10 viên"},
                {"column": "NgayNhapKho", "op": "between", "value": ["2025-08-01", "2025-08-31"]},
            ],
            "metric": {"op": "weighted_avg", "columns": ["DonGiaNhap", "SL"],
                       "number_kind": "money", "second_number_kind": "qty", "round_decimals": 0},
        },
    }
    _repair_common_tool_args(
        broken_123,
        "Giá nhập bình quân một hộp Telfast HD 180mg hộp 3 vỉ x 10 viên trong tháng 8 năm 2025 là bao nhiêu?",
        "2026-06-28", st123,
    )
    assert execute_tool(st123, broken_123)["value"] == 211400

    # 2. q_725f54f95253 (biz_101): Peak revenue day in July 2026 -> Gold: "2026-07-30"
    st101 = load_store("biz_101")
    res_101 = execute_tool(st101, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["ban_hang"],
            "order_id_col": "Mã hóa đơn",
            "date_col": "Ngày tháng",
            "amount_col": "Thanh tien",
            "status_col": "Kết quả",
            "period": {"from": "2026-07-01", "to": "2026-07-31"},
            "mode": "peak_day",
        },
    })
    assert res_101["value"] == "2026-07-30"
    pts, _ = score_single_prediction({"id": "q_725f54f95253", "type": "date", "answer": res_101["value"]}, refs["q_725f54f95253"])
    assert pts == 1

    st128 = load_store("biz_128")
    broken_128 = {
        "mode": "tool", "tool": "aggregate", "args": {
            "tables": ["DanhSachHoaDonChiTiet"],
            "prep": {"filter": [
                {"column": "Thời gian", "op": "between", "value": ["2025-09-01", "2025-09-30"]},
                {"column": "Tên hàng", "op": "eq", "value": "Sò huyết xào me"},
            ]},
            "metric": {"op": "sum", "column": "Số lượng"},
        },
    }
    _repair_common_tool_args(
        broken_128, "Tháng 9/2025 bán ra bao nhiêu đĩa Sò huyết xào me vậy?", "2026-09-07", st128,
    )
    assert execute_tool(st128, broken_128)["value"] == 136

    # 3. q_153f4e995558 (biz_106): Top 3 debtors table as of 2025-10-27
    st106 = load_store("biz_106")
    res_106_top = execute_tool(st106, {
        "tool": "debt_flow",
        "args": {
            "order_table": "DanhSachHoaDon",
            "payment_table": "SoQuy",
            "order_id_col": "Mã hóa đơn",
            "payment_order_id_col": "Mã hóa đơn",
            "order_date_col": "Thời gian",
            "payment_date_col": "Thời gian",
            "order_total_col": "Tổng sau giảm giá",
            "payment_amount_col": "Giá trị",
            "cutoff_date": "2025-10-27",
            "k": 3,
            "mode": "outstanding_top_k",
        },
    })
    pts, _ = score_single_prediction({"id": "q_153f4e995558", "type": "table", "answer": res_106_top["value"]}, refs["q_153f4e995558"])
    assert pts == 1

    # 4. q_259342644826 (biz_109): Prior week afternoon vs morning shift order count % change -> Gold: 31.39
    st109 = load_store("biz_109")
    res_109_shift = execute_tool(st109, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["DuLieuBanHang__DanhSachHoaDon"],
            "order_id_col": "Mã hóa đơn",
            "date_col": "Thời gian",
            "status_col": "Trạng thái",
            "period": {"from": "2026-03-23", "to": "2026-03-29"},
            "metric_mode": "order_count",
            "variants": [
                {"shift": {"column": "Thời gian tạo", "kind": "afternoon"}},
                {"shift": {"column": "Thời gian tạo", "kind": "morning"}},
            ],
            "mode": "compare_percent",
        },
    })
    assert res_109_shift["value"] == 31.39
    pts, _ = score_single_prediction({"id": "q_259342644826", "type": "percent", "answer": res_109_shift["value"]}, refs["q_259342644826"])
    assert pts == 1

    # 4b. q_7b7d5819e674 (biz_123): weighted import price through header/product joins -> 211,400
    st123 = load_store("biz_123")
    res_123_cost = execute_tool(st123, {
        "tool": "aggregate",
        "args": {
            "tables": ["chi_tiet_nhap"],
            "join": [
                {"table": "phieu_nhap", "left_on": ["IDCuaHang", "MaPhieuNhap"],
                 "right_on": ["IDCuaHang", "MaPhieuNhap"], "columns": ["NgayNhapKho", "TinhTrang"]},
                {"table": "san_pham", "left_on": ["IDCuaHang", "MaHangHoa"],
                 "right_on": ["IDCuaHang", "MaHangHoa"], "columns": ["TenGoi"]},
            ],
            "filters": [
                {"column": "dim__TenGoi", "op": "contains", "value": "Telfast HD 180mg hộp 3 vỉ x 10 viên"},
                {"column": "dim__TinhTrang", "op": "not_contains", "value": "huỷ"},
            ],
            "period": {"column": "dim__NgayNhapKho", "from": "2025-08-01", "to": "2025-08-31"},
            "metric": {"op": "weighted_avg", "columns": ["DonGiaNhap", "SL"],
                       "number_kind": "money", "second_number_kind": "qty", "round_decimals": 0},
        },
    })
    assert res_123_cost["value"] == 211400
    pts, _ = score_single_prediction(
        {"id": "q_7b7d5819e674", "type": "number", "answer": res_123_cost["value"]},
        refs["q_7b7d5819e674"],
    )
    assert pts == 1

    # 4c. q_3a82fed20d91 (biz_128): remove cancelled order and duplicate export row -> 136
    st128 = load_store("biz_128")
    res_128_qty = execute_tool(st128, {
        "tool": "aggregate",
        "args": {
            "tables": ["DanhSachHoaDonChiTiet"],
            "prep": {"dedupe_exact": True},
            "join": {"table": "DanhSachHoaDon__09.2025", "left_on": "Mã hóa đơn",
                     "right_on": "Mã hóa đơn", "columns": ["Thời gian", "Trạng thái"]},
            "filters": [
                {"column": "Tên hàng", "op": "eq", "value": "Sò huyết xào me"},
                {"column": "dim__Trạng thái", "op": "not_contains", "value": "huỷ"},
            ],
            "period": {"column": "dim__Thời gian", "from": "2025-09-01", "to": "2025-09-30"},
            "metric": {"op": "sum", "column": "Số lượng", "number_kind": "qty", "round_decimals": 0},
        },
    })
    assert res_128_qty["value"] == 136
    pts, _ = score_single_prediction(
        {"id": "q_3a82fed20d91", "type": "number", "answer": res_128_qty["value"]},
        refs["q_3a82fed20d91"],
    )
    assert pts == 1

    # 5. q_3b5c9002b013 (biz_109): Debtor count as of 2025-06-14 -> Gold: 121
    res_109_debtors = execute_tool(st109, {
        "tool": "debt_flow",
        "args": {
            "order_table": "DuLieuBanHang__DanhSachHoaDon",
            "payment_table": "DuLieuBanHang__SoQuy",
            "order_id_col": "Mã hóa đơn",
            "payment_order_id_col": "Mã hóa đơn",
            "order_date_col": "Thời gian",
            "payment_date_col": "Thời gian",
            "order_total_col": "Tổng sau giảm giá",
            "payment_amount_col": "Giá trị",
            "cutoff_date": "2025-06-14",
            "mode": "debtor_count",
        },
    })
    assert res_109_debtors["value"] == 121
    pts, _ = score_single_prediction({"id": "q_3b5c9002b013", "type": "number", "answer": res_109_debtors["value"]}, refs["q_3b5c9002b013"])
    assert pts == 1

    # 6. q_0194d8d10f17 (biz_111): Debtor count as of 2026-08-19 -> Gold: 35
    st111 = load_store("biz_111")
    res_111_debtors = execute_tool(st111, {
        "tool": "debt_flow",
        "args": {
            "order_table": "don_hang",
            "payment_table": "thanh_toan",
            "order_id_col": "Mã chứng từ",
            "payment_order_id_col": "Số HĐ",
            "order_date_col": "NgayBan",
            "payment_date_col": "Thời gian thu",
            "order_total_col": "Tổng bill",
            "payment_amount_col": "Tiền",
            "cutoff_date": "2026-08-19",
            "mode": "debtor_count",
        },
    })
    assert res_111_debtors["value"] == 35
    pts, _ = score_single_prediction({"id": "q_0194d8d10f17", "type": "number", "answer": res_111_debtors["value"]}, refs["q_0194d8d10f17"])
    assert pts == 1

    # 7. q_c94926eebb4c (biz_111): Phone vs Store revenue list in Aug 2026 -> Gold: [6950600, 146347600]
    res_111_list = execute_tool(st111, {
        "tool": "aggregate",
        "args": {
            "tables": ["chi_tiet_don"],
            "join": {
                "table": "don_hang",
                "left_on": "Ma don",
                "right_on": "Mã chứng từ",
                "columns": ["NgayBan", "Xử lý", "Bán qua"],
            },
            "filters": [
                {"column": "dim__Xử lý", "op": "in", "value": ["completed", "shipping"]},
            ],
            "period": {"column": "dim__NgayBan", "from": "2026-08-01", "to": "2026-08-19"},
            "metric": {"op": "sum", "column": "T.Tiền", "number_kind": "money", "round_decimals": 0},
            "variants": [
                {"filters": [{"column": "dim__Bán qua", "op": "eq", "value": "phone"}]},
                {"filters": [{"column": "dim__Bán qua", "op": "eq", "value": "store"}]},
            ],
        },
    })
    assert res_111_list["value"] == [6950600, 146347600]
    pts, _ = score_single_prediction({"id": "q_c94926eebb4c", "type": "list", "answer": res_111_list["value"]}, refs["q_c94926eebb4c"])
    assert pts == 1


def test_slm_tolerance_fuzzy_columns_and_unbounded_period() -> None:
    cache_root = Path(".cache/train")
    if not (cache_root / "biz_101" / "meta.pkl").exists():
        pytest.skip("biz_101 cache not present")

    with (cache_root / "biz_101" / "meta.pkl").open("rb") as fh:
        st101 = BusinessStore(pickle.load(fh))

    # Test 1: Unaccented column names in revenue_clean + date output_format
    res_fuzzy = execute_tool(st101, {
        "tool": "revenue_clean",
        "args": {
            "tables": ["ban_hang"],
            "order_id_col": "Ma hoa don",   # unaccented -> 'Mã hóa đơn'
            "date_col": "Ngay thang",       # unaccented -> 'Ngày tháng'
            "amount_col": "Thanh tien",     # 'Thanh tien'
            "status_col": "Ket qua",        # unaccented -> 'Kết quả'
            "period": {"from": "2026-07-01", "to": "2026-07-31"},
            "output_format": "date",         # auto-infers mode="peak_day"
            "variants": [],                  # empty variants should not trigger comparison error
        },
    })
    assert res_fuzzy["value"] == "2026-07-30"

    # Test 2: Unbounded period with date column specified + date filter gte/lt
    res_period = execute_tool(st101, {
        "tool": "aggregate",
        "args": {
            "tables": ["ban_hang"],
            "prep": {"ffill_group_by": "Ma hoa don", "ffill": ["Ngay thang", "Ket qua"], "dedupe_exact": True},
            "filters": [
                {"column": "Noi dung", "op": "contains", "value": "nếp cái hoa vàng"},
                {"column": "Ngay thang", "op": "gte", "value": "2025-09-01"},
                {"column": "Ngay thang", "op": "lt", "value": "2025-10-01"},
                {"column": "Ket qua", "op": "neq", "value": "Đã hủy"},
                {"column": "Ket qua", "op": "neq", "value": "Đổi trả"},
            ],
            "period": {"column": "Ngay thang"},  # unbounded, no from/to
            "metric": {"op": "sum", "column": "so luong", "number_kind": "qty", "round_decimals": 0},
        },
    })
    assert res_period["value"] == 32

    # Test 3: not_in filter + fuzzy table lookup with .xlsx and COMBINED_TABLES
    res_not_in = execute_tool(st101, {
        "tool": "aggregate",
        "args": {
            "tables": ["ban_hang.xlsx"],
            "prep": {"ffill_group_by": "Mã hóa đơn", "ffill": ["Ngày tháng", "Kết quả"], "dedupe_exact": True},
            "filters": [
                {"column": "Noi dung", "op": "contains", "value": "nếp cái hoa vàng"},
                {"column": "Ket qua", "op": "not_in", "value": ["Đã hủy", "Đổi trả"]},
                {"column": "Ngày tháng", "op": "contains", "value": "09/2025"},
            ],
            "metric": {"op": "sum", "column": "so_luong", "number_kind": "qty", "round_decimals": 0},
        },
    })
    assert res_not_in["value"] == 32

    # Test 4: Single variant auto-expansion in compare tool
    res_compare = execute_tool(st101, {
        "tool": "compare",
        "args": {
            "tables": ["ban_hang"],
            "prep": {"ffill_group_by": "Mã hóa đơn", "ffill": ["Ngày tháng", "Kết quả"], "dedupe_exact": True},
            "filters": [{"column": "Ket qua", "op": "eq", "value": "Xong"}],
            "period": {"column": "Ngày tháng", "from": "2025-09-01", "to": "2025-09-30"},
            "variants": [
                {"period": {"column": "Ngày tháng", "from": "2025-08-01", "to": "2025-08-31"}}
            ],
            "mode": "difference",
            "metric": {"op": "sum", "column": "Thanh tien", "number_kind": "money", "round_decimals": 0},
        },
    })
    assert isinstance(res_compare["value"], (int, float))


