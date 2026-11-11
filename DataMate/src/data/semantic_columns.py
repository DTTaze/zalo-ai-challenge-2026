"""Conservative aliases for source headers with the same field meaning."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

import pandas as pd

from src.data.dm_helpers import to_money, to_qty


def _key(value: str) -> str:
    folded = unicodedata.normalize("NFD", value.casefold()).replace("đ", "d")
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in folded if unicodedata.category(c) != "Mn"))


_HEADER_GROUPS = {
    "dia_chi": ("Địa chỉ", "DiaChi", "DiaChiLienHe", "Addr", "Address", "dc"),
    "so_dien_thoai": ("Số điện thoại", "SoDienThoai", "Số ĐT", "SĐT", "Phone", "Mobile"),
    "ma_khach_hang": (
        "Mã khách hàng", "Mã khách", "Mã KH", "MaKhachHang", "MaKH",
        "Mã khách mua", "Mã khách lẻ/sỉ",
    ),
    "ten_khach_hang": (
        "Tên khách hàng", "Tên khách", "TenKhachHang", "TenKhach",
        "Khách hàng", "Khách hàng (tên)", "Tên KH", "Khách", "Bên mua", "Đối tác",
    ),
    "so_luong": ("Số lượng", "SoLuong", "SL", "Quantity", "Qty"),
    "don_gia": ("Đơn giá", "DonGia", "ĐG", "UnitPrice"),
    "ma_don_hang": ("Mã đơn hàng", "MaDonHang", "Mã hóa đơn", "MaHoaDon", "Mã bill", "Mã đơn", "MaDon"),
    "ma_san_pham": ("Mã sản phẩm", "MaSanPham", "Mã hàng hóa", "MaHangHoa", "Mã SKU", "SKU", "Mã vạch"),
    "trang_thai_don_hang": (
        "Trạng thái đơn hàng", "Trạng thái đơn", "Trạng thái giao", "TT đơn",
        "Trạng thái", "Tình trạng", "Tình trạng đơn", "Xử lý", "Status",
    ),
    "phuong_thuc_thanh_toan": ("Phương thức thanh toán", "Phương thức TT", "Hình thức thanh toán", "Thanh toán bằng", "PhuongThucTT", "PTTT", "PaymentMethod"),
    "kenh_ban": ("Kênh bán", "Kênh đặt", "Bán qua", "BanQua", "KenhBanHang", "SalesChannel"),
}
_TOKEN_TO_ROLE = {_key(name): role for role, names in _HEADER_GROUPS.items() for name in names}
_ORDER_TABLE_TOKENS = (
    "banhang", "hoadon", "donhang", "chitietdon", "chitiethoadon",
    "sales", "orders", "invoice",
)
_GENERIC_STATUS_TOKENS = {_key(name) for name in ("Trạng thái", "Tình trạng", "Xử lý", "Status")}


def semantic_aliases(
    frame: pd.DataFrame, money_columns: Iterable[str] = (), *, table_name: str = "",
) -> tuple[dict[str, str], dict[str, list[str]], dict[str, str]]:
    """Expose a role only when its header and abbreviation evidence agree."""
    candidates: dict[str, list[str]] = {}
    reviews: dict[str, str] = {}
    accepted_money = set(money_columns)
    table_token = _key(table_name)
    is_order_table = any(name in table_token for name in _ORDER_TABLE_TOKENS)
    for column in frame.columns:
        if column.startswith("__"):
            continue
        token = _key(column)
        role = _TOKEN_TO_ROLE.get(token)
        if token == "doitac" and not is_order_table:
            reviews[column] = "partner_role_not_verified"
            continue
        if token in _GENERIC_STATUS_TOKENS and not is_order_table:
            reviews[column] = "order_status_role_not_verified"
            continue
        if token == "dg" and column not in accepted_money:
            reviews[column] = "money_role_not_verified"
            continue
        if token in {"dc", "sl"}:
            observed = frame[column].dropna()
            if observed.empty:
                reviews[column] = "no_value_evidence"
                continue
            parsed = to_money(observed) if token == "dc" else to_qty(observed)
            parse_rate = float(pd.to_numeric(parsed, errors="coerce").notna().mean())
            if token == "dc" and parse_rate >= 0.8:
                reviews[column] = "numeric_values_not_address_evidence"
                continue
            if token == "sl" and parse_rate < 0.8:
                reviews[column] = "low_quantity_parse_rate"
                continue
        if role:
            candidates.setdefault(role, []).append(column)
    aliases = {role: names[0] for role, names in candidates.items() if len(names) == 1}
    conflicts = {role: names for role, names in candidates.items() if len(names) > 1}
    return aliases, conflicts, reviews
