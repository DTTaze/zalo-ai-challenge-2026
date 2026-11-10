"""Public SQLite names for equivalent fields in the released business schemas."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable


def _snake(name: str) -> str:
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", name)
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    name = unicodedata.normalize("NFD", name.casefold()).replace("đ", "d")
    name = "".join(char for char in name if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "_", name).strip("_")


# Each group shares a business meaning. Context overrides below cover labels
# that mean something different in a particular source.
GROUPS = {
    "dia_chi": "dc|đc|Địa chỉ|Addr|Address|DiaChiLienHe",
    "so_dien_thoai": "SĐT|Số ĐT|SoDienThoai|Phone|Điện thoại",
    "ma_so_thue": "MST|Mã số thuế|ma_so_thue",
    "ma_khach_hang": "Mã KH mua|Mã khách|MaKhachHang|Mã khách mua|Mã người mua|Mã thẻ",
    "ten_khach_hang": "Tên khách hàng|Tên KH|Khách|Khách hàng|Khách hàng (tên)|Khách hàng mua|Họ tên khách|Khách lẻ/sỉ|Đối tác",
    "ten_hang_hoa": "Tên hàng|Tên hàng hóa|Tên mặt hàng|Tên sản phẩm|ten_hang|Product|Mặt hàng|Hàng bán|Hàng hóa",
    "ten_hang_hoa_chuan": "Tên sản phẩm chuẩn|Tên đầy đủ",
    "ma_hang_hoa": "Mã hàng hóa|Mã H.hóa|Mã hàng bán|Mã hàng chuẩn|Mã SKU|Mã sản phẩm bán|Ma hang|MaHangHoa|ma_sp",
    "ma_vach": "Mã barcode|Barcode|Mã vạch",
    "ma_nha_cung_cap": "Mã NCC|Mã nhà cung cấp|MaNhaCungCap",
    "ma_nhan_vien": "Mã NV|MaNhanVien|Mã NV bán|Nhân viên bán",
    "ma_don_hang": "Mã đơn hàng|Mã hóa đơn|MaHoaDon|Ma don|Mã đơn|Mã bill|Bill|Số CT|Đơn số|HĐ",
    "ma_phieu_nhap": "MaPhieuNhap|Mã phiếu nhập|Mã đơn nhập|Số phiếu",
    "ma_thanh_toan": "Mã thanh toán|Mã TT|MaPhieuThu",
    "don_vi_tinh": "Đơn vị tính|Đơn vị (tính)|ĐV|ĐVT|DVT|dvt|DonViTinh|ĐVT nhập",
    "don_vi_co_ban": "Đơn vị cơ bản|ĐV gốc|DonViCoSo",
    "he_so_quy_doi": "Hệ số quy đổi|HeSoQuyDoi|Hệ số|Tỉ lệ quy đổi",
    "so_luong": "S.L|SL|SL bán|SLg|Sluong|SoLuong|Số lượng|Số lượng sản phẩm|SL nhập|Số lượng nhập",
    "so_luong_nhap_quy_doi": "SLNhapQuyDoi|Số lượng nhập quy đổi",
    "so_luong_tra_quy_doi": "SLTraQuyDoi|Số lượng trả quy đổi",
    "so_thu_tu_dong": "No.|SoThuTu|Số dòng|Dòng",
    "don_gia": "Đơn giá|Đơn giá (đ)|ĐG|Giá 1 đv|Giá sản phẩm|GiaDonVi",
    "gia_ban": "Giá bán|Giá hiện tại|Giá lẻ|GiaBanLe",
    "gia_nhap": "Giá nhập|DonGiaNhap",
    "gia_von": "Giá vốn|GiaVonHang|Giá vốn hiện tại",
    "gia_von_luc_ban": "GiaVonLucBan|Giá vốn lúc bán",
    "thanh_tien_dong_hang": "Thành tiền dòng hàng|Thành tiền (đ)|Amount|TriGia|Cộng",
    "chiet_khau_dong": "Giảm (đ)|CK",
    "chiet_khau_don": "Tiền giảm|Giảm giá HĐ",
    "phi_van_chuyen": "Phí ship|Phi ship|Phí vận chuyển|PhiVanChuyen",
    "tong_tien_hang": "Tổng tiền hàng|TongTienHang|Tiền hàng trước giảm",
    "tien_da_thanh_toan": "Da tra|Đã thu|Khách trả|KhachDaTra",
    "tien_con_no": "Công nợ|Còn nợ|Con no|ConPhaiThu",
    "so_tien_thu": "Tiền thu|SoTienThu|So tien",
    "phuong_thuc_thanh_toan": "Phương thức TT|PhuongThucTT|PTTT|Thanh toán bằng|Hình thức thanh toán|PhuongThuc|Loại TT",
    "phuong_thuc_thanh_toan_chuan": "Hình thức thanh toán chuẩn",
    "kenh_ban": "Kênh|Kênh bán|Kênh đặt|KenhBanHang",
    "trang_thai_don_hang": "Trạng thái đơn hàng|Trạng thái đơn|Trạng thái giao|Trạng thái xử lý|Tiến độ|TT đơn",
    "trang_thai_phieu_nhap": "Trạng thái phiếu",
    "trang_thai_khach_hang": "trang_thai_kh",
    "trang_thai_nha_cung_cap": "trang_thai_ncc",
    "nhom_hang": "Nhóm hàng|Nhóm hàng hóa|Nhóm hàng chuẩn|DanhMuc",
    "thuong_hieu": "Hãng|Thương hiệu|thuong_hieu",
    "ghi_chu": "Ghi chú|Note|Lưu ý|Diễn giải|DienGiai",
    "dang_kinh_doanh": "Đang kinh doanh|ConKinhDoanh",
    "duoc_ban_truc_tiep": "Được bán trực tiếp|ban_truc_tiep",
    "ton_cuoi": "Tồn cuối|TonCuoi|Ton kho|Tồn thực",
    "dinh_muc_ton_toi_thieu": "ton_nho_nhat|Định mức tồn tối thiểu",
    "dinh_muc_ton_toi_da": "ton_lon_nhat|Tồn lớn nhất|Định mức tồn tối đa",
    "ngay_lap_don": "Ngày đặt hàng|Ngày HĐ|NgayLap",
    "thoi_gian_lap_don": "Giờ bán|ThoiGianLap",
    "ngay_thu": "Ngày TT|Ngay thu",
    "han_su_dung": "Hạn sử dụng|HanSuDung",
    "ngay_vao_lam": "NgayNhanViec|Ngày vào làm",
    "diem_hien_tai": "Điểm hiện tại|Điểm hiện có|diem_hien_tai",
    "hoat_chat": "Hoạt chất|ThanhPhanChinh",
    "la_thuoc_ke_don": "Là thuốc kê đơn|BanTheoDon",
    "tien_hoa_hong": "Tiền hoa hồng",
    "bien_so_xe": "Biển số|Biển số xe",
}
ALIASES = {_snake(alias): canonical for canonical, names in GROUPS.items() for alias in names.split("|")}

TABLE_NAMES = {
    ("dev_001", "So_chi_tiet_ban_hang"): {"Trạng thái": "trang_thai_don_hang"},
    ("dev_002", "BanHang"): {"Tổng tiền": "thanh_tien_nguon"},
    ("dev_003", "BanHang"): {"Barcode": "ma_hang_hoa_nguon", "Thành tiền (đ)": "thanh_tien_nguon"},
    ("dev_003", "KhachHang"): {"Trạng thái": "trang_thai_khach_hang"},
    ("dev_003", "LichSuGia"): {"Item": "ten_hang_hoa"},
    ("dev_003", "DonViQuyDoi"): {"Bằng": "he_so_quy_doi", "Quy cách": "don_vi_quy_doi"},
    ("dev_004", "SoBanHang"): {"Amount": "thanh_tien_nguon", "Giờ": "thoi_gian_lap_don", "Tổng phiếu": "tong_tien_don_hang"},
    ("dev_004", "SoGiaoHang"): {"Thời gian giao": "thoi_gian_giao_hang"},
    ("dev_005", "BanHang"): {"Tổng tiền": "thanh_tien_nguon"},
    ("dev_005", "DanhSachQuyDoi"): {"Tỉ lệ quy đổi": "quy_doi_nguon"},
    ("dev_006", "chi_nhanh"): {"TenGoi": "ten_chi_nhanh"},
    ("dev_006", "nhan_vien"): {"TenGoi": "ten_nhan_vien"},
    ("dev_006", "khach_hang"): {"TenGoi": "ten_khach_hang"},
    ("dev_006", "nha_cung_cap"): {"TenGoi": "ten_nha_cung_cap"},
    ("dev_006", "san_pham"): {"TenGoi": "ten_hang_hoa"},
    ("dev_006", "don_hang"): {"ChietKhau": "chiet_khau_don", "TinhTrang": "trang_thai_don_hang"},
    ("dev_006", "phieu_nhap"): {"TinhTrang": "trang_thai_phieu_nhap", "TongGiaTriNhap": "tong_tien_phieu"},
    ("dev_006", "chi_tiet_don"): {"ChietKhau": "chiet_khau_dong"},
    ("dev_006", "BanHang_ChiTiet"): {"ChietKhau": "chiet_khau_dong"},
    ("dev_006", "LoHang_ChiTiet"): {"DonGiaNhap": "gia_nhap_lo"},
    ("dev_007", "danh_muc_hang"): {"Giá": "gia_ban", "Nhóm": "nhom_hang"},
    ("dev_007", "chi_tiet_hoa_don"): {"Mã vạch": "ma_hang_hoa", "Tiền giảm": "chiet_khau_dong"},
    ("dev_007", "chi_tiet_nhap_hang"): {"STT": "so_thu_tu_dong"},
    ("dev_008", "ChiTietHoaDon"): {"Tong tien": "tong_tien_don_hang"},
    ("dev_008", "ChiTietNhapHang"): {"Mã vạch": "ma_hang_hoa", "STT": "so_thu_tu_dong"},
    ("dev_009", "danh_sach_hoa_don"): {"Nợ": "tien_con_no"},
    ("dev_010", "chi_tiet_don"): {"Cộng": "thanh_tien_nguon", "SL quy đổi": "so_luong_quy_doi_nguon"},
    ("dev_010", "don_hang"): {"Xử lý": "trang_thai_don_hang", "Thành tiền": "tong_tien_don_hang"},
    ("dev_010", "khach_hang"): {"Trạng thái": "trang_thai_khach_hang"},
    ("dev_010", "san_pham"): {"Mã vạch": "ma_hang_hoa"},
    ("dev_011", "SoBanHang"): {"Giá": "don_gia", "Bớt": "chiet_khau_don", "Hàng": "ten_hang_hoa"},
    ("dev_013", "BanHang"): {"TT": "thanh_tien_nguon", "Nhóm": "nhom_hang", "Tên chuẩn": "ten_hang_hoa_chuan"},
    ("dev_013", "DanhMuc"): {"Nhóm": "nhom_hang"},
    ("dev_013", "NhapHang"): {"Hàng": "ten_hang_hoa"},
    ("dev_014", "SoBanHang"): {"Giá": "don_gia", "Bớt": "chiet_khau_don", "Hàng": "ten_hang_hoa",
                               "Khách trả": "khach_phai_tra_don_nguon"},
    ("dev_014", "SoGop"): {"Giá": "gia_mua", "Góp/tháng": "tien_gop_hang_thang"},
    ("dev_014", "TraGop"): {"Giá": "gia_mua", "Góp/tháng": "tien_gop_hang_thang"},
}

BUSINESSES_WITH_CUSTOMER_CODES = frozenset({"dev_003", "dev_006", "dev_007", "dev_008", "dev_010"})


def sqlite_column_map(
    business: str, table: str, columns: Iterable[str], *, primary_key: str | None = None,
) -> dict[str, str]:
    columns = tuple(columns)
    overrides = TABLE_NAMES.get((business, table), {})
    normalized_customer = {"Định danh khách", "Tên khách chuẩn"}.issubset(columns)
    coded_customer = business in BUSINESSES_WITH_CUSTOMER_CODES
    mapping = {}
    used = {}
    for column in columns:
        snake = _snake(column)
        name = overrides.get(column, ALIASES.get(snake, snake))
        if column == "Mã dòng chuẩn" and primary_key and column != primary_key:
            continue
        if normalized_customer:
            if column == "Tên khách chuẩn":
                name = "ten_khach_hang"
            elif column == "Định danh khách":
                if not coded_customer:
                    continue
                name = "ma_khach_hang"
            elif column == "Là khách lẻ" or name == "ten_khach_hang":
                continue
        if column == "Khóa đơn":
            name = "id_don_hang"
        elif column == "Trạng thái chuẩn":
            name = "trang_thai_don_hang"
        elif name == "trang_thai_don_hang" and "Trạng thái chuẩn" in columns:
            name = "trang_thai_don_hang_nguon"
        if not name or name[0].isdigit():
            raise ValueError(f"Invalid SQLite column name: {business}/{table}/{column}")
        if name in used:
            raise ValueError(f"Ambiguous SQLite column in {business}/{table}: {used[name]!r}, {column!r} -> {name}")
        mapping[column] = name
        used[name] = column
    return mapping


