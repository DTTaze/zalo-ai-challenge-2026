"""Normalize the released public-test schemas without inventing source facts."""

from __future__ import annotations

import re
from functools import lru_cache
import unicodedata
from typing import Any

import pandas as pd

from src.data.dm_helpers import parse_datetime_scalar, to_money, to_qty
from src.data.money_columns import normalize_money_columns
from src.data.schema_columns import project_columns, prune_empty_columns

SCHEMA_VERSION = 7
NORMALIZER_VERSION = 14
SUPPORTED = {f"dev_{i:03}" for i in range(1, 15)}
PROVENANCE = ("Nguồn file", "Nguồn sheet", "Dòng nguồn")

# source pattern, canonical table, invoice, product, quantity, unit, amount, status
SALES = {
    "001": (r"So_chi_tiet_ban_hang", "So_chi_tiet_ban_hang", "Mã đơn hàng", "Tên hàng hóa", "Số lượng", "Đơn vị tính", "Thành tiền", "Trạng thái"),
    "002": (r"BanHang_T\d+_\d+", "BanHang", "Mã đơn hàng", "Tên sản phẩm", "Số lượng sản phẩm", "Đơn vị tính", "Tổng tiền", "Trạng thái đơn hàng"),
    "003": (r"BanHang_TongHop_\d+(?:__BanHang)?", "BanHang", "Đơn số", "Hàng hóa", "S L|S/L", "ĐV", "Thành tiền đ", "Trạng thái giao"),
    "004": (r"SoBanHang__T.*", "SoBanHang", "Ma don", "Hàng bán", "SL bán", "dvt", "Amount", "Trạng thái xử lý"),
    "005": (r"BanHang_Thang\d+_\d+", "BanHang", "Mã đơn hàng", "Tên sản phẩm", "Số lượng sản phẩm", "Đơn vị tính", "Tổng tiền", "Trạng thái đơn hàng"),
    "007": (r"chi_tiet_hoa_don", "chi_tiet_hoa_don", "Mã bill", "Mặt hàng", "Sluong", "", "Thành tiền", "Tiến độ"),
    "008": (r"ChiTietHoaDon_[12]", "ChiTietHoaDon", "Bill", "Tên hàng", "SLg", "Đơn vị tính", "Thành tiền", "TT đơn"),
    "009": (r"danh_sach_hoa_don", "danh_sach_hoa_don", "Mã hóa đơn", "", "", "", "Giá trị hàng", "Trạng thái đơn"),
    "011": (r"SoBanHang__Sổ bán hàng", "SoBanHang", "STT", "Hàng", "SL", "", "Thành tiền", ""),
    "013": (r"BanHang_\d+__.*", "BanHang", "HĐ", "Tên hàng", "SL", "ĐVT", "TT", ""),
    "014": (r"SoBanHang__T.*", "SoBanHang", "STT", "Hàng", "SL", "", "Thành tiền", ""),
}
ALIASES = {
    "001": {"Danh sách hàng hóa": "Danh_sach_hang_hoa"},
    "003": {
        "BanHang_PhieuThu": "PhieuThu", "SoTay_ChiPhi": "ChiPhi",
        "SoTay_NhapHang": "NhapHang", "ton_kho": "TonKho",
        **{f"BanHang_TongHop_2025__BanHang_{name}": name for name in ("HangHoa", "KhachHang", "DonViQuyDoi", "LichSuGia")},
    },
    "011": {"SoBanHang__Ghi tắt": "GhiTat"},
    "013": {f"QuanLy__{name}": name for name in ("DanhMuc", "KhachHang", "NhapHang", "KhuyenMai", "ThuChi")},
    "014": {"SoBanHang__Ghi tắt": "GhiTat", "SoNo__Sổ nợ": "SoNo", "SoNo__Trả góp": "SoGop", "SoNo__Bảo hành": "SoBaoHanh"},
}
RETAIL = {"", "khach le", "le", "kl", "khach vang lai"}


def label(value: Any) -> str:
    if pd.isna(value):
        return ""
    return " ".join(unicodedata.normalize("NFC", str(value)).strip().casefold().split())


def folded(value: Any) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", label(value)) if unicodedata.category(c) != "Mn").replace("đ", "d")


def field(frame: pd.DataFrame, names: str) -> str | None:
    columns = {re.sub(r"[^a-z0-9]", "", folded(col)): col for col in frame.columns}
    for name in names.split("|"):
        match = columns.get(re.sub(r"[^a-z0-9]", "", folded(name)))
        if match:
            return match
    return None


def values(frame: pd.DataFrame, names: str) -> pd.Series:
    col = field(frame, names)
    return frame[col] if col else pd.Series(None, index=frame.index, dtype=object)


def ids(series: pd.Series) -> pd.Series:
    return series.map(lambda x: re.sub(r"(?<=\d)\.0$", "", str(x).strip()) if pd.notna(x) and str(x).strip() else None).astype("string")


def number(series: pd.Series, money: bool = False) -> pd.Series:
    convert = to_money if money else to_qty
    return pd.to_numeric(convert(series), errors="coerce").astype("Float64")


@lru_cache(maxsize=32768)
def _parse_date(value: Any, year: int | None) -> Any:
    return parse_datetime_scalar(value, year) if pd.notna(value) else pd.NaT


def parsed_dates(frame: pd.DataFrame, names: str) -> pd.Series:
    years = values(frame, "__sheet_year__")
    return pd.to_datetime([
        _parse_date(raw, int(year) if pd.notna(year) else None)
        for raw, year in zip(values(frame, names), years)
    ], errors="coerce").to_series(index=frame.index)


def add_dates(frame: pd.DataFrame, names: str, hours: str = "") -> None:
    col = field(frame, names)
    if not col:
        return
    dates = parsed_dates(frame, col)
    frame["Ngày chuẩn"] = dates.dt.strftime("%Y-%m-%d")
    frame["Tháng chuẩn"] = dates.dt.strftime("%Y-%m")
    frame["Thứ trong tuần"] = (dates.dt.dayofweek + 2).astype("Int64")
    raw_time = values(frame, hours) if hours else values(frame, col)
    extracted = raw_time.astype("string").str.extract(r"(?:^|\s|T)([01]?\d|2[0-3]):[0-5]\d", expand=False)
    if hours:
        numeric = pd.to_numeric(raw_time, errors="coerce")
        hour_number = numeric.where(numeric.between(0, 23))
        hour_number = hour_number.mask(hour_number.between(0, 1, inclusive="neither"), hour_number * 24)
        extracted = pd.to_numeric(extracted).fillna(hour_number // 1)
    frame["Giờ tạo đơn"] = pd.to_numeric(extracted).astype("Int64")
    hour = frame["Giờ tạo đơn"]
    frame["Ca bán"] = hour.map(lambda h: None if pd.isna(h) else "Ca sáng" if 6 <= h < 14 else "Ca chiều" if 14 <= h < 22 else "Ca khác")


def group_rows(frame: pd.DataFrame, anchor: pd.Series, attributes: str) -> pd.DataFrame:
    """Fill only inside a contiguous block with an identified source anchor."""
    group = anchor.fillna(False).astype("int64").cumsum()
    result = frame.copy()
    for name in attributes.split("|"):
        col = field(frame, name)
        if col:
            result[col] = frame[col].groupby(group).ffill().where(group.ne(0), frame[col])
    return result


def order_status(value: Any) -> str | None:
    s = folded(value)
    if not s:
        return None
    if re.search(r"\b(?:huy|cancel|void)|khong giao duoc", s):
        return "huỷ"
    if re.search(r"tra (?:hang|lai|may)|^khach tra$|khach mang tra|returned|return|doi tra|hoan (?:hang|tra)|hang tra ve", s):
        return "trả hàng"
    if re.search(r"dang giao|dang van chuyen|dang ship|dang xu ly|shipping|delivering|in.transit|chua giao", s):
        return "đang giao"
    if re.search(r"hoan thanh|hoan tat|thanh cong|completed|complete|delivered|fulfilled|paid|da giao|da ban|da xu ly|da lay|da xong|^xong$|^ok$|^done$|^success$", s):
        return "hoàn thành"
    return None


def payment_method(value: Any) -> str | None:
    s = folded(value)
    if not s:
        return None
    if "cod" in s:
        return "COD"
    if re.search(r"ghi no|debt|credit|tra gop|mua chiu|^no$", s):
        return "Ghi nợ"
    if re.search(r"chuyen khoan|transfer|^ck$", s):
        return "Chuyển khoản"
    if re.search(r"tien mat|cash|^tm$", s):
        return "Tiền mặt"
    if re.search(r"ewallet|vi dien tu|momo|zalopay", s):
        return "Ví điện tử"
    if re.search(r"card|^the$", s):
        return "Thẻ"
    return None


def annotate_orders(frame: pd.DataFrame, order: str, status: str, *, returned: set[str] | None = None) -> None:
    frame["Khóa đơn"] = ids(values(frame, order))
    raw_status = values(frame, status or "Ghi chú")
    statuses = raw_status.map(order_status)
    missing_status = raw_status.isna() | raw_status.astype("string").str.strip().eq("").fillna(False)
    statuses = statuses.mask(missing_status, "hoàn thành")
    if returned:
        statuses = statuses.mask(frame["Khóa đơn"].isin(returned), "trả hàng")
    priority = statuses.map({"hoàn thành": 1, "đang giao": 2, "huỷ": 3, "trả hàng": 4})
    group_priority = priority.groupby(frame["Khóa đơn"]).transform("max").fillna(priority)
    unknown = raw_status.notna() & ~missing_status & statuses.isna()
    unknown_group = unknown.groupby(frame["Khóa đơn"]).transform("any").fillna(unknown)
    group_priority = group_priority.mask(unknown_group)
    frame["Trạng thái chuẩn"] = group_priority.map({1: "hoàn thành", 2: "đang giao", 3: "huỷ", 4: "trả hàng"})
    frame["Đơn hợp lệ"] = frame["Trạng thái chuẩn"].isin(["hoàn thành", "đang giao"]).astype("Int64").where(group_priority.notna())
    frame["Là dòng đầu đơn"] = (~frame["Khóa đơn"].duplicated() & frame["Khóa đơn"].notna()).astype("Int64")
    frame["Hình thức thanh toán chuẩn"] = values(frame, "Hình thức thanh toán|Thanh toán bằng|Phương thức TT|PhuongThucTT").map(payment_method)
    channel = values(frame, "Kênh|Kênh bán|Kênh đặt|KenhBanHang|Nguồn").map(folded)
    frame["Được tính công nợ"] = (
        frame["Trạng thái chuẩn"].ne("huỷ")
        & frame["Hình thức thanh toán chuẩn"].ne("COD")
        & ~channel.str.contains(r"shopee|tiktok|lazada|tiki|sendo", regex=True)
    ).astype("Int64").where(group_priority.notna())


def customers(frame: pd.DataFrame, code: str = "") -> None:
    name = values(frame, "Khách hàng tên|Khách hàng|Tên khách hàng|Họ tên khách|Khách|Đối tác|Tên khách chuẩn")
    key = ids(values(frame, code)) if code else name.map(label).astype("string")
    retail = key.isna() if code else name.map(folded).isin(RETAIL)
    frame["Định danh khách"] = key.mask(retail)
    frame["Là khách lẻ"] = retail.astype("Int64")
    frame["Tên khách chuẩn"] = name.where(~retail)
    frame["Nhóm khách chuẩn"] = values(frame, "Nhóm khách hàng|Đối tượng KH|Loại khách|LoaiKhachHang").where(~retail)


def attach(
    frame: pd.DataFrame, dimension: pd.DataFrame, left: str, right: str,
    columns: dict[str, str], *, trace_source: bool = False,
) -> list[dict[str, Any]]:
    """Add attributes through a unique lookup, preserving every input row."""
    normalize = folded if any(token in folded(right) for token in ("ten", "biet danh", "hang hoa")) else label
    key = ids(values(dimension, right)).map(normalize)
    left_keys = set(ids(values(frame, left)).map(normalize).dropna()) if trace_source else set()
    used_source_rows: dict[tuple[Any, Any, Any], dict[str, Any]] = {}
    for source, dest in columns.items():
        col = field(dimension, source)
        if not col:
            continue
        lookup = pd.DataFrame({"key": key, "value": dimension[col]}).dropna()
        lookup = lookup.loc[lookup["key"].ne("")].drop_duplicates()
        lookup = lookup.loc[~lookup["key"].duplicated(keep=False)]
        if trace_source and set(PROVENANCE).issubset(dimension.columns):
            for file_name, sheet_name, row in dimension.loc[
                lookup.index[lookup["key"].isin(left_keys)], PROVENANCE
            ].itertuples(index=False, name=None):
                address = (file_name, sheet_name, row)
                used_source_rows[address] = {
                    "file": file_name, "sheet": sheet_name, "row": int(row),
                    "reason": "dimension_enrichment",
                }
        frame[dest] = ids(values(frame, left)).map(normalize).map(lookup.set_index("key")["value"])
    return list(used_source_rows.values())


def conversion_rows(readme: str) -> pd.DataFrame:
    pattern = r"^\s*-\s+([^:\n]+):\s*1\s+([^=\n]+?)\s*=\s*([\d.,]+)\s+([^;\n]+)"
    return pd.DataFrame([
        (name.strip(), unit.strip(), float(factor.replace(",", ".")), base.strip().rstrip("."))
        for name, unit, factor, base in re.findall(pattern, readme, re.M)
    ], columns=["Tên sản phẩm", "Đơn vị quy đổi", "Tỉ lệ quy đổi", "Đơn vị cơ bản"])


def conversion_lookup(rules: pd.DataFrame) -> dict[tuple[str, str], tuple[float, str]]:
    result = {}
    for product, unit, raw, base in zip(*(values(rules, key) for key in (
        "Tên sản phẩm|Hàng", "Đơn vị quy đổi|Loại ĐV", "Tỉ lệ quy đổi|Hệ số", "Đơn vị cơ bản|ĐV gốc"
    ))):
        m = re.fullmatch(r"\s*(\d+(?:[,.]\d+)?)\s*(.*?)\s*", str(raw))
        if not m or not label(product) or not label(unit):
            continue
        entry = (float(m[1].replace(",", ".")), m[2] or (str(base) if pd.notna(base) else ""))
        key = (label(product), label(unit))
        if key in result and result[key] != entry:
            raise ValueError(f"Conflicting unit conversion: {key}")
        result[key] = entry

    def resolve(product: str, unit: str, seen: set[str]) -> tuple[float, str]:
        factor, base = result[product, unit]
        next_unit = label(base)
        if next_unit == unit:
            if factor == 1:
                return factor, base
            raise ValueError(f"Cyclic unit conversion: {product}, {unit}")
        if (product, next_unit) not in result:
            return factor, base
        if next_unit in seen:
            raise ValueError(f"Cyclic unit conversion: {product}, {unit}")
        next_factor, final = resolve(product, next_unit, seen | {unit})
        return factor * next_factor, final

    return {(product, unit): resolve(product, unit, set()) for product, unit in result}


def quantities(frame: pd.DataFrame, item: str, qty: str, unit: str, rules: dict, already: str = "") -> None:
    raw = number(values(frame, qty))
    recorded = number(values(frame, already)) if already else pd.Series(pd.NA, index=frame.index, dtype="Float64")
    converted = [rules.get((label(p), label(u)), (1.0, u)) for p, u in zip(values(frame, item), values(frame, unit))]
    factor = pd.Series([x[0] for x in converted], index=frame.index, dtype="Float64")
    known_ratio = recorded.div(raw.where(raw.ne(0)))
    frame["Hệ số quy đổi"] = known_ratio.fillna(factor)
    frame["Số lượng quy đổi"] = recorded.fillna(raw * factor)
    base_by_product = {product: base for (product, _), (_, base) in rules.items()}
    frame["Đơn vị cơ bản"] = [
        base if pd.notna(base) and label(base) else base_by_product.get(label(product))
        for product, (_, base) in zip(values(frame, item), converted)
    ]


def split_toppings(frame: pd.DataFrame, product: str, qty: str, amount: str) -> pd.DataFrame:
    output = []
    for row in frame.to_dict("records"):
        main, *parts = str(row[product]).split(" + ")
        row.update({"Tên món gốc": re.sub(r"\s*\([ML]\)$", "", main, flags=re.I), "Loại mục": "Món chính", "Là dòng đầu mục": 1})
        size = re.search(r"\(([ML])\)$", main, re.I)
        row["Size"] = size[1].upper() if size else None
        toppings = []
        for part in parts:
            match = re.fullmatch(r"(?:(\d+)\s+)?(.+?)\s*\(([\d.,]+\s*(?:đ|₫|k|tr)?)\)", part.strip())
            if not match:
                raise ValueError(f"Unrecognized topping: {part}")
            cost = to_money(match[3])
            toppings.append({**row, product: match[2], qty: int(match[1] or 1), amount: cost,
                "Đơn vị tính": "phần", "Size": None, "Tên món gốc": match[2], "Loại mục": "Topping", "Là dòng đầu mục": 0})
        if toppings:
            row[product] = main
            row[amount] = to_money(row[amount]) - sum(t[amount] for t in toppings)
        output.extend([row, *toppings])
    return pd.DataFrame(output)


def order_table(sales: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "Khóa đơn", "Ngày chuẩn", "Tháng chuẩn", "Giờ tạo đơn", "Ca bán", "Trạng thái chuẩn",
        "Đơn hợp lệ", "Được tính công nợ", "Hình thức thanh toán chuẩn",
        "Định danh khách", "Là khách lẻ", "Tên khách chuẩn", "Nhóm khách chuẩn", "Khách phải trả đơn", "Tiền nợ ghi chú",
    ]
    cols = [c for c in columns if c in sales]
    return sales.loc[sales["Là dòng đầu đơn"].eq(1), cols].reset_index(drop=True)


def join_order(frame: pd.DataFrame, orders: pd.DataFrame, key: pd.Series, event_date: str = "") -> pd.DataFrame:
    frame = frame.copy()
    frame["Tham chiếu đơn nguồn"] = ids(key)
    frame["Khóa đơn"] = frame["Tham chiếu đơn nguồn"].where(frame["Tham chiếu đơn nguồn"].isin(orders["Khóa đơn"]))
    fields = ["Khóa đơn", "Ngày chuẩn", "Trạng thái chuẩn", "Đơn hợp lệ", "Được tính công nợ", "Hình thức thanh toán chuẩn"]
    lookup = orders[[c for c in fields if c in orders]].rename(columns={"Ngày chuẩn": "Ngày đặt đơn"})
    frame = frame.merge(lookup, how="left", on="Khóa đơn", validate="many_to_one", suffixes=("", " đơn"))
    if event_date:
        add_dates(frame, event_date)
        after = frame["Ngày chuẩn"].astype("string").gt(frame["Ngày đặt đơn"].astype("string"))
        frame["Là trả nợ sau ngày mua"] = (
            after & frame["Trạng thái chuẩn"].ne("huỷ") & frame["Hình thức thanh toán chuẩn"].eq("Ghi nợ")
        ).astype("Int64").where(after.notna())
    return frame


def normalize_phone_ledgers(tables: dict[str, pd.DataFrame], orders: pd.DataFrame) -> None:
    trade = tables["ThuMayCu"]
    tables["ThuMayCu"] = join_order(trade, orders, values(trade, "Trừ vào (STT sổ bán)"))
    tables["ThuMayCu"]["Giá thu chuẩn"] = number(values(tables["ThuMayCu"], "Giá thu"), money=True)
    plans = []
    for table, payments, paid, paid_on in [
        ("SoNo", "TraNo", "Đã trả", "Ngày trả"),
        ("SoGop", "TraGop", "Đã góp", "Ngày góp"),
    ]:
        raw = tables[table]
        if table == "SoNo":
            key = values(raw, "Ghi chú").astype("string").str.extract(r"(?i)\bSTT\s*[:#]?\s*(\d+)", expand=False)
            anchor = values(raw, "Ngày").notna() | values(raw, "Nợ").notna()
        else:
            key = ids(values(raw, "STT"))
            anchor = values(raw, "Ngày").notna() | (key.notna() & key.ne(key.shift()).fillna(True))
        raw = raw.assign(**{"Mã tham chiếu": key})
        raw = group_rows(raw, anchor, "Mã tham chiếu|Ngày|Khách|SĐT")
        contracts = raw.loc[anchor].drop(columns=[field(raw, paid), field(raw, paid_on)]).reset_index(drop=True)
        contracts = join_order(contracts, orders, contracts["Mã tham chiếu"])
        contracts["Ngày mua chuẩn"] = parsed_dates(contracts, "Ngày").dt.strftime("%Y-%m-%d")
        pay = raw.loc[values(raw, paid_on).notna() & values(raw, paid).notna()].copy()
        pay = join_order(pay, orders, pay["Mã tham chiếu"], paid_on)
        pay["Số tiền trả chuẩn"] = number(values(pay, paid), money=True)
        pay["Là trả nợ sau ngày mua"] = (
            pay["Ngày chuẩn"].astype("string").gt(pay["Ngày đặt đơn"].astype("string"))
            & pay["Trạng thái chuẩn"].ne("huỷ")
        ).astype("Int64")
        if table == "SoNo":
            contracts["Nợ lúc mua"] = number(values(contracts, "Nợ"), money=True)
        else:
            contracts["Nợ lúc mua"] = number(values(contracts, "Giá"), money=True) - number(values(contracts, "Trả trước"), money=True)
            contract_dates = parsed_dates(contracts, "Ngày")
            for i, (date, key, periods, due, amount) in enumerate(zip(
                contract_dates, contracts["Khóa đơn"], values(contracts, "Số kỳ"),
                values(contracts, "Hạn góp (ngày)"), number(values(contracts, "Góp/tháng"), money=True),
            )):
                if pd.isna(date) or pd.isna(key) or pd.isna(periods) or pd.isna(due):
                    continue
                for period in range(1, int(periods) + 1):
                    month = (date + pd.DateOffset(months=period)).replace(day=1)
                    limit = month.replace(day=min(int(due), month.days_in_month))
                    plans.append((key, period, limit.strftime("%Y-%m-%d"), amount, *[contracts.at[i, c] for c in PROVENANCE]))
        tables[table] = contracts
        tables[payments] = pay
    tables["LichGop"] = pd.DataFrame(plans, columns=["Khóa đơn", "Số thứ tự kỳ", "Ngày đến hạn", "Tiền đến hạn", *PROVENANCE])
    warranty = tables["SoBaoHanh"]
    received = parsed_dates(warranty, "Ngày nhận")
    warranty["Ngày nhận chuẩn"] = received.dt.strftime("%Y-%m-%d")
    warranty["Quý nhận"] = received.dt.to_period("Q").astype("string")
    warranty["Dòng máy"] = values(warranty, "Máy").map(machine_family)
    warranty["Hãng"] = warranty["Dòng máy"].map(machine_brand)
    contracts = pd.concat([tables["SoNo"]["Khóa đơn"], tables["SoGop"]["Khóa đơn"]]).dropna()
    orders.loc[orders["Khóa đơn"].isin(contracts), "Hình thức thanh toán chuẩn"] = "Ghi nợ"
    tables["SoBanHang"].loc[tables["SoBanHang"]["Khóa đơn"].isin(contracts), "Hình thức thanh toán chuẩn"] = "Ghi nợ"


def machine_family(value: Any) -> str | None:
    return re.split(r"\s+\d+\s*GB\b", str(value), maxsplit=1, flags=re.I)[0].strip() if pd.notna(value) else None


def machine_brand(value: Any) -> str | None:
    if not label(value):
        return None
    return "Apple" if label(value).startswith("iphone") else str(value).split()[0]


def workshop(tables: dict[str, pd.DataFrame]) -> None:
    frame = tables["SoSuaXe"]
    staff = tables["DanhSachTho"]
    name = field(staff, "Họ tên")
    staff["Tên ngắn"] = staff[name].map(lambda v: re.split(r"[.\s]+", folded(v))[-1] if label(v) else None)
    frame["Tên ngắn"] = values(frame, "Thợ").map(lambda v: re.split(r"[.\s]+", folded(v))[-1] if label(v) else None)
    attach(frame, staff, "Tên ngắn", "Tên ngắn", {name: "Thợ chuẩn", "Hoa hồng (%)|Hoa hồng": "Hoa hồng nguồn"})
    frame.drop(columns="Tên ngắn", inplace=True)
    staff.drop(columns="Tên ngắn", inplace=True)
    frame["Tiền chuẩn"] = number(values(frame, "Tiền"), money=True)
    rates = values(frame, "Hoa hồng nguồn").astype("string")
    numeric = pd.to_numeric(rates.str.rstrip("%").str.replace(",", "."), errors="coerce").astype("Float64")
    frame["Tỉ lệ hoa hồng"] = numeric.where(numeric.le(1) & ~rates.str.endswith("%"), numeric / 100)
    frame["Tiền hoa hồng"] = frame["Tiền chuẩn"] * frame["Tỉ lệ hoa hồng"]
    warranty = frame["Tiền chuẩn"].eq(0) | values(frame, "Ghi chú").map(folded).str.contains("bao hanh")
    frame["Là bảo hành"] = warranty.astype("Int64")
    frame["Có thu tiền"] = frame["Tiền chuẩn"].gt(0).astype("Int64") * (1 - frame["Là bảo hành"])
    vehicles = values(frame, "Xe").astype("string")
    plate = r"\b(\d{2}[\s-]*[A-Z]{1,2}\d?[\s-]+\d{3}[.\s]?\d{2}|\d{2}[\s-]*[A-Z]{1,2}[\s-]+\d{4})\b"
    frame["Biển số"] = vehicles.str.upper().str.extract(plate, expand=False).str.replace(r"[^A-Z0-9]", "", regex=True)
    models = vehicles.str.replace(plate, "", regex=True, case=False).str.strip(" -(),")
    model_aliases = {
        "ab": "Air Blade", "airblade": "Air Blade", "alpha": "Wave Alpha", "wave α": "Wave Alpha",
        "rsx": "Wave RSX", "ex": "Exciter", "future 125": "Future", "shmode": "SH Mode",
        "sirius fi": "Sirius", "vario 125": "Vario", "vision 110": "Vision", "winner x": "Winner",
    }
    frame["Dòng xe"] = models.map(lambda v: model_aliases.get(label(v), label(v).title()) if pd.notna(v) else None)
    frame["Dòng xe"] = frame["Dòng xe"].replace({"Wave Rsx": "Wave RSX", "Sh Mode": "SH Mode"})
    jobs = values(frame, "Làm gì").map(folded).str.replace(r"\bva (?:ruot|sam)\b", "va", regex=True)
    for key, pattern in {
        "Làm nhớt máy": r"\bnhot\b(?!\s+(?:lap|hop so))",
        "Làm nhớt láp": r"\bnhot\s+(?:lap|hop so)\b",
        "Làm thay ruột": r"\b(?:thay\s+(?:ruot|sam)|(?<!va )ruot)\b",
        "Làm vá ruột": r"\bva\b",
        "Làm sửa điện": r"\b(?:sua|lam)\s+dien\b",
    }.items():
        frame[key] = (jobs.str.contains(pattern) & ~warranty).astype("Int64")


def pos_sales(tables: dict[str, pd.DataFrame], business: str) -> tuple[pd.DataFrame, str, dict[str, Any]]:
    orders, lines = tables["don_hang"], tables["chi_tiet_don"].copy()
    excluded_rows: list[dict[str, Any]] = []
    if business == "006":
        order, line_order = "MaHoaDon", "MaHoaDon"
        product, line_product = "MaHangHoa", "MaHangHoa"
        status, date, qty, unit, amount, recorded = "TinhTrang", "ThoiGianLap|NgayLap", "SL", "DonViTinh", "TriGia", "SLQuyDoi"
        customer, customer_key = "MaKhachHang", "MaKhachHang"
        returned = set(ids(tables["tra_hang"]["MaHoaDon"]).dropna())
    else:
        order, line_order = "Số CT", "Mã bill"
        product, line_product = "Mã vạch", "Mã H hóa"
        status, date, qty, unit, amount, recorded = "Xử lý", "Date", "SoLuong", "dvt", "Cộng", "SL quy đổi"
        customer, customer_key = "Mã thẻ", "Mã khách"
        returned = set()
        headers = values(orders, order).map(folded)
        summary_rows = headers.str.match(r"^(?:tong|cong|subtotal)(?:\s|$)")
        for file_name, sheet_name, row in orders.loc[summary_rows, PROVENANCE].itertuples(index=False, name=None):
            excluded_rows.append({"file": file_name, "sheet": sheet_name, "row": int(row), "reason": "summary_row"})
        orders = orders.loc[~summary_rows].copy()
        tables["don_hang"] = orders
        repeated_headers = values(lines, line_order).map(folded).eq(folded(line_order))
        for file_name, sheet_name, row in lines.loc[repeated_headers, PROVENANCE].itertuples(index=False, name=None):
            excluded_rows.append({"file": file_name, "sheet": sheet_name, "row": int(row), "reason": "repeated_header"})
        lines = lines.loc[~repeated_headers].copy()
    annotate_orders(orders, order, status, returned=returned)
    add_dates(orders, date)
    orders["Khách phải trả đơn"] = number(values(orders, "TongThanhToan" if business == "006" else "Thành tiền"), money=True)
    attach(orders, tables["khach_hang"], customer, customer_key, {
        "TenGoi|Khách lẻ sỉ": "Tên khách chuẩn", "LoaiKhachHang|Loại khách": "Nhóm khách hàng",
    })
    customers(orders, customer)
    line_key = ids(values(lines, line_order))
    inherited = [c for c in order_table(orders) if c != "Khóa đơn"]
    lines["Khóa đơn"] = line_key
    lines = lines.merge(orders[["Khóa đơn", *inherited]], on="Khóa đơn", how="left", validate="many_to_one")
    lines["Là dòng đầu đơn"] = (~lines["Khóa đơn"].duplicated() & lines["Khóa đơn"].notna()).astype("Int64")
    attach(lines, tables["san_pham"], line_product, product, {
        "TenGoi|ten hang": "Tên sản phẩm chuẩn", "DanhMuc|Nhóm hàng": "Nhóm hàng chuẩn",
        "DonViCoSo|Đơn vị tính": "Đơn vị danh mục", "Thương hiệu|thuong_hieu": "Thương hiệu chuẩn",
        "Thuộc tính": "Thuộc tính danh mục", "Số / Size": "Số / Size",
    })
    quantities(lines, "Tên sản phẩm chuẩn", qty, unit, {}, recorded)
    lines["Đơn vị cơ bản"] = lines["Đơn vị danh mục"].fillna(lines["Đơn vị cơ bản"])
    lines["Thành tiền dòng hàng"] = number(values(lines, amount), money=True)
    lines["Là mặt hàng"] = 1
    if business == "006":
        attach(lines, tables["thong_tin_thuoc"], line_product, product, {
            "ThanhPhanChinh": "Hoạt chất", "BanTheoDon": "Kê đơn nguồn",
        })
        lines["Là thuốc kê đơn"] = values(lines, "Kê đơn nguồn").map(lambda v: int(folded(v) in {"true", "1", "1.0", "co"}))
        lines["Giá vốn dòng"] = number(values(lines, "GiaVonLucBan"), money=True) * number(values(lines, qty))
        lines["Lãi gộp dòng"] = lines["Thành tiền dòng hàng"] - lines["Giá vốn dòng"]
        return lines, "BanHang_ChiTiet", {"excluded_rows": excluded_rows}
    if "Số / Size" not in lines:
        lines["Số / Size"] = values(lines, "Số / Size")
    return lines, "chi_tiet_don", {"excluded_rows": excluded_rows}
 

def normalize_sales(tables: dict[str, pd.DataFrame], business: str, readme: str) -> tuple[str, dict, dict]:
    pattern, name, order, item, qty, unit, amount, status = SALES[business]
    chunks = []
    drops = {}
    excluded_rows: list[dict[str, Any]] = []

    def record_excluded(part: pd.DataFrame, mask: pd.Series, reason: str) -> None:
        for file_name, sheet_name, row in part.loc[mask, PROVENANCE].itertuples(index=False, name=None):
            excluded_rows.append({"file": file_name, "sheet": sheet_name, "row": int(row), "reason": reason})

    for key in sorted(tables):
        if not re.fullmatch(pattern, key):
            continue
        part = tables[key]
        order_col = field(part, order)
        if not order_col:
            raise ValueError(f"{key} lacks expected order column {order}")
        repeated_header = part[order_col].map(folded).eq(folded(order_col))
        record_excluded(part, repeated_header, "repeated_header")
        part = part.loc[~repeated_header].copy()
        if business == "009":
            daily_total = ids(part[order_col]).isna() & values(part, "Đối tác").map(folded).str.startswith("tong ngay ")
            record_excluded(part, daily_total, "daily_total")
            part = part.loc[~daily_total].copy()
        if business in {"004", "005", "011", "013", "014"}:
            keys = ids(part[order_col])
            anchor = keys.notna() & keys.ne(keys.ffill().shift()).fillna(True)
            attrs = (
                "Thời gian|Giờ|Khách hàng (tên)|Trạng thái xử lý|Tổng phiếu" if business == "004"
                else "Ngày đặt hàng|Tên khách hàng|Trạng thái đơn hàng" if business == "005"
                else "Ngày|Khách|Kênh|Ghi chú|Bớt|Thu máy cũ|Khách trả"
            )
            part = group_rows(part, anchor, f"{order_col}|{attrs}")
        chunks.append(part)
        drops[key] = len(part)
    if not chunks:
        raise ValueError(f"No matching sales tables for {business}: {list(tables)}")
    for key in drops:
        del tables[key]
    frame = pd.concat(chunks, ignore_index=True)
    comparable = [c for c in frame if c not in PROVENANCE and not c.startswith("__")]
    duplicates = ids(values(frame, order)).notna() & frame.duplicated(comparable)
    dropped = int(duplicates.sum())
    record_excluded(frame, duplicates, "duplicate")
    frame = frame.loc[~duplicates].reset_index(drop=True)
    if business == "002":
        frame = split_toppings(frame, field(frame, item), field(frame, qty), field(frame, amount))
    if business == "007":
        frame.drop(columns=[c for alias in ("Nội dung", "Giới tính", "Trạng thái HĐĐT")
                            if (c := field(frame, alias)) and frame[c].isna().all()], inplace=True)

    returned = set()
    if business == "004":
        frame["Là dòng âm trả hàng"] = number(values(frame, qty)).lt(0).fillna(False).astype("Int64")
        returned = set(ids(values(frame, order))[frame["Là dòng âm trả hàng"].eq(1)].dropna())
    elif business == "005":
        lots = tables["DonHang_Lo"]
        returned = set(ids(values(lots, "Mã đơn hàng"))[number(values(lots, "Số lượng trả")).gt(0)].dropna())

    annotate_orders(frame, order, status, returned=returned)
    date = {
        "002": "Ngày đặt hàng", "003": "Ngày HĐ", "004": "Thời gian",
        "005": "Ngày đặt hàng", "007": "Giờ bán|Ngày giao dịch",
        "008": "Giờ bán|Ngày xuất", "009": "Ngày tháng",
    }.get(business, "Ngày")
    add_dates(frame, date, {"003": "Giờ tạo đơn", "004": "Giờ"}.get(business, ""))
    if business == "004":
        frame["Ngày ghi nhận"] = frame["Ngày chuẩn"]
        is_sale = frame["Là dòng âm trả hàng"].eq(0)
        attributes = ("Ngày chuẩn", "Tháng chuẩn", "Thứ trong tuần", "Giờ tạo đơn", "Ca bán")
        lookup = frame.loc[is_sale & frame["Khóa đơn"].notna(), ["Khóa đơn", *attributes]]
        lookup = lookup.drop_duplicates("Khóa đơn").set_index("Khóa đơn")
        for attr in attributes:
            frame[attr] = frame["Khóa đơn"].map(lookup[attr]).fillna(frame[attr])
    customers(frame, {"003": "Mã khách", "007": "Mã khách mua", "008": "Mã người mua"}.get(business, ""))
    frame["Thành tiền dòng hàng"] = number(values(frame, amount), money=True)
    line_type = values(frame, item).map(folded)
    special = {"phi phuc vu", "phi ship", "voucher", "dung diem"}
    if item:
        frame["Là mặt hàng"] = (~line_type.isin(special) & line_type.ne("")).astype("Int64")
    if business == "013":
        kinds = line_type.map({"voucher": "Voucher", "dung diem": "Dùng điểm", "phi ship": "Phí ship"})
        frame["Loại dòng"] = kinds.fillna("Hàng hóa")
        frame["Tiền giảm hoặc phí dương"] = frame["Thành tiền dòng hàng"].abs().where(kinds.notna())
        frame["Thành tiền dòng hàng"] = frame["Thành tiền dòng hàng"].mask(kinds.notna(), 0)
    if business == "004":
        frame["Thành tiền dòng hàng"] = frame["Thành tiền dòng hàng"].mask(frame["Là dòng âm trả hàng"].eq(1), 0)
    if business == "003":
        attach(frame, tables["KhachHang"], "Mã khách", "Mã KH mua", {
            "Khách hàng mua": "Tên danh mục", "Đối tượng KH": "Nhóm danh mục",
        })
        frame["Tên khách chuẩn"] = frame["Tên danh mục"].fillna(frame["Tên khách chuẩn"]).where(frame["Là khách lẻ"].eq(0))
        frame["Nhóm khách chuẩn"] = frame["Nhóm danh mục"].where(frame["Là khách lẻ"].eq(0))
    if business == "008":
        note = values(frame, "Note").astype("string").str.lower()
        amount_pattern = r"([\d.,]+\s*(?:nghìn|ngàn|đ|k|tr\d*)?)"
        remaining = note.str.extract(r"(?:còn thiếu|thiếu lại|còn nợ|ghi sổ|\bnợ)\s*[:=]?\s*" + amount_pattern, expand=False)
        remaining = number(remaining.str.replace(r"nghìn|ngàn", "k", regex=True), money=True)
        paid_up = note.str.contains(r"(?:trả đủ|ck đủ|trả hết)", na=False)
        entire = note.str.contains("nợ cả đơn", na=False)
        advance = note.str.extract(r"đưa trước\s*" + amount_pattern, expand=False)
        advance = number(advance.str.replace(r"nghìn|ngàn", "k", regex=True), money=True)
        total = number(values(frame, "Tong tien"), money=True)
        remaining = remaining.where(~entire, total)
        remaining = remaining.where(~note.str.contains("còn lại ghi sổ", na=False), total - advance)
        frame["Tiền nợ ghi chú"] = remaining.mask(paid_up, 0)
    total_col = {"003": "Tổng thanh toán", "004": "Tổng phiếu", "008": "Tong tien", "009": "TongTien"}.get(business)
    if total_col:
        frame["Khách phải trả đơn"] = number(values(frame, total_col), money=True)
    if business == "009":
        for alias in ("TongTien", "Nợ", "Đã thu", "Giá trị hàng"):
            if col := field(frame, alias):
                frame[col] = number(frame[col], money=True)

    readme_rules = conversion_rows(readme)
    if business == "004":
        cat = tables["DanhMuc"]
        local = cat.rename(columns={field(cat, "Hàng"): "Tên sản phẩm", field(cat, "Loại ĐV"): "Đơn vị quy đổi",
                                    field(cat, "Hệ số"): "Tỉ lệ quy đổi", field(cat, "ĐV gốc"): "Đơn vị cơ bản"})
        bundles = pd.DataFrame([
            (f"Ống PVC Bình Minh D{size} cây 4m", "bó", 10, "cây") for size in (32, 50, 90)
        ], columns=readme_rules.columns)
        readme_rules = pd.concat([local[readme_rules.columns], bundles], ignore_index=True).drop_duplicates()
    if business in {"001", "004", "007", "008"} and not readme_rules.empty:
        tables[{"001": "Quy_doi_don_vi", "004": "QuyDoiDonVi", "007": "quy_doi_don_vi", "008": "QuyDoiDonVi"}[business]] = readme_rules
    rules_frame = tables.get("DanhSachQuyDoi", readme_rules)
    rules = conversion_lookup(rules_frame)
    if business == "001":
        tables["Danh_sach_hang_hoa"]["Đơn vị cơ bản"] = values(tables["Danh_sach_hang_hoa"], "Đơn vị tính")
    if business == "005":
        rules_frame["Hệ số quy đổi"] = [rules.get((label(p), label(u)), (None, None))[0]
                                       for p, u in zip(values(rules_frame, "Tên sản phẩm"), values(rules_frame, "Đơn vị quy đổi"))]
    if business == "013":
        cat = tables["DanhMuc"]
        raw_rules = cat.assign(**{"Quy đổi nguồn": values(cat, "Quy đổi").astype("string").str.split(";")}).explode("Quy đổi nguồn")
        mapped = raw_rules["Quy đổi nguồn"].str.extract(r"(?i)^\s*1\s+(.+?)\s*=\s*(\d+(?:[.,]\d+)?)\s+(.+?)\s*$")
        tables["QuyDoiDonVi"] = pd.DataFrame({
            "Tên sản phẩm": values(raw_rules, "Tên hàng"), "Đơn vị quy đổi": mapped[0],
            "Tỉ lệ quy đổi": pd.to_numeric(mapped[1].str.replace(",", ".")), "Đơn vị cơ bản": mapped[2],
        }).dropna().reset_index(drop=True)
        cat["Đơn vị cơ bản"] = values(cat, "ĐVT")
        aliases = cat.assign(**{"Biệt danh": values(cat, "Tên gọi khác").astype("string").str.split(r"\s*[,;|/]\s*", regex=True)}).explode("Biệt danh")
        aliases = pd.concat([aliases, cat.assign(**{"Biệt danh": values(cat, "Tên hàng")})], ignore_index=True)
        attach(frame, aliases, item, "Biệt danh", {
            "Tên hàng": "Tên chuẩn", "Nhóm": "Nhóm", "Hãng": "Hãng", "Số / Size": "Số / Size",
            "Mã SP": "Mã SP", "ĐVT": "Đơn vị danh mục",
        })
        item_for_rules = "Tên chuẩn"
        rules = conversion_lookup(tables["QuyDoiDonVi"])
    else:
        item_for_rules = item
    if business in {"001", "003", "005", "007", "008"}:
        table, left, right, attrs = {
            "001": ("Danh_sach_hang_hoa", item, item, {"Mã hàng hóa": "Mã hàng hóa", "Nhóm hàng hóa": "Nhóm hàng hóa", "Đơn vị tính": "Đơn vị danh mục", "Giá vốn": "Giá vốn đơn vị"}),
            # The sales export labels this field Barcode, but stores the product code (SP...).
            "003": ("HangHoa", "Barcode", "Mã H.hóa", {"Mã H.hóa": "Mã hàng chuẩn", "Nhóm hàng": "Nhóm hàng", "DVT": "Đơn vị danh mục"}),
            "005": ("DanhSachSanPham", item, item, {"Tên sản phẩm": "Tên sản phẩm chuẩn", "Mã SKU": "Mã SKU", "Loại sản phẩm": "Loại sản phẩm", "Hoạt chất": "Hoạt chất", "Là thuốc kê đơn": "Là thuốc kê đơn", "Đơn vị": "Đơn vị danh mục"}),
            "007": ("danh_muc_hang", "Mã vạch", "Mã SKU", {"ĐVT": "Đơn vị danh mục", "Nhóm": "Nhóm hàng"}),
            "008": ("DanhMucHang", "Ma hang", "Mã sản phẩm bán", {"DVT": "Đơn vị danh mục"}),
        }[business]
        attach(frame, tables[table], left, right, attrs)
    if business == "005":
        item_for_rules = "Tên sản phẩm chuẩn"
    if qty:
        recorded = {"001": "Số lượng quy đổi", "003": "SL ĐV cơ bản", "007": "Số lượng lẻ", "008": "SL lẻ"}.get(business, "")
        quantities(frame, item_for_rules, qty, unit, rules, recorded)
        frame["Đơn vị cơ bản"] = values(frame, "Đơn vị danh mục").fillna(frame["Đơn vị cơ bản"])
    if business in {"001", "003"}:
        cost = values(frame, "Giá vốn đơn vị" if business == "001" else "Giá vốn lúc bán")
        units = frame["Số lượng quy đổi"] if business == "001" else number(values(frame, qty))
        frame["Giá vốn dòng"] = number(cost, money=True) * units
        frame["Lãi gộp dòng"] = frame["Thành tiền dòng hàng"] - frame["Giá vốn dòng"]
    if business in {"011", "014"}:
        cat = tables["GhiTat"]
        cat["Dòng máy"] = values(cat, "Tên hàng").map(machine_family)
        cat["Hãng"] = cat["Dòng máy"].map(machine_brand)
        by_alias = cat.assign(**{"Biệt danh": values(cat, "Ghi tắt")})
        by_full_name = cat.assign(**{"Biệt danh": values(cat, "Tên hàng")})
        phone_names = pd.concat([by_alias, by_full_name], ignore_index=True)
        attach(frame, phone_names, item, "Biệt danh", {"Tên hàng": "Tên đầy đủ", "Loại": "Loại hàng", "Dòng máy": "Dòng máy", "Hãng": "Hãng"})
        frame["Khách phải trả đơn"] = number(values(frame, "Khách trả"), money=True)
        for col in ("Bớt", "Thu máy cũ"):
            if actual := field(frame, col):
                frame[actual] = number(frame[actual], money=True).fillna(0)
    tables[name] = frame
    return name, rules, {"input": drops, "deduplicated": dropped, "rows": len(frame),
                         "excluded_rows": excluded_rows}


def normalize_lots(tables: dict[str, pd.DataFrame], business: str) -> None:
    if business == "005":
        head = tables["DonNhapHang"]
        detail = tables["DonNhapHang_ChiTiet"]
        lots = detail.copy()
        attach(lots, head, "Mã đơn nhập", "Mã đơn nhập", {"Ngày nhập": "Ngày nhập", "Mã nhà cung cấp": "Mã nhà cung cấp"})
        lots["Hạn dùng chuẩn"] = parsed_dates(lots, "Hạn sử dụng").dt.strftime("%Y-%m-%d")
        lots["Số lượng nhập quy đổi"] = number(values(lots, "Số lượng nhập"))
        for col in ("Giá nhập đơn vị cơ bản", "Tiền vốn lô tồn"):
            lots[col] = pd.Series(pd.NA, index=lots.index, dtype="Float64")
        orders = tables["DonHang_Chuan"]
        moves = tables["DonHang_Lo"]
        tables["DonHang_Lo"] = join_order(moves, orders, values(moves, "Mã đơn hàng"))
    else:
        lots = tables["lo_hang"].copy()
        attach(lots, tables["san_pham"], "MaHangHoa", "MaHangHoa", {"TenGoi": "Tên sản phẩm", "DonViCoSo": "Đơn vị cơ bản"})
        attach(lots, tables["phieu_nhap"], "MaPhieuNhap", "MaPhieuNhap", {"NgayNhapKho": "Ngày nhập"})
        lots["Hạn dùng chuẩn"] = parsed_dates(lots, "HanSuDung").dt.strftime("%Y-%m-%d")
        lots["Số lượng nhập quy đổi"] = number(values(lots, "SLNhapQuyDoi"))
        details = tables["chi_tiet_nhap"]
        attach(lots, details, "MaLo", "MaLo", {"SL": "Số lượng nhập nguồn", "DonGiaNhap": "Giá nhập nguồn"})
        entered_qty = number(values(lots, "Số lượng nhập nguồn"))
        factor = lots["Số lượng nhập quy đổi"].div(entered_qty.where(entered_qty.gt(0)))
        lots["Giá nhập đơn vị cơ bản"] = number(values(lots, "Giá nhập nguồn"), money=True).div(factor.where(factor.gt(0)))
        moves = tables["chi_tiet_don_lo"]
        tables["chi_tiet_don_lo"] = join_order(moves, tables["DonHang_Chuan"], values(moves, "MaHoaDon"))
    add_dates(lots, "Ngày nhập")
    lots["Ngày nhập chuẩn"] = lots["Ngày chuẩn"]
    tables["LoHang_ChiTiet"] = lots


def normalize_business_tables(
    business_id: str, source: dict[str, pd.DataFrame], readme: str,
) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    business = business_id.removeprefix("dev_")
    tables = {}
    for name, raw in source.items():
        frame = raw.copy()
        for target, internal in zip(PROVENANCE, ("__source_file__", "__sheet__", "__source_row__")):
            frame[target] = frame[internal] if internal in frame else None
        tables[ALIASES.get(business, {}).get(name, name)] = frame
    manifest: dict[str, Any] = {
        "business": business_id, "schema_version": SCHEMA_VERSION, "normalizer_version": NORMALIZER_VERSION,
        "source": {name: {"rows": len(raw), "columns": list(raw.columns)} for name, raw in source.items()},
        "tables": {}, "unavailable": {}, "snapshot_dates": {},
    }
    sales_name = None
    rules = {}
    if business == "006":
        for name, raw_column in (("chi_tiet_don", "SLQuyDoi"), ("chi_tiet_don_lo", "SLQuyDoi"), ("the_kho", "SLQuyDoi")):
            tables[name]["Số lượng quy đổi"] = number(values(tables[name], raw_column))
    if business == "010" and not field(tables["san_pham"], "Số / Size"):
        manifest["unavailable"]["Số / Size"] = "Danh mục dev_010 không ghi cột Số / Size"
    if business == "005":
        products = tables["DanhSachSanPham"]
        manifest["enrichment_source_rows"] = attach(
            products, tables["DanhSachThuoc"], "Mã SKU", "Mã SKU",
            {"Hoạt chất": "Hoạt chất", "Thuốc kê đơn": "Kê đơn nguồn"}, trace_source=True,
        )
        products["Là thuốc kê đơn"] = values(products, "Kê đơn nguồn").map(lambda v: int(folded(v) in {"true", "1", "1.0", "co"}))
        products["Đơn vị cơ bản"] = values(products, "Đơn vị")
        del tables["DanhSachThuoc"]
        manifest["unavailable"]["Tiền vốn lô tồn"] = "Nguồn dev_005 không ghi giá nhập theo lô"
        manifest["unavailable"]["Giá nhập đơn vị cơ bản"] = manifest["unavailable"]["Tiền vốn lô tồn"]
    if business in SALES:
        sales_name, rules, manifest["sales_reconciliation"] = normalize_sales(tables, business, readme)
        tables["DonHang_Chuan"] = order_table(tables[sales_name])
    elif business in {"006", "010"}:
        sales, sales_name, manifest["pos_reconciliation"] = pos_sales(tables, business)
        tables[sales_name] = sales
        tables["DonHang_Chuan"] = order_table(tables["don_hang"])
        if business == "010":
            conversion = conversion_rows(readme)
            tables["quy_doi_don_vi"] = conversion
    elif business == "012":
        chunks = [tables.pop(key) for key in list(tables) if key.startswith("SoSuaXe__")]
        tables["SoSuaXe"] = pd.concat(chunks, ignore_index=True)
        add_dates(tables["SoSuaXe"], "Ngày")
        workshop(tables)
        manifest["workshop_input_rows"] = sum(map(len, chunks))

    if "DonHang_Chuan" in tables:
        orders = tables["DonHang_Chuan"]
        payment = {"003": ("PhieuThu", "Ma don", "Ngày TT"), "006": ("thanh_toan", "MaHoaDon", "NgayGioThu"),
                   "010": ("thanh_toan", "Mã đơn", "Ngay thu")}.get(business)
        if payment:
            key, ref, date = payment
            tables[key] = join_order(tables[key], orders, values(tables[key], ref), date)
        if business == "014":
            normalize_phone_ledgers(tables, orders)
        if business in {"005", "006"}:
            normalize_lots(tables, business)
        if business == "004":
            due = tables["SoHanNo"]
            tables["SoHanNo"] = join_order(due, orders, values(due, "Mã đơn hàng"))
            tables["SoHanNo"]["Ngày đến hạn"] = parsed_dates(tables["SoHanNo"], "Ngày phải trả").dt.strftime("%Y-%m-%d")
            delivery = tables["SoGiaoHang"]
            delivery = join_order(delivery, orders, values(delivery, "Số đơn"), "Thời gian giao")
            tables["SoGiaoHang"] = delivery.rename(columns={"Ngày chuẩn": "Ngày giao chuẩn", "Tháng chuẩn": "Tháng giao chuẩn"})
    if business == "004":
        manifest["unavailable"]["Lịch sử trả nợ"] = "Nguồn dev_004 có sổ hạn nợ, không có sổ phiếu thu"
    if business == "009":
        manifest["snapshot_dates"]["Nợ"] = "2026-06-24"
    if business == "008":
        manifest["snapshot_dates"].update({"Tiền nợ ghi chú": "2026-07-22", "Tồn thực": "2026-07-22"})
        manifest["unavailable"]["Lịch sử trả nợ"] = "Note chỉ ghi số dư tại cuối dữ liệu"

    for name, frame in tables.items():
        if "Ngày chuẩn" not in frame and name not in {sales_name, "DonHang_Chuan"}:
            add_dates(frame, "Ngày nhập|Ngày mua|Ngày đăng ký|Ngày áp dụng|Ngày nhận|Ngày|NgayNhapKho|NgayGioPhatSinh|NgayGioTra|NgayApDung|Ngày vào làm")
        if name == "KhachHang" and field(frame, "Ngày đăng ký"):
            frame["Ngày đăng ký chuẩn"] = frame["Ngày chuẩn"]
            frame["Tháng đăng ký chuẩn"] = frame["Tháng chuẩn"]
        if name.lower() in {"nhaphang", "sonhaphang", "chi_tiet_nhap_hang", "chitietnhaphang"}:
            quantities(frame, "Product|Hàng hóa|Tên mặt hàng|Hàng", "SL nhập|SL", "ĐVT nhập|ĐVT", rules)
            state = values(frame, "Trạng thái phiếu").map(order_status)
            if state.notna().any():
                frame["Phiếu hợp lệ"] = state.ne("huỷ").astype("Int64").where(state.notna())
        keys = {
            "Danh_sach_hang_hoa": "Mã hàng hóa", "DanhSachSanPham": "Mã SKU", "DanhSachTho": "Họ tên",
            "DanhMucHang": "Mã sản phẩm bán", "danh_muc_hang": "Mã SKU",
            "GhiTat": "Ghi tắt", "LoHang_ChiTiet": "Mã lô|MaLo",
        }
        natural = field(frame, keys[name]) if name in keys else None
        if natural and (frame[natural].isna().any() or not frame[natural].is_unique):
            natural = None
        primary = "Khóa đơn" if name == "DonHang_Chuan" else natural or "Mã dòng chuẩn"
        if name != "DonHang_Chuan":
            frame.insert(0, "Mã dòng chuẩn", range(1, len(frame) + 1))
        if frame[primary].isna().any() or not frame[primary].is_unique:
            raise ValueError(f"{business_id}/{name} invalid primary key: {primary}")
        order_fk = name != "DonHang_Chuan" and "Khóa đơn" in frame and "DonHang_Chuan" in tables
        if order_fk:
            orphan = frame["Khóa đơn"].notna() & ~frame["Khóa đơn"].isin(tables["DonHang_Chuan"]["Khóa đơn"])
            if orphan.any():
                frame.loc[orphan, "Tham chiếu đơn nguồn"] = frame.loc[orphan, "Khóa đơn"]
                frame.loc[orphan, "Khóa đơn"] = pd.NA
        unmatched = int((frame["Tham chiếu đơn nguồn"].notna() & frame["Khóa đơn"].isna()).sum()) if "Tham chiếu đơn nguồn" in frame else 0
        frame, monetary, invalid_money = normalize_money_columns(business_id, name, frame)
        money_role_review = frame.attrs.get("money_role_review", {})
        ambiguous_money = frame.attrs.get("ambiguous_money", {})
        frame, aliases = project_columns(name, frame, primary)
        required = {primary, "Khóa đơn"} if order_fk else {primary}
        frame, empty = prune_empty_columns(frame, required)
        mapped_money = list(dict.fromkeys(aliases.get(col, col) for col in monetary))
        tables[name] = frame
        manifest["tables"][name] = {
            "rows": len(frame), "primary_key": primary, "order_foreign_key": order_fk,
            "column_aliases": {old: new for old, new in aliases.items() if new in frame},
            "empty_columns": sorted(set(empty) | {old for old, new in aliases.items() if new in empty}),
            "money_columns": [col for col in mapped_money if col in frame],
            "invalid_money": invalid_money,
            "money_role_review": money_role_review,
            "ambiguous_money": ambiguous_money,
            "columns": {c: {"dtype": str(frame[c].dtype), "null_count": int(frame[c].isna().sum())} for c in frame},
            "unmatched_order_rows": unmatched,
        }
    return tables, manifest
