"""Recognize monetary fields from headers, table roles, and cell evidence."""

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
        "Amount", "Bớt", "Chiết khấu", "ChietKhau", "Chưa trả", "ConPhaiThu", "Còn nợ", "Công nợ", "Dư nợ", "Đã góp", "Đã thu",
        "Đã trả", "Đơn giá", "Đơn giá (đ)", "DonGiaNhap", "UnitPrice", "Giá", "Giá 1 đv", "Giá bán", "Giá bán theo đơn vị quy đổi",
        "GiaBanLe", "Giá cũ", "GiaDonVi", "Giá hiện tại", "Giá lẻ", "Giá mới", "Giá nhập", "Giá nhập nguồn", "Giá niêm yết",
        "Giá nhập đơn vị cơ bản", "Giá sản phẩm", "Giá thu", "Giá thu chuẩn", "Giá trị hàng", "Giá vốn",
        "Giá vốn dòng", "Giá vốn đơn vị", "Giá vốn hiện tại", "Giá vốn lúc bán", "GiaVonHang", "GiaVonLucBan",
        "Giảm (đ)", "Giảm giá HĐ", "Góp/tháng", "Khách đã trả", "Khách phải trả đơn", "Khách trả", "Lãi gộp dòng",
        "Nợ lúc mua", "Phí ship", "Phí vận chuyển", "SoTienThu", "Số tiền", "Số tiền trả chuẩn",
        "Thành tiền", "Thành tiền (đ)", "Thành tiền dòng hàng", "Thu máy cũ", "ThueGTGT", "Tiền",
        "Tiền chi", "Tiền chuẩn", "Tiền đến hạn", "Tiền giảm", "Tiền giảm hoặc phí dương", "Tiền hàng trước giảm",
        "Tiền hoa hồng", "TienHoanTra", "Tiền mặt hoàn khách", "Tiền mặt ròng của ca", "Tiền mặt thu",
        "Tiền bán", "Tiền nợ ghi chú", "Tiền thu", "Tiền vốn lô tồn", "TongGiaTriNhap", "Tổng bill", "Tổng phiếu", "Tổng thanh toán",
        "Tổng tiền", "Tổng tiền hàng", "Tổng tiền phiếu", "Trả trước", "TriGia", "T.Tiền", "Phải thu",
    )
}

ROLE_MONEY_COLUMNS = {
    "don_hang": {"conlai"},
    "thanh_toan": {"giatri"},
    "so_quy": {"giatri"},
}

_PLACEHOLDERS = {"", "-", "—", "–", "nan", "none", "null"}
_AMBIGUOUS_SINGLE_SEPARATOR = re.compile(r"[+-]?\d{1,3}[.,]\d{3}(?:\s*(?:đ|vnd))?", re.IGNORECASE)


def _ambiguous_money_token(value: object) -> bool:
    """A single three-digit group may be decimal or a thousands separator."""
    return isinstance(value, str) and bool(_AMBIGUOUS_SINGLE_SEPARATOR.fullmatch(value.strip()))


def _ambiguous_money_role(table: str, column: str) -> bool:
    """Return a candidate role; numeric evidence is checked before conversion."""
    normalized_table = _header(table)
    normalized_column = _header(column)
    if normalized_column == "no":
        return any(token in normalized_table for token in ("sono", "trano", "hoadon", "donhang", "congno"))
    if normalized_column in {"ck", "cong"}:
        return any(token in normalized_table for token in ("chitietdon", "chitiethoadon"))
    if normalized_column in {"dg", "tt"}:
        return "banhang" in normalized_table or "sodongban" in normalized_table
    return False


def is_money_column(business: str, table: str, column: str) -> bool:
    """Recognize a monetary candidate; business is retained for caller compatibility."""
    normalized_table = _header(table)
    role_columns = set()
    if "donhang" in normalized_table or "hoadon" in normalized_table:
        role_columns.update(ROLE_MONEY_COLUMNS["don_hang"])
    if "thanhtoan" in normalized_table or "phieuthu" in normalized_table:
        role_columns.update(ROLE_MONEY_COLUMNS["thanh_toan"])
    if "soquy" in normalized_table:
        role_columns.update(ROLE_MONEY_COLUMNS["so_quy"])
    return (
        _header(column) in MONEY_COLUMNS
        or _header(column) in role_columns
        or _ambiguous_money_role(table, column)
    )


def normalize_money_columns(
    business: str, table: str, frame: pd.DataFrame,
) -> tuple[pd.DataFrame, list[str], dict[str, dict[str, int]]]:
    """Return numeric currency columns and counts of unparseable input tokens."""
    money = [col for col in frame if is_money_column(business, table, col)]
    if not money:
        return frame, [], {}
    result = frame.copy()
    invalid = {}
    review = {}
    ambiguous = {}
    for col in money:
        raw = frame[col]
        values = pd.to_numeric(to_money(raw), errors="coerce")
        values = values.where(np.isfinite(values))
        if _ambiguous_money_role(table, col) and _header(col) not in MONEY_COLUMNS:
            meaningful = raw.notna() & ~raw.astype("string").str.strip().str.casefold().isin(_PLACEHOLDERS).fillna(False)
            if meaningful.any():
                parse_rate = float(values[meaningful].notna().mean())
                status_codes = (
                    _header(col) == "tt" and values[meaningful].notna().any()
                    and values[meaningful].dropna().isin([0, 1, 2, 3]).all()
                )
                percent = raw[meaningful].astype("string").str.contains("%", regex=False).any()
                if parse_rate < 0.8 or status_codes or percent:
                    reason = "status_codes" if status_codes else "percent_values" if percent else "low_parse_rate"
                    review[col] = {"reason": reason, "parse_rate": round(parse_rate, 4)}
                    continue
        uncertain = raw.map(_ambiguous_money_token)
        if uncertain.any():
            tokens = raw.loc[uncertain].astype(str).value_counts()
            ambiguous[col] = {
                "reason": "single_separator_three_digits",
                "total": int(uncertain.sum()),
                "tokens": {token: int(count) for token, count in tokens.items()},
            }
        failed = raw[raw.notna() & values.isna()]
        failed = failed[~failed.astype("string").str.strip().str.casefold().isin(_PLACEHOLDERS)]
        if not failed.empty:
            invalid[col] = {str(value): int(count) for value, count in failed.value_counts().items()}
        observed = values.dropna()
        if ((observed % 1 == 0) & (observed >= -(2**63)) & (observed < 2**63)).all():
            result[col] = values.astype("Int64")
        else:
            result[col] = values.astype("Float64")
    accepted = [col for col in money if col not in review]
    result.attrs["money_role_review"] = review
    result.attrs["ambiguous_money"] = ambiguous
    return result, accepted, invalid
