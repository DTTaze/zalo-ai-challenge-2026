from __future__ import annotations

import pandas as pd

from src.data.as_of import phone_debt_as_of
from src.data.money_columns import normalize_money_columns
from src.data.schema_columns import project_columns, prune_empty_columns
from src.data.schema_normalizer import conversion_lookup, group_rows, ids, split_toppings
from src.data.sqlite_columns import sqlite_column_map


def test_forward_fill_stays_inside_order() -> None:
    source = pd.DataFrame({
        "STT": [1, None, 2, None],
        "Ghi chú": ["Trả hàng", None, None, None],
        "Bớt": [100, None, None, None],
    })
    result = group_rows(source, ids(source["STT"]).notna(), "STT|Ghi chú|Bớt")
    assert result["STT"].tolist() == [1, 1, 2, 2]
    assert result["Ghi chú"].iloc[1] == "Trả hàng"
    assert result["Ghi chú"].iloc[2:].isna().all()
    assert result["Bớt"].iloc[2:].isna().all()


def test_topping_with_vietnamese_currency_preserves_line_total() -> None:
    source = pd.DataFrame([{
        "Tên sản phẩm": "Trà đào (L) + 2 Trân châu đen (7.000đ)",
        "Số lượng sản phẩm": 1, "Tổng tiền": 45_000, "Đơn vị tính": "ly",
    }])
    result = split_toppings(source, "Tên sản phẩm", "Số lượng sản phẩm", "Tổng tiền")
    assert result["Tổng tiền"].tolist() == [38_000, 7_000]
    assert result["Số lượng sản phẩm"].tolist() == [1, 2]


def test_conversion_chain_reaches_base_unit() -> None:
    rules = pd.DataFrame([
        ["A", "hộp", "4 vỉ", "viên"],
        ["A", "vỉ", 10, "viên"],
    ], columns=["Tên sản phẩm", "Đơn vị quy đổi", "Tỉ lệ quy đổi", "Đơn vị cơ bản"])
    assert conversion_lookup(rules)[("a", "hộp")] == (40, "viên")


def test_projection_removes_only_equivalent_aliases() -> None:
    source = pd.DataFrame({
        "__source_file__": ["sales.xlsx", "sales.xlsx"],
        "Nguồn file": ["sales.xlsx", "sales.xlsx"],
        "__sheet_year__": [2025, 2025],
        "Khóa đơn": ["1", "2"],
        "Mã đơn hàng": ["1", "2"],
        "Tham chiếu đơn nguồn": [" 1", "2"],
        "Đơn hợp lệ": [1, 0],
        "Được tính công nợ": [1, 0],
    })
    actual, aliases = project_columns("BanHang", source, "Khóa đơn")
    assert aliases == {"__source_file__": "Nguồn file", "__sheet_year__": "Năm nguồn", "Mã đơn hàng": "Khóa đơn"}
    assert list(actual.columns) == [
        "Nguồn file", "Năm nguồn", "Khóa đơn", "Tham chiếu đơn nguồn", "Đơn hợp lệ", "Được tính công nợ",
    ]
    assert actual["Tham chiếu đơn nguồn"].tolist() == [" 1", "2"]


def test_prune_omits_wholly_null_columns_but_keeps_zeroes_and_partial_values() -> None:
    frame = pd.DataFrame({
        "Mã dòng chuẩn": [1, 2], "Khóa đơn": [None, None], "Giá nhập": [None, None],
        "Đã trả": [0, 0], "Ghi chú": [None, "Trả hàng"],
    })
    projected, empty = prune_empty_columns(frame, {"Mã dòng chuẩn", "Khóa đơn"})
    assert empty == ["Giá nhập"]
    pd.testing.assert_frame_equal(projected, frame.drop(columns="Giá nhập"))


def test_money_columns_convert_amounts_without_touching_codes_or_quantities() -> None:
    source = pd.DataFrame({"Đơn giá (đ)": ["50k", "1.500,5 đ", "?", None], "CK": ["0", 2000, None, 0],
                           "No.": ["01", "02", "03", "04"], "SoLuong": ["1", "2", "3", "4"]})
    actual, monetary, invalid = normalize_money_columns("dev_010", "chi_tiet_don", source)
    assert monetary == ["Đơn giá (đ)", "CK"]
    assert invalid == {"Đơn giá (đ)": {"?": 1}}
    assert str(actual["Đơn giá (đ)"].dtype) == "Float64"
    assert str(actual["CK"].dtype) == "Int64"
    assert actual["Đơn giá (đ)"].dropna().tolist() == [50000, 1500.5]
    assert actual["CK"].dropna().tolist() == [0, 2000, 0]
    pd.testing.assert_frame_equal(actual[["No.", "SoLuong"]], source[["No.", "SoLuong"]])


def test_sqlite_names_group_equivalent_fields_and_respect_context() -> None:
    assert sqlite_column_map("dev_008", "ChiTietHoaDon", ["Addr", "Số ĐT", "Đơn giá (đ)"]) == {
        "Addr": "dia_chi", "Số ĐT": "so_dien_thoai", "Đơn giá (đ)": "don_gia",
    }
    assert sqlite_column_map("dev_006", "khach_hang", ["DiaChiLienHe", "SoDienThoai"]) == {
        "DiaChiLienHe": "dia_chi", "SoDienThoai": "so_dien_thoai",
    }
    assert sqlite_column_map("dev_010", "khach_hang", ['dc"']) == {'dc"': "dia_chi"}
    assert sqlite_column_map("dev_010", "san_pham", ["Mã vạch", "Mã vạch EAN"]) == {
        "Mã vạch": "ma_hang_hoa", "Mã vạch EAN": "ma_vach_ean",
    }
    assert sqlite_column_map("dev_014", "SoBanHang", ["Hàng", "Hãng", "Giá"]) == {
        "Hàng": "ten_hang_hoa", "Hãng": "thuong_hieu", "Giá": "don_gia",
    }
    assert sqlite_column_map("dev_014", "SoGop", ["Giá"]) == {"Giá": "gia_mua"}


def test_installments_use_cutoff_and_allow_partial_payments() -> None:
    contracts = pd.DataFrame({
        "Ngày mua chuẩn": ["2026-01-01"], "Được tính công nợ": [1],
        "Khóa đơn": ["42"], "Khách": ["Khách A"], "Nợ lúc mua": [300],
    })
    payments = pd.DataFrame({
        "Ngày chuẩn": ["2026-02-01", "2026-04-02"], "Là trả nợ sau ngày mua": [1, 1],
        "Khóa đơn": ["42", "42"], "Số tiền trả chuẩn": [150, 150],
    })
    schedule = pd.DataFrame({
        "Khóa đơn": ["42"] * 3, "Số thứ tự kỳ": [1, 2, 3],
        "Ngày đến hạn": ["2026-02-02", "2026-03-02", "2026-04-02"], "Tiền đến hạn": [100] * 3,
    })
    tables = {"SoNo": contracts.iloc[:0], "TraNo": payments.iloc[:0], "SoGop": contracts,
              "TraGop": payments, "LichGop": schedule}
    balances, installments = phone_debt_as_of(tables.__getitem__, "2026-04-02")
    assert balances.empty
    assert not installments["Quá hạn"].any()
    balances, installments = phone_debt_as_of(tables.__getitem__, "2026-03-02")
    assert balances["Tiền còn nợ"].tolist() == [150]
    assert installments["Tiền kỳ còn thiếu"].tolist() == [0, 50, 100]
    assert not installments["Quá hạn"].any()
    _, installments = phone_debt_as_of(tables.__getitem__, "2026-03-03")
    assert installments["Quá hạn"].tolist() == [False, True, False]
