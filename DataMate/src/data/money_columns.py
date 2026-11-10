"""Monetary fields in the public test data, stored as numeric VND amounts."""

from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

from src.data.dm_helpers import to_money


def _header(name: str) -> str:
    normalized = unicodedata.normalize("NFD", name.casefold()).replace("đ", "d")
    return re.sub(r"[^a-z0-9]", "", normalized)


MONEY_COLUMNS = {
    _header(name) for name in (
        "Amount", "Bớt", "Chiết khấu", "ChietKhau", "ConPhaiThu", "Còn nợ", "Công nợ", "Đã góp", "Đã thu",
        "Đã trả", "Đơn giá", "Đơn giá (đ)", "DonGiaNhap", "Giá", "Giá 1 đv", "Giá bán", "Giá bán theo đơn vị quy đổi",
        "GiaBanLe", "Giá cũ", "GiaDonVi", "Giá hiện tại", "Giá lẻ", "Giá mới", "Giá nhập", "Giá nhập nguồn",
        "Giá nhập đơn vị cơ bản", "Giá sản phẩm", "Giá thu", "Giá thu chuẩn", "Giá trị hàng", "Giá vốn",
        "Giá vốn dòng", "Giá vốn đơn vị", "Giá vốn hiện tại", "Giá vốn lúc bán", "GiaVonHang", "GiaVonLucBan",
        "Giảm (đ)", "Giảm giá HĐ", "Góp/tháng", "Khách đã trả", "Khách phải trả đơn", "Khách trả", "Lãi gộp dòng",
        "Nợ lúc mua", "Phí ship", "Phí vận chuyển", "SoTienThu", "Số tiền", "Số tiền trả chuẩn",
        "Thành tiền", "Thành tiền (đ)", "Thành tiền dòng hàng", "Thu máy cũ", "ThueGTGT", "Tiền",
        "Tiền chi", "Tiền chuẩn", "Tiền đến hạn", "Tiền giảm", "Tiền giảm hoặc phí dương", "Tiền hàng trước giảm",
        "Tiền hoa hồng", "TienHoanTra", "Tiền mặt hoàn khách", "Tiền mặt ròng của ca", "Tiền mặt thu",
        "Tiền nợ ghi chú", "Tiền thu", "Tiền vốn lô tồn", "TongGiaTriNhap", "Tổng phiếu", "Tổng thanh toán",
        "Tổng tiền", "Tổng tiền hàng", "Tổng tiền phiếu", "Trả trước", "TriGia",
    )
}

TABLE_MONEY_COLUMNS = {
    ("dev_009", "danh_sach_hoa_don"): {"Nợ"},
    ("dev_010", "chi_tiet_don"): {"CK", "Cộng"},
    ("dev_013", "BanHang"): {"ĐG", "TT"},
    ("dev_014", "SoNo"): {"Nợ"},
    ("dev_014", "TraNo"): {"Nợ"},
}


def is_money_column(business: str, table: str, column: str) -> bool:
    return _header(column) in MONEY_COLUMNS or column in TABLE_MONEY_COLUMNS.get((business, table), ())


def normalize_money_columns(
    business: str, table: str, frame: pd.DataFrame,
) -> tuple[pd.DataFrame, list[str], dict[str, dict[str, int]]]:
    """Return numeric currency columns and counts of unparseable input tokens."""
    money = [col for col in frame if is_money_column(business, table, col)]
    if not money:
        return frame, [], {}
    result = frame.copy()
    invalid = {}
    for col in money:
        raw = frame[col]
        values = pd.to_numeric(to_money(raw), errors="coerce")
        values = values.where(np.isfinite(values))
        failed = raw[raw.notna() & values.isna()]
        failed = failed[~failed.astype("string").str.strip().str.casefold().isin({"", "-", "—", "–", "nan", "none", "null"})]
        if not failed.empty:
            invalid[col] = {str(value): int(count) for value, count in failed.value_counts().items()}
        observed = values.dropna()
        if ((observed % 1 == 0) & (observed >= -(2**63)) & (observed < 2**63)).all():
            result[col] = values.astype("Int64")
        else:
            result[col] = values.astype("Float64")
    return result, money, invalid
