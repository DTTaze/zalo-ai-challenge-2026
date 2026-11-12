import pickle

import pandas as pd
import pytest

from src.data.data_store import BusinessStore
from src.data.common_normalizer import normalize_common_tables
from src.data.query_tools import execute_tool
from src.data.semantic_columns import semantic_aliases


@pytest.mark.parametrize("header", ["Khách hàng", "Khách hàng (tên)", "Tên KH", "Khách", "Bên mua"])
def test_customer_name_headers_share_semantic_alias(header) -> None:
    aliases, conflicts, reviews = semantic_aliases(pd.DataFrame({header: ["Tống An"]}), table_name="ban_hang")
    assert aliases["ten_khach_hang"] == header
    assert conflicts == {}
    assert reviews == {}


def test_partner_header_needs_sales_table_evidence() -> None:
    frame = pd.DataFrame({"Đối tác": ["Tống An"]})
    sales_aliases, _, _ = semantic_aliases(frame, table_name="danh_sach_hoa_don")
    assert sales_aliases["ten_khach_hang"] == "Đối tác"
    supplier_aliases, _, review = semantic_aliases(frame, table_name="nha_cung_cap")
    assert "ten_khach_hang" not in supplier_aliases
    assert review == {"Đối tác": "partner_role_not_verified"}


def test_multiple_customer_name_headers_remain_a_conflict() -> None:
    aliases, conflicts, _ = semantic_aliases(pd.DataFrame({
        "Khách": ["An"], "Tên KH": ["Bình"],
    }), table_name="ban_hang")
    assert "ten_khach_hang" not in aliases
    assert conflicts["ten_khach_hang"] == ["Khách", "Tên KH"]


@pytest.mark.parametrize("header", ["Trạng thái", "Tình trạng", "Xử lý", "Status"])
def test_generic_order_status_headers_require_order_table(header) -> None:
    frame = pd.DataFrame({header: ["Đã giao"]})
    order_aliases, _, order_review = semantic_aliases(frame, table_name="danh_sach_hoa_don")
    assert order_aliases["trang_thai_don_hang"] == header
    assert order_review == {}
    customer_aliases, _, customer_review = semantic_aliases(frame, table_name="khach_hang")
    assert "trang_thai_don_hang" not in customer_aliases
    assert customer_review == {header: "order_status_role_not_verified"}


def test_multiple_status_headers_are_reported_as_conflict() -> None:
    aliases, conflicts, _ = semantic_aliases(pd.DataFrame({
        "Trạng thái": ["Đã giao"], "Xử lý": ["Đã giao"],
    }), table_name="don_hang")
    assert "trang_thai_don_hang" not in aliases
    assert conflicts["trang_thai_don_hang"] == ["Trạng thái", "Xử lý"]


def test_generic_order_status_reaches_common_profile() -> None:
    _, manifest = normalize_common_tables({
        "danh_sach_hoa_don": pd.DataFrame({"Status": ["Đã giao", "Huỷ", "Chờ xác nhận"]}),
        "khach_hang": pd.DataFrame({"Status": ["Hoạt động"]}),
    })
    order = manifest["tables"]["danh_sach_hoa_don"]
    customer = manifest["tables"]["khach_hang"]
    assert order["semantic_aliases"]["trang_thai_don_hang"] == "Status"
    assert order["status_profile"]["counts"]["hoàn thành"] == 1
    assert order["status_profile"]["counts"]["huỷ"] == 1
    assert order["status_profile"]["unknown_rows"] == 1
    assert customer["status_profile"] == {}


def test_revenue_uses_generic_order_status_alias(tmp_path) -> None:
    tables, manifest = normalize_common_tables({"danh_sach_hoa_don": pd.DataFrame({
        "Mã bill": ["A", "B"], "Status": ["Chờ giao", "Huỷ"], "Tiền hàng": [100, 200],
    })})
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": tables, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path), "schema_manifest": manifest})
    result = execute_tool(store, {"tool": "revenue_clean", "args": {
        "tables": ["danh_sach_hoa_don"], "order_id_col": "ma_don_hang",
        "status_col": "trang_thai_don_hang", "amount_col": "Tiền hàng", "mode": "revenue",
    }})
    assert result["value"] == 100


def test_semantic_alias_resolves_query_while_preserving_source_headers(tmp_path) -> None:
    table = pd.DataFrame({"Addr": ["Hà Nội", "Huế"], "Phone": ["0123", "0456"],
                          "Qty": [2, 3], "ĐG": [10, 20]})
    aliases, conflicts, reviews = semantic_aliases(table, ["ĐG"])
    assert conflicts == {}
    assert reviews == {}
    assert aliases == {
        "dia_chi": "Addr", "so_dien_thoai": "Phone",
        "so_luong": "Qty", "don_gia": "ĐG",
    }
    path = tmp_path / "bundle.pkl"
    with path.open("wb") as stream:
        pickle.dump({"tables": {"sales": table}, "combined_tables": {}}, stream)
    store = BusinessStore({"bundle_pkl": str(path), "schema_manifest": {
        "pipeline": "common", "tables": {"sales": {"semantic_aliases": aliases}},
    }})

    result = execute_tool(store, {"tool": "aggregate", "args": {
        "tables": ["sales"], "metric": {"op": "sum", "column": "so_luong", "number_kind": "qty"},
    }})

    assert result["value"] == 5
    assert store.read_table("sales").columns.tolist()[:4] == ["__dm_row__", "Addr", "Phone", "Qty"]


def test_semantic_alias_does_not_choose_between_duplicate_meanings() -> None:
    table = pd.DataFrame({"Addr": ["Hà Nội"], "dc": ["Huế"], "Phone": ["0123"]})
    aliases, conflicts, reviews = semantic_aliases(table)

    assert "dia_chi" not in aliases
    assert conflicts == {"dia_chi": ["Addr", "dc"]}
    assert reviews == {}


def test_ambiguous_abbreviations_need_value_and_money_role_evidence() -> None:
    frame = pd.DataFrame({
        "dc": ["100k", "200k"], "SL": ["đang giao", "chờ xử lý"],
        "ĐG": ["đang giao", "đã giao"], "UnitPrice": ["50k", "60k"],
    })

    _, manifest = normalize_common_tables({"unknown": frame})
    details = manifest["tables"]["unknown"]

    assert details["semantic_aliases"]["don_gia"] == "UnitPrice"
    assert "dia_chi" not in details["semantic_aliases"]
    assert "so_luong" not in details["semantic_aliases"]
    assert details["semantic_review"] == {
        "dc": "numeric_values_not_address_evidence",
        "SL": "low_quantity_parse_rate",
        "ĐG": "money_role_not_verified",
    }
    assert details["money_columns"] == ["UnitPrice"]


def test_order_product_and_status_aliases_keep_original_columns() -> None:
    frame = pd.DataFrame({
        "MaHoaDon": ["001", "002"],
        "Mã SKU": ["SP01", "SP02"],
        "Trạng thái đơn hàng": ["đã giao", "đang giao"],
    })

    tables, manifest = normalize_common_tables({"chi_tiet_don": frame})

    assert tables["chi_tiet_don"].equals(frame)
    assert manifest["tables"]["chi_tiet_don"]["semantic_aliases"] == {
        "ma_don_hang": "MaHoaDon",
        "ma_san_pham": "Mã SKU",
        "trang_thai_don_hang": "Trạng thái đơn hàng",
    }


def test_duplicate_order_identifiers_remain_a_reviewable_conflict() -> None:
    frame = pd.DataFrame({"Mã đơn": ["A"], "MaHoaDon": ["B"]})

    aliases, conflicts, _ = semantic_aliases(frame)

    assert "ma_don_hang" not in aliases
    assert conflicts["ma_don_hang"] == ["Mã đơn", "MaHoaDon"]


def test_train_payment_and_sales_channel_headers_share_roles() -> None:
    frame = pd.DataFrame({"Phương thức TT": ["cash"], "Bán qua": ["store"]})
    aliases, conflicts, reviews = semantic_aliases(frame)
    assert aliases == {
        "phuong_thuc_thanh_toan": "Phương thức TT",
        "kenh_ban": "Bán qua",
    }
    assert conflicts == {}
    assert reviews == {}
