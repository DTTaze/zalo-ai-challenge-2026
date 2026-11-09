"""Battle-tested Vietnamese messy-spreadsheet parsing & accounting helpers for DataMate sandbox."""

from __future__ import annotations

import datetime as dt
import math
import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

import numpy as np
import pandas as pd

_EXCEL_EPOCH = dt.datetime(1899, 12, 30)

_COMPOUND_TR_RE = re.compile(r"^([+-]?\d+)\s*tr(?:iệu|ieu)?\s*(\d+)$", re.IGNORECASE)
_COMPOUND_K_RE = re.compile(r"^([+-]?\d+)\s*k\s*(\d+)$", re.IGNORECASE)
_UNIT_TR_RE = re.compile(r"^([+-]?\d+(?:[.,]\d+)?)\s*(?:tr|triệu|trieu)$", re.IGNORECASE)
_UNIT_K_RE = re.compile(r"^([+-]?\d+(?:[.,]\d+)?)\s*(?:k|nghìn|nghin|ngàn|ngan)$", re.IGNORECASE)
_CURRENCY = r"(?:vnđ|vnd|đồng|dong|đ|₫)"
_CURRENCY_RE = re.compile(rf"^{_CURRENCY}\s*|\s*{_CURRENCY}$", re.IGNORECASE)
_DOT_THOUSANDS_RE = re.compile(r"^[+-]?\d{1,3}(?:\.\d{3})+$")
_COMMA_THOUSANDS_RE = re.compile(r"^[+-]?\d{1,3}(?:,\d{3})+$")
_LEADING_NUM_RE = re.compile(r"^\s*([+-]?\d+(?:[.,]\d+)?)")

_ISO_DT_RE = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T\s]+(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?$")
_DMY_DT_RE = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?:\s+(\d{1,2}):(\d{1,2})(?::(\d{1,2}))?)?$")
_VN_THG_Y_RE = re.compile(r"^(?:ngày\s*)?(\d{1,2})\s*(?:thg|tháng|thang)\s*(\d{1,2})(?:\s*(?:năm|nam|,)?\s*(\d{4}))?$", re.IGNORECASE)
_DM_NO_YEAR_RE = re.compile(r"^(\d{1,2})[/.-](\d{1,2})$")


def _is_vector(obj: Any) -> bool:
    return isinstance(obj, (pd.Series, pd.Index, np.ndarray, list, tuple))


def round_vnd(val: Any) -> Any:
    """Round money to integer VND with half-up (0.5 -> 1) per Rulebook §3 & §9. Accepts scalar or Series."""
    if isinstance(val, pd.Series):
        return val.map(lambda x: round_vnd(x) if pd.notna(x) else x)
    return int(Decimal(str(float(val) if isinstance(val, np.floating) else val)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_pct(val: Any, decimals: int = 2) -> Any:
    """Round percentage or non-money average to 2 decimal places (half-up) per Rulebook §9."""
    if isinstance(val, pd.Series):
        return val.map(lambda x: round_pct(x, decimals) if pd.notna(x) else x)
    q = Decimal("1." + ("0" * decimals)) if decimals > 0 else Decimal("1")
    v = float(val) if isinstance(val, np.floating) else val
    return float(Decimal(str(v)).quantize(q, rounding=ROUND_HALF_UP))


def parse_money_scalar(val: Any) -> Any:
    """Parse messy Vietnamese money cell into float (or Series if given a Series/list).

    Handles: 198000, '8,000.0000', '84,000', '16.000đ', '1.032.648.800đ', '-10.000đ',
             '90k', '15379k', '11,067tr', '1,01tr', '50tr', '5tr520', '1tr5'.
    """
    if _is_vector(val):
        return to_money(val)
    if val is None or isinstance(val, (bool, np.bool_)):
        return float("nan")
    if isinstance(val, (int, float, np.integer, np.floating)):
        fval = float(val)
        return float("nan") if math.isnan(fval) else fval
    if isinstance(val, Decimal):
        return float(val)

    s = unicodedata.normalize("NFKC", str(val)).strip().replace("−", "-")
    if not s or s.lower() in ("nan", "none", "null", "-", "—", "–"):
        return float("nan")

    s = _CURRENCY_RE.sub("", s).strip()
    if s.startswith("(") and s.endswith(")"):
        s = "-" + _CURRENCY_RE.sub("", s[1:-1].strip())
    s_nospace = re.sub(r"\s+", "", s)

    # Compound: '5tr520' -> 5_520_000, '1tr5' -> 1_500_000
    m = _COMPOUND_TR_RE.match(s_nospace)
    if m:
        head = int(m.group(1))
        sign = -1 if m.group(1).startswith("-") else 1
        tail_digits = m.group(2)[:6].ljust(6, "0")
        return float(head * 1_000_000 + sign * int(tail_digits))

    m = _COMPOUND_K_RE.match(s_nospace)
    if m:
        head = int(m.group(1))
        sign = -1 if m.group(1).startswith("-") else 1
        tail_digits = m.group(2)[:3].ljust(3, "0")
        return float(head * 1_000 + sign * int(tail_digits))

    # Multiplier suffix: '11,067tr', '1,01tr', '50tr'
    m = _UNIT_TR_RE.match(s_nospace)
    if m:
        num_str = m.group(1).replace(",", ".")
        return float(Decimal(num_str) * Decimal(1_000_000))

    m = _UNIT_K_RE.match(s_nospace)
    if m:
        num_str = m.group(1).replace(",", ".")
        return float(Decimal(num_str) * Decimal(1_000))

    # Both ',' and '.' present
    if "," in s_nospace and "." in s_nospace:
        if s_nospace.rfind(".") > s_nospace.rfind(","):
            clean = s_nospace.replace(",", "")
        else:
            clean = s_nospace.replace(".", "").replace(",", ".")
        try:
            return float(clean)
        except ValueError:
            return float("nan")

    if _DOT_THOUSANDS_RE.match(s_nospace):
        return float(s_nospace.replace(".", ""))

    if _COMMA_THOUSANDS_RE.match(s_nospace):
        return float(s_nospace.replace(",", ""))

    if "," in s_nospace and s_nospace.count(",") == 1:
        try:
            return float(s_nospace.replace(",", "."))
        except ValueError:
            return float("nan")

    try:
        return float(s_nospace)
    except ValueError:
        return float("nan")


def to_money(series: Any) -> Any:
    """Polymorphic conversion of a pandas Series OR scalar to numeric VND value(s)."""
    if not _is_vector(series):
        return parse_money_scalar(series)
    s = series if isinstance(series, pd.Series) else pd.Series(series)
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce")
    return s.map(parse_money_scalar)


def parse_qty_scalar(val: Any) -> Any:
    """Parse quantity cell such as 3, '1 lon', '2 cái', '1,5 kg' into float (or Series if vector)."""
    if _is_vector(val):
        return to_qty(val)
    if val is None or isinstance(val, (bool, np.bool_)):
        return float("nan")
    if isinstance(val, (int, float, np.integer, np.floating)):
        fval = float(val)
        return float("nan") if math.isnan(fval) else fval
    s = str(val).strip()
    if not s:
        return float("nan")
    if _COMMA_THOUSANDS_RE.match(s):
        return float(s.replace(",", ""))
    if _DOT_THOUSANDS_RE.match(s):
        return float(s.replace(".", ""))
    m = _LEADING_NUM_RE.match(s)
    if not m:
        return float("nan")
    token = m.group(1)
    if _COMMA_THOUSANDS_RE.match(token):
        return float(token.replace(",", ""))
    return float(token.replace(",", "."))


def to_qty(series: Any) -> Any:
    """Polymorphic conversion of a pandas Series OR scalar to numeric quantity."""
    if not _is_vector(series):
        return parse_qty_scalar(series)
    s = series if isinstance(series, pd.Series) else pd.Series(series)
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce")
    return s.map(parse_qty_scalar)


def parse_datetime_scalar(val: Any, default_year: int | None = None) -> Any:
    """Parse messy Vietnamese date/datetime (including Excel serial integers & yearless dates)."""
    if _is_vector(val):
        return to_datetime(val, default_year=default_year)
    if val is None or isinstance(val, (bool, np.bool_)) or (isinstance(val, (float, np.floating)) and math.isnan(float(val))):
        return pd.NaT
    if isinstance(val, pd.Timestamp):
        return val
    if isinstance(val, dt.datetime):
        return pd.Timestamp(val)
    if isinstance(val, dt.date):
        return pd.Timestamp(val)
    if isinstance(val, (int, float, np.integer, np.floating)):
        fval = float(val)
        if 30000 <= fval <= 60000:
            return pd.Timestamp(_EXCEL_EPOCH + dt.timedelta(days=fval))
        return pd.NaT

    s = unicodedata.normalize("NFC", str(val)).strip()
    if not s or s.lower() in ("nan", "none", "nat", "-"):
        return pd.NaT

    if s.isdigit() and 30000 <= int(s) <= 60000:
        return pd.Timestamp(_EXCEL_EPOCH + dt.timedelta(days=int(s)))

    m = _ISO_DT_RE.match(s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh, mm, ss = int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0)
        try:
            return pd.Timestamp(dt.datetime(y, mo, d, hh, mm, ss))
        except ValueError:
            return pd.NaT

    m = _DMY_DT_RE.match(s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hh, mm, ss = int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0)
        try:
            return pd.Timestamp(dt.datetime(y, mo, d, hh, mm, ss))
        except ValueError:
            return pd.NaT

    m = _VN_THG_Y_RE.match(s)
    if m:
        d, mo = int(m.group(1)), int(m.group(2))
        y = int(m.group(3)) if m.group(3) else default_year
        if y:
            try:
                return pd.Timestamp(dt.date(y, mo, d))
            except ValueError:
                return pd.NaT
        return pd.NaT

    m = _DM_NO_YEAR_RE.match(s)
    if m and default_year is not None:
        d, mo = int(m.group(1)), int(m.group(2))
        try:
            return pd.Timestamp(dt.date(default_year, mo, d))
        except ValueError:
            return pd.NaT

    try:
        return pd.to_datetime(s, dayfirst=True)
    except Exception:
        return pd.NaT


def to_datetime(series: Any, default_year: int | None = None) -> Any:
    """Polymorphic conversion of a pandas Series OR scalar string/int/date to Timestamp / datetime64 Series."""
    if not _is_vector(series):
        return parse_datetime_scalar(series, default_year=default_year)
    s = series if isinstance(series, pd.Series) else pd.Series(series)
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    return pd.to_datetime(s.map(lambda v: parse_datetime_scalar(v, default_year=default_year)), errors="coerce")


def to_date_str(series: Any, default_year: int | None = None) -> Any:
    """Polymorphic conversion of a pandas Series OR scalar date into 'YYYY-MM-DD' string(s)."""
    if not _is_vector(series):
        ts = parse_datetime_scalar(series, default_year=default_year)
        if ts is pd.NaT or pd.isna(ts):
            return None
        return ts.strftime("%Y-%m-%d")
    ts_s = to_datetime(series, default_year=default_year)
    return ts_s.dt.strftime("%Y-%m-%d").where(ts_s.notna(), None)


_SUMMARY_PATTERNS = (
    "cộng ngày", "cong ngay", "tổng ngày", "tong ngay",
    "cộng tháng", "cong thang", "tổng tháng", "tong thang",
    "cộng tuần", "cong tuan", "tổng tuần", "tong tuan",
    "cộng năm", "cong nam", "tổng năm", "tong nam",
    "tổng cộng", "tong cong", "tổng kỳ", "tong ky",
    "tổng đơn", "tong don", "tổng chung", "tong chung",
    "tổng tiền", "tong tien", "tổng giá trị", "tong gia tri",
    "subtotal", "grand total", "total",
    "ghi chú:", "lưu ý:",
)
_SUMMARY_STARTS = (
    "tổng cộng", "tong cong", "cộng ngày", "cong ngay",
    "tổng ngày", "tong ngay", "tổng tháng", "tong thang",
    "tổng tuần", "tong tuan", "tổng kỳ", "tong ky",
    "ghi chú:", "lưu ý:", "subtotal", "grand total",
)
_SUMMARY_EXACT = {
    "tổng", "tong", "cộng", "cong", "total", "subtotal", "grand total", "tổng số", "tong so",
}


def is_summary_or_note_row(row_values: list[Any] | tuple[Any, ...]) -> bool:
    """Detect interspersed report subtotal/footer/note rows like 'Cộng ngày ...', 'Tổng ngày ...', 'Tong cong'."""
    non_empty = [str(v).strip() for v in row_values if v is not None and not (isinstance(v, float) and math.isnan(v)) and str(v).strip()]
    if not non_empty:
        return True
    joined_lower = " | ".join(non_empty).lower()
    if len(non_empty) <= 4:
        for pat in _SUMMARY_PATTERNS:
            if pat in joined_lower:
                return True
        if any(cell.lower() in _SUMMARY_EXACT for cell in non_empty):
            return True
    first = non_empty[0].lower()
    if any(first.startswith(prefix) for prefix in _SUMMARY_STARTS):
        return True
    return False
