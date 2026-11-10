"""Expose one column for each verified alias in the refactored schema."""

from __future__ import annotations

import pandas as pd

PROVENANCE_ALIASES = {
    "__source_file__": "Nguồn file",
    "__sheet__": "Nguồn sheet",
    "__source_row__": "Dòng nguồn",
    "__sheet_year__": "Năm nguồn",
}

# Compare only columns with the same meaning. Equal values alone do not
# make columns interchangeable, e.g. "Đơn hợp lệ" and "Được tính công nợ".
COLUMN_GROUPS = {
    "Khóa đơn": (
        "Mã đơn hàng", "Đơn số", "Ma don", "Số đơn", "MaHoaDon", "Mã bill", "Bill", "Mã hóa đơn", "Số CT",
        "HĐ", "Mã đơn", "Tham chiếu đơn nguồn", "Mã tham chiếu",
    ),
    "Định danh khách": ("Mã khách", "MaKhachHang", "Mã khách mua", "Mã người mua", "Mã thẻ"),
    "Tên khách chuẩn": ("Tên danh mục",),
    "Nhóm khách chuẩn": ("Nhóm khách hàng", "Nhóm danh mục"),
    "Đơn vị cơ bản": ("Đơn vị danh mục", "Đơn vị tính", "Đơn vị", "ĐVT", "ĐVT nhập", "ĐV"),
    "Số lượng quy đổi": ("SLQuyDoi", "SL (ĐV cơ bản)", "Số lượng lẻ", "SL lẻ", "SL nhập", "SL"),
    "Số lượng nhập quy đổi": ("SLNhapQuyDoi", "Số lượng nhập"),
    "Thành tiền dòng hàng": ("TriGia", "Thành tiền", "Giá trị hàng", "Tổng tiền", "TT", "Amount", "Cộng"),
    "Khách phải trả đơn": ("TongThanhToan", "TongTien", "Khách trả", "Tổng thanh toán"),
    "Là thuốc kê đơn": ("Kê đơn nguồn",),
    "Nhóm hàng": ("Phân loại",),
    "Hạn dùng chuẩn": ("HanSuDung",),
    "Dòng máy": ("Máy",),
}

DATE_GROUPS = {
    "LoHang_ChiTiet": {"Ngày chuẩn": ("Ngày nhập chuẩn", "Ngày nhập")},
    "KhachHang": {"Ngày chuẩn": ("Ngày đăng ký chuẩn",), "Tháng chuẩn": ("Tháng đăng ký chuẩn",)},
    "SoNo": {"Ngày mua chuẩn": ("Ngày chuẩn",)},
    "SoGop": {"Ngày mua chuẩn": ("Ngày chuẩn",)},
    "phieu_nhap": {"Ngày chuẩn": ("NgayNhapKho",)},
    "lich_su_gia": {"Ngày chuẩn": ("NgayApDung",)},
    "don_hang": {"Ngày chuẩn": ("Date",)},
}


def _same_values(left: pd.Series, right: pd.Series) -> bool:
    present = left.notna()
    if not present.equals(right.notna()):
        return False
    return bool(left[present].astype(object).eq(right[present].astype(object)).all())


def project_columns(
    table: str, frame: pd.DataFrame, primary_key: str,
) -> tuple[pd.DataFrame, dict[str, str]]:
    """Remove verified aliases and record their surviving public names."""
    aliases = {}
    drop = []
    rename = {}
    for internal, canonical in PROVENANCE_ALIASES.items():
        if internal not in frame:
            continue
        if canonical in frame:
            if not _same_values(frame[internal], frame[canonical]):
                raise ValueError(f"{table}: inconsistent provenance in {internal} and {canonical}")
            drop.append(internal)
        else:
            rename[internal] = canonical
        aliases[internal] = canonical

    if not frame.empty:
        for canonical, candidates in (COLUMN_GROUPS | DATE_GROUPS.get(table, {})).items():
            if canonical not in frame or not frame[canonical].notna().any():
                continue
            for candidate in candidates:
                if candidate in frame and candidate != primary_key and _same_values(frame[candidate], frame[canonical]):
                    drop.append(candidate)
                    aliases[candidate] = canonical
    return frame.drop(columns=drop).rename(columns=rename), aliases


def prune_empty_columns(frame: pd.DataFrame, required: set[str]) -> tuple[pd.DataFrame, list[str]]:
    """Omit columns without observations, retaining the keys and empty-table schemas."""
    if frame.empty:
        return frame, []
    empty = [column for column, is_empty in frame.isna().all().items() if is_empty and column not in required]
    return frame.drop(columns=empty), empty
