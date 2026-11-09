"""Validated, deterministic DataMate queries over a profiler-backed DuckDB store.

The model selects table/column names and parameters. It never supplies SQL.
"""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
from rapidfuzz import fuzz

from src.data.as_of import lot_inventory_as_of, phone_debt_as_of
from src.data.data_store import BusinessStore
from src.data.dm_helpers import parse_datetime_scalar, to_datetime, to_money, to_qty
from src.domain.period_tools import resolve_period
from src.domain.sanitizer import round_half_up


class ToolPlanError(ValueError):
    """The requested operation is unsupported or unsafe to answer with this tool."""


_METRICS = {"count_rows", "count_distinct", "sum", "avg", "min", "max", "sum_product", "sum_difference"}
_FILTERS = {"eq", "neq", "in", "not_in", "nin", "contains", "not_contains", "gt", "gte", "lt", "lte", "is_null", "not_null", "shift", "between"}





def _norm_ws_scalar(value: Any) -> str:
    """Collapse internal whitespace and casefold while preserving Vietnamese diacritics."""
    if pd.isna(value):
        return ""
    s = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(value)).strip())
    return s.casefold()


def _fold_text_scalar(value: Any) -> str:
    """Collapse whitespace, casefold, and strip Vietnamese diacritics (Rulebook §3 & §8)."""
    if pd.isna(value):
        return ""
    s = re.sub(r"\s+", " ", str(value).strip()).casefold()
    decomposed = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn").replace("đ", "d")


def _require_column(df: pd.DataFrame, name: Any) -> str:
    if not isinstance(name, str):
        raise ToolPlanError(f"Column name must be a string, got {name!r}")
    cleaned = name.strip().strip("'\"")
    if cleaned in df.columns:
        return cleaned
    # Lowercase & whitespace-normalized match
    col_map = {_norm_ws_scalar(c): c for c in df.columns}
    norm_name = _norm_ws_scalar(cleaned)
    if norm_name in col_map:
        return col_map[norm_name]
    # Diacritic-folded & separator-tolerant match (e.g. 'Ngay thang' -> 'Ngày tháng', 'Ket qua' -> 'Kết quả')
    folded_map = {_fold_text_scalar(c).replace("_", " "): c for c in df.columns}
    folded_name = _fold_text_scalar(cleaned).replace("_", " ")
    if folded_name in folded_map:
        return folded_map[folded_name]
    aliases = df.attrs.get("column_aliases", {})
    alias = aliases.get(cleaned)
    if alias in df.columns:
        return alias
    raise ToolPlanError(f"Column {name!r} is not present. Available: {list(df.columns)}")


def _plain(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if pd.isna(value):
        return None
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        return int(value)
    return value


def _numeric(series: pd.Series, kind: str) -> pd.Series:
    if kind not in {"money", "qty", "plain"}:
        raise ToolPlanError("number_kind must be money, qty, or plain")
    if kind == "money":
        return pd.to_numeric(to_money(series), errors="coerce")
    if kind == "qty":
        return pd.to_numeric(to_qty(series), errors="coerce")
    return pd.to_numeric(series, errors="coerce")





def _norm_ws_series(series: pd.Series) -> pd.Series:
    s_str = series.astype("string")
    uniq = s_str.dropna().unique()
    mapping = {val: _norm_ws_scalar(val) for val in uniq}
    return s_str.map(mapping)


def _fold_series(series: pd.Series) -> pd.Series:
    s_str = series.astype("string")
    uniq = s_str.dropna().unique()
    mapping = {val: _fold_text_scalar(val) for val in uniq}
    return s_str.map(mapping)


def _pick_canonical_label(series: pd.Series) -> Any:
    """Choose the best display spelling from a group of folded variants (Rulebook §3 & §8).

    Prefers variants with Vietnamese diacritics, then highest frequency, then mixed case over ALL CAPS.
    """
    cleaned = series.dropna().map(lambda x: re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(x)).strip()))
    cleaned = cleaned[cleaned != ""]
    if cleaned.empty:
        return None
    counts = cleaned.value_counts()

    def _label_sort_key(item: tuple[str, int]) -> tuple[int, int, int, int, str]:
        label, count = item
        has_diacritics = 1 if _norm_ws_scalar(label) != _fold_text_scalar(label) else 0
        not_all_caps = 1 if not label.isupper() else 0
        upper_count = sum(1 for ch in label if ch.isupper())
        return (-has_diacritics, -int(count), -not_all_caps, upper_count, label)

    return min(counts.items(), key=_label_sort_key)[0]


_SUBTOTAL_PREFIXES = (
    "tổng ngày", "tong ngay", "cộng ngày", "cong ngay",
    "tổng tháng", "tong thang", "cộng tháng", "cong thang",
    "tổng tuần", "tong tuan", "cộng tuần", "cong tuan",
    "tổng năm", "tong nam", "cộng năm", "cong nam",
    "tổng cộng", "tong cong", "tổng kỳ", "tong ky",
    "tổng đơn", "tong don", "tổng chung", "tong chung",
    "tổng tiền", "tong tien", "tổng giá trị", "tong gia tri",
    "subtotal", "grand total", "ghi chú:", "lưu ý:",
)
_SUBTOTAL_EXACT = {
    "tổng", "tong", "cộng", "cong", "total", "subtotal", "grand total", "tổng số", "tong so",
}
_INTERNAL_META_COLS = {"__dm_row__", "__dm_table__", "__source_file__", "__sheet__", "__sheet_year__"}
_QTY_COL_CANDIDATES = (
    "so_luong", "số lượng", "số lượng sản phẩm", "số lượng hàng",
    "so luong", "so luong san pham", "so luong hang", "sl", "sl bán", "sl ban",
)
_ORDER_ID_COL_CANDIDATES = (
    "mã đơn hàng", "ma don hang", "mã hóa đơn", "ma hoa don",
    "mã đơn", "ma don", "mã chứng từ", "ma chung tu",
    "mã bill", "ma bill", "số hđ", "so hd", "order_id",
)
_STATUS_COL_CANDIDATES = (
    "status", "trạng thái", "trạng thái đơn hàng", "trạng thái xử lý",
    "tình trạng", "tình trạng đơn", "kết quả", "xử lý",
)
_TIME_COL_CANDIDATES = (
    "giờ", "gio", "thời gian tạo", "thoi gian tao", "giờ tạo", "gio tao",
    "giờ bán", "gio ban", "thời gian", "thoi gian", "ngày giờ", "ngay gio",
)
_WALKIN_CUSTOMER_FOLDED = {
    "khach le", "kl", "vang lai", "le", "khach vang lai", "khach mua le", "walk-in", "walk in",
}
_SERVICE_FEE_FOLDED = {"phi phuc vu", "phiphucvu"}
_CANCEL_PATTERNS = r"hủy|huỷ|cancel|không giao được|khong giao duoc"
_RETURN_PATTERNS = r"trả|hoàn\s*(?:hàng|trả|tiền|đơn|lại)|đổi|return|refund"


def _strip_subtotal_rows(frame: pd.DataFrame, group_key: str | None = None) -> pd.DataFrame:
    """Immediately strip interspersed subtotal/summary/footer rows upon loading a table."""
    if frame.empty:
        return frame
    data_cols = [c for c in frame.columns if c not in _INTERNAL_META_COLS]
    if not data_cols:
        return frame

    # A row is a candidate for subtotal check if it has <= 4 non-null data cells OR its group_key is missing.
    non_null_counts = frame[data_cols].notna().sum(axis=1)
    candidate_mask = non_null_counts <= 4
    if group_key and group_key in frame.columns:
        gk_series = frame[group_key].astype(str).str.strip()
        is_gk_missing = (
            frame[group_key].isna()
            | (gk_series == "")
            | gk_series.str.lower().isin({"nan", "none", "<na>"})
        )
        candidate_mask = candidate_mask | is_gk_missing

    if not candidate_mask.any():
        return frame

    sub_df = frame.loc[candidate_mask, data_cols]
    is_sub = pd.Series(False, index=sub_df.index)
    for col in data_cols:
        s_str = sub_df[col].astype(str).str.strip().str.lower()
        is_sub |= s_str.str.startswith(_SUBTOTAL_PREFIXES) | s_str.isin(_SUBTOTAL_EXACT)

    if not is_sub.any():
        return frame

    drop_indices = is_sub[is_sub].index
    return frame.drop(index=drop_indices).copy()


def _filters_request_negative_qty(filters: Any, qty_col: str) -> bool:
    if not isinstance(filters, list):
        return False
    for item in filters:
        if isinstance(item, dict) and item.get("column") == qty_col and item.get("op") in {"lt", "lte"}:
            try:
                if float(item.get("value", 0)) <= 0:
                    return True
            except (TypeError, ValueError):
                pass
    return False


def _global_negative_return_orders(
    store: BusinessStore | None,
    catalog: dict[str, dict[str, Any]] | None,
    oid_col: str,
    qty_col: str,
) -> set[Any]:
    """Find all order IDs across sibling/combined sheets that have negative quantity return rows."""
    if store is None or not catalog:
        return set()
    cache_attr = "_dm_neg_orders_cache"
    neg_cache: dict[tuple[str, str], set[Any]] = getattr(store, cache_attr, {})
    cache_key = (oid_col, qty_col)
    if cache_key in neg_cache:
        return neg_cache[cache_key]

    neg_oids: set[Any] = set()
    # Prefer COMBINED tables first; if none match, check individual tables with both columns
    combined_keys = [
        k for k, v in catalog.items()
        if k.startswith("COMBINED") and oid_col in v.get("columns", []) and qty_col in v.get("columns", [])
    ]
    target_keys = combined_keys or [
        k for k, v in catalog.items()
        if not k.startswith("COMBINED") and oid_col in v.get("columns", []) and qty_col in v.get("columns", [])
    ]
    if len(target_keys) > 1 or combined_keys:
        for tkey in target_keys:
            try:
                tdf = store.read_table(tkey, catalog)
                q_vals = _numeric(tdf[qty_col], "qty")
                n_mask = (q_vals < 0).fillna(False)
                if n_mask.any():
                    s_oids = tdf.loc[n_mask, oid_col].dropna().astype(str).str.strip()
                    neg_oids.update(s_oids[s_oids != ""].unique())
            except Exception:
                continue
    neg_cache[cache_key] = neg_oids
    setattr(store, cache_attr, neg_cache)
    return neg_oids


def _strip_negative_return_log_rows(
    frame: pd.DataFrame,
    group_key: str | None,
    filters: Any = None,
    store: BusinessStore | None = None,
    catalog: dict[str, dict[str, Any]] | None = None,
) -> pd.DataFrame:
    """Handle negative-quantity return log lines (e.g. biz_105, biz_117) per Rulebook §1 & §8.

    When returns are logged as separate rows with negative quantity under the same order ID:
    1. Propagate return status to the order's positive sale rows (including cross-sheet returns).
    2. Strip the negative-quantity return log rows so cross-month/later-day return events
       are not miscounted as new order placements or summed into revenue/quantities.
    """
    if frame.empty:
        return frame
    oid_col = group_key if (group_key and group_key in frame.columns) else None
    if not oid_col:
        found_oid = [c for c in frame.columns if c.strip().lower() in _ORDER_ID_COL_CANDIDATES]
        if found_oid:
            oid_col = found_oid[0]
    if not oid_col:
        return frame

    qty_cols = [c for c in frame.columns if c.strip().lower() in _QTY_COL_CANDIDATES]
    if not qty_cols:
        return frame
    qty_col = qty_cols[0]
    if _filters_request_negative_qty(filters, qty_col):
        return frame

    qty_vals = _numeric(frame[qty_col], "qty")
    neg_mask = (qty_vals < 0).fillna(False)
    local_neg_orders = set(frame.loc[neg_mask, oid_col].dropna().astype(str).str.strip().unique()) if neg_mask.any() else set()
    global_neg_orders = _global_negative_return_orders(store, catalog, oid_col, qty_col)
    neg_orders = local_neg_orders | global_neg_orders

    if not neg_mask.any() and not neg_orders:
        return frame

    status_cols = [c for c in frame.columns if c.strip().lower() in _STATUS_COL_CANDIDATES]
    if status_cols and neg_orders:
        st_col = status_cols[0]
        in_neg_order = frame[oid_col].astype(str).str.strip().isin(neg_orders)
        st_lower = frame[st_col].astype(str).str.strip().str.casefold()
        already_flagged = st_lower.str.contains(f"{_CANCEL_PATTERNS}|{_RETURN_PATTERNS}", regex=True, na=False)
        needs_flag = in_neg_order & ~already_flagged
        if needs_flag.any():
            frame = frame.copy()
            frame.loc[needs_flag, st_col] = "Trả hàng"

    if neg_mask.any():
        return frame.loc[~neg_mask].copy()
    return frame


def _load_tables(store: BusinessStore, args: dict[str, Any]) -> pd.DataFrame:
    catalog = store.catalog()
    names = args.get("tables")
    if isinstance(names, str):
        names = [names]
    if not isinstance(names, list) or not names or len(names) > 80 or not all(isinstance(x, str) for x in names):
        raise ToolPlanError("tables must be a nonempty list of exact table names")
    if len(set(names)) != len(names):
        raise ToolPlanError("Duplicate table names in plan")

    prep = args.get("prep") or {}
    if not isinstance(prep, dict):
        raise ToolPlanError("prep must be an object")
    ffill = prep.get("ffill") or []
    group_key = prep.get("ffill_group_by")
    if not isinstance(ffill, list) or not all(isinstance(x, str) for x in ffill):
        raise ToolPlanError("prep.ffill must be a list of columns")
    if ffill and not group_key:
        raise ToolPlanError("prep.ffill_group_by is required to prevent values crossing records")

    parts: list[pd.DataFrame] = []
    for name in names:
        frame = store.read_table(name, catalog)
        if "Mã dòng chuẩn" in frame or name == "DonHang_Chuan":
            frame["__dm_table__"] = name
            parts.append(frame)
            continue
        source_cols = [col for col in ("__source_file__", "__sheet__") if col in frame.columns]
        if group_key:
            real_gk = _require_column(frame, group_key)
            frame = _strip_subtotal_rows(frame, group_key=real_gk)
            frame[real_gk] = frame[real_gk].replace(r"^\s*$", pd.NA, regex=True)
            frame[real_gk] = (
                frame.groupby(source_cols, sort=False, dropna=False)[real_gk].ffill()
                if source_cols else frame[real_gk].ffill()
            )
            eff_gk = real_gk
        else:
            frame = _strip_subtotal_rows(frame, group_key=None)
            eff_gk = None

        for raw_col in ffill:
            col = _require_column(frame, raw_col)
            if eff_gk and col != eff_gk:
                frame[col] = frame.groupby(source_cols + [eff_gk], sort=False, dropna=False)[col].ffill()
        if not prep.get("keep_negative_return_rows"):
            frame = _strip_negative_return_log_rows(
                frame, group_key=eff_gk, filters=args.get("filters"), store=store, catalog=catalog
            )
        frame["__dm_table__"] = name
        parts.append(frame)
    df = pd.concat(parts, ignore_index=True, sort=False)
    # An alias can be used across a union only if it has the same meaning in every part.
    shared_aliases = {
        alias: canonical for alias, canonical in parts[0].attrs.get("column_aliases", {}).items()
        if all(alias not in part and part.attrs.get("column_aliases", {}).get(alias) == canonical for part in parts)
    }
    df.attrs["column_aliases"] = shared_aliases

    if prep.get("dedupe_exact") and "Mã dòng chuẩn" not in df and names != ["DonHang_Chuan"]:
        eff_gk = group_key
        if not eff_gk:
            found_oid = [c for c in df.columns if c.strip().lower() in _ORDER_ID_COL_CANDIDATES]
            if found_oid:
                eff_gk = found_oid[0]
        if not eff_gk:
            raise ToolPlanError("dedupe_exact requires a record/order key")
        data_cols = [c for c in df.columns if c not in _INTERNAL_META_COLS]
        df = df.drop_duplicates(subset=data_cols, keep="first")

    joins = args.get("join") or []
    if isinstance(joins, dict):
        joins = [joins]
    if not isinstance(joins, list) or len(joins) > 3:
        raise ToolPlanError("join must be an object or a list of at most 3 joins")
    for join_index, join in enumerate(joins):
        if not isinstance(join, dict):
            raise ToolPlanError("Each join must be an object")
        right_name = join.get("table")
        right = store.read_table(right_name, catalog)
        left_on = _require_column(df, join.get("left_on"))
        right_on = _require_column(right, join.get("right_on"))
        right_cols = join.get("columns") or []
        if (not isinstance(right_cols, list) or len(right_cols) > 15
                or not all(isinstance(c, str) for c in right_cols)
                or len(set(right_cols)) != len(right_cols)):
            raise ToolPlanError("join.columns must contain at most 15 columns")
        resolved = {col: _require_column(right, col) for col in right_cols}
        right = right[list(dict.fromkeys([right_on, *resolved.values()]))].copy()
        right = right.drop_duplicates()
        if right[right_on].duplicated().any():
            raise ToolPlanError("Join key is not unique in the lookup table; would multiply rows")
        output_cols = [f"dim__{c}" for c in right_cols]
        if set(output_cols).intersection(df.columns):
            raise ToolPlanError("Join output column already exists; repeated dimensions need distinct columns")
        key_name = f"__dm_join_key_{join_index}__"
        lookup = pd.DataFrame({key_name: right[right_on], **{f"dim__{col}": right[actual] for col, actual in resolved.items()}})
        df = df.merge(lookup, how="left", left_on=left_on, right_on=key_name, validate="many_to_one")
        df = df.drop(columns=[key_name])
        df.attrs["column_aliases"] = shared_aliases
    return df


def _extract_hour_scalar(val: Any) -> float:
    """Extract hour (0..23) from timestamp, time object, Excel time fraction, or time string."""
    if pd.isna(val):
        return float("nan")
    if isinstance(val, (pd.Timestamp, datetime)):
        return float(val.hour)
    if hasattr(val, "hour"):
        return float(val.hour)
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        fval = float(val)
        if 0.0 <= fval < 1.0:
            return float(int((fval * 24.0) + 1e-9) % 24)
        if fval >= 20000:
            frac = fval - math.floor(fval)
            if frac > 1e-6:
                return float(int((frac * 24.0) + 1e-9) % 24)
            return float("nan")
    s = str(val).strip()
    if not s:
        return float("nan")
    m_time = re.search(r"(?:^|\s|T)(\d{1,2})\s*[:hH]\s*(\d{2})(?:\s*[:mM]\s*(\d{2}))?", s)
    if m_time:
        hr = int(m_time.group(1))
        if 0 <= hr <= 23:
            return float(hr)
    dt = parse_datetime_scalar(s)
    if pd.notna(dt):
        return float(dt.hour)
    return float("nan")


def _extract_hour_series(series: pd.Series) -> pd.Series:
    uniq = series.dropna().unique()
    mapping = {val: _extract_hour_scalar(val) for val in uniq}
    return pd.to_numeric(series.map(mapping), errors="coerce")


def _resolve_shift_bounds(kind_or_spec: Any) -> tuple[int, int, str]:
    """Return (from_hour_inclusive, to_hour_inclusive, canonical_kind) per Rulebook §2."""
    if isinstance(kind_or_spec, dict):
        if "from_hour" in kind_or_spec and "to_hour" in kind_or_spec:
            fh = int(kind_or_spec["from_hour"])
            th = int(kind_or_spec["to_hour"])
            return fh, th, f"{fh:02d}-{th:02d}"
        kind_raw = str(kind_or_spec.get("kind") or kind_or_spec.get("value") or "").strip()
    else:
        kind_raw = str(kind_or_spec or "").strip()
    k_fold = _fold_text_scalar(kind_raw)
    if k_fold in {"morning", "ca sang", "casang", "sang", "am"}:
        return 6, 13, "morning"
    if k_fold in {"afternoon", "ca chieu", "cachieu", "chieu", "pm", "evening"}:
        return 14, 21, "afternoon"
    raise ToolPlanError(f"Unsupported shift kind {kind_raw!r}; expected 'morning' (06:00-13:59) or 'afternoon' (14:00-21:59)")


def _apply_shift(df: pd.DataFrame, shift: Any) -> tuple[pd.DataFrame, dict[str, Any]]:
    if not shift:
        return df, {}
    if isinstance(shift, str):
        shift = {"kind": shift}
    if not isinstance(shift, dict):
        raise ToolPlanError("shift must be an object or shift name ('morning'|'afternoon')")
    col = shift.get("column")
    if not col:
        found_tc = [c for c in df.columns if c.strip().lower() in _TIME_COL_CANDIDATES]
        if not found_tc:
            raise ToolPlanError(f"shift.column is required; available columns: {list(df.columns)}")
        col = found_tc[0]
    else:
        _require_column(df, col)
    from_hr, to_hr, shift_name = _resolve_shift_bounds(shift)
    hours = _extract_hour_series(df[col])
    mask = (hours >= from_hr) & (hours <= to_hr)
    ev = {
        "shift": {"column": col, "kind": shift_name, "from_hour": from_hr, "to_hour": to_hr},
        "rows_in_shift": int(mask.fillna(False).sum()),
    }
    return df.loc[mask.fillna(False)], ev


def _apply_filters(df: pd.DataFrame, filters: Any) -> pd.DataFrame:
    if filters is None:
        return df
    if not isinstance(filters, list) or len(filters) > 20:
        raise ToolPlanError("filters must be a list of at most 20 conditions")
    for item in filters:
        if not isinstance(item, dict):
            raise ToolPlanError("Each filter must be an object")
        col = _require_column(df, item.get("column"))
        op = item.get("op")
        if op not in _FILTERS:
            raise ToolPlanError(f"Unsupported filter operator {op!r}")
        s = df[col]
        value = item.get("value")
        if op == "shift":
            df, _ = _apply_shift(df, {"column": col, "kind": value})
            continue
        if op in {"is_null", "not_null"}:
            mask = s.isna() if op == "is_null" else s.notna()
        elif op in {"in", "not_in", "nin"}:
            if not isinstance(value, list) or len(value) > 100:
                raise ToolPlanError(f"{op} filter needs a list of at most 100 values")
            use_exact_accents = bool(item.get("exact_accents", False))
            norm_s = _norm_ws_series(s) if use_exact_accents else _fold_series(s)
            norm_fn = _norm_ws_scalar if use_exact_accents else _fold_text_scalar
            mask = norm_s.isin([norm_fn(x) for x in value])
            if op in {"not_in", "nin"}:
                mask = ~mask
        elif op in {"eq", "neq", "contains", "not_contains"}:
            is_date_col = any(k in str(col).lower() for k in ("ngày", "ngay", "date", "time", "thời gian", "thoi gian"))
            date_handled = False
            if is_date_col and isinstance(value, str):
                v_clean = value.strip()
                m_day_iso = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$", v_clean)
                m_day_vn = re.match(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})$", v_clean)
                m_mo_iso = re.match(r"^(\d{4})[-/](\d{1,2})$", v_clean)
                m_mo_vn = re.match(r"^(\d{1,2})[-/](\d{4})$", v_clean)
                if m_day_iso or m_day_vn:
                    try:
                        d_s = to_datetime(s)
                        if m_day_iso:
                            y, m_val, d = int(m_day_iso.group(1)), int(m_day_iso.group(2)), int(m_day_iso.group(3))
                        else:
                            d, m_val, y = int(m_day_vn.group(1)), int(m_day_vn.group(2)), int(m_day_vn.group(3))
                        target_date = datetime(y, m_val, d).date()
                        mask = d_s.dt.date == target_date
                        if op in {"neq", "not_contains"}:
                            mask = ~mask
                        date_handled = True
                    except Exception:
                        pass
                elif m_mo_iso or m_mo_vn:
                    try:
                        d_s = to_datetime(s)
                        if m_mo_iso:
                            y, m_val = int(m_mo_iso.group(1)), int(m_mo_iso.group(2))
                        else:
                            m_val, y = int(m_mo_vn.group(1)), int(m_mo_vn.group(2))
                        mask = (d_s.dt.year == y) & (d_s.dt.month == m_val)
                        if op in {"neq", "not_contains"}:
                            mask = ~mask
                        date_handled = True
                    except Exception:
                        pass
            if not date_handled:
                use_exact_accents = bool(item.get("exact_accents", False))
                norm_s = _norm_ws_series(s) if use_exact_accents else _fold_series(s)
                norm_fn = _norm_ws_scalar if use_exact_accents else _fold_text_scalar
                if op in {"contains", "not_contains"}:
                    mask = norm_s.str.contains(norm_fn(value), regex=False, na=False)
                    if op == "not_contains":
                        mask = ~mask
                else:
                    mask = norm_s == norm_fn(value)
                    if op == "neq":
                        mask = ~mask
        elif op == "between":
            if not isinstance(value, (list, tuple)) or len(value) != 2:
                raise ToolPlanError("between filter requires a list/tuple of [low, high]")
            low_val, high_val = value[0], value[1]
            is_date_col = any(k in str(col).lower() for k in ("ngày", "ngay", "date", "time", "thời gian", "thoi gian"))
            is_date_val = any(isinstance(v, (datetime, pd.Timestamp)) or (isinstance(v, str) and bool(re.search(r"^\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?$", str(v).strip()))) for v in (low_val, high_val))
            if is_date_col or is_date_val:
                try:
                    d_s = to_datetime(s)
                    d_low = pd.to_datetime(low_val)
                    d_high = pd.to_datetime(high_val)
                    mask = (d_s >= d_low) & (d_s <= d_high)
                    df = df.loc[mask.fillna(False)]
                    continue
                except Exception:
                    pass
            numeric = _numeric(s, item.get("number_kind", "plain"))
            try:
                t_low = float(low_val)
                t_high = float(high_val)
                mask = (numeric >= t_low) & (numeric <= t_high)
            except Exception as exc:
                raise ToolPlanError(f"between values {value!r} must be numbers or valid dates") from exc
            df = df.loc[mask.fillna(False)]
            continue
        else:
            # Support date comparisons if column is a date or value is formatted as a date
            is_date_col = any(k in str(col).lower() for k in ("ngày", "ngay", "date", "time", "thời gian", "thoi gian"))
            is_date_val = isinstance(value, (datetime, pd.Timestamp)) or (
                isinstance(value, str) and bool(re.search(r"^\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?$", value.strip()))
            )
            if is_date_col or is_date_val:
                try:
                    d_s = to_datetime(s)
                    d_val = pd.to_datetime(value)
                    mask = {"gt": d_s > d_val, "gte": d_s >= d_val, "lt": d_s < d_val, "lte": d_s <= d_val}[op]
                    df = df.loc[mask.fillna(False)]
                    continue
                except Exception:
                    pass

            numeric = _numeric(s, item.get("number_kind", "plain"))
            try:
                threshold = float(value)
            except (TypeError, ValueError):
                try:
                    threshold = float(to_money(pd.Series([value])).iloc[0])
                except Exception as exc:
                    raise ToolPlanError(f"Numeric filter value {value!r} must be a number or valid date") from exc
            mask = {"gt": numeric > threshold, "gte": numeric >= threshold, "lt": numeric < threshold, "lte": numeric <= threshold}[op]
        df = df.loc[mask.fillna(False)]
    return df


def _apply_period(
    df: pd.DataFrame,
    period: Any,
    full_df: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    if not period:
        return df, {}
    if not isinstance(period, dict):
        raise ToolPlanError("period must be an object")
    ref_df = full_df if (full_df is not None and not full_df.empty) else df
    col = _require_column(ref_df, period.get("column") or "Ngày chuẩn")
    if "from" not in period and "to" not in period and "kind" not in period:
        return df, {"period": {"column": col, "unbounded": True}}
    window = resolve_period(period)
    start = pd.Timestamp(window["from"])
    end = pd.Timestamp(window["to"])
    if end < start:
        raise ToolPlanError("period.to precedes period.from")
    default_year = period.get("default_year")
    year_column = "Năm nguồn" if "Năm nguồn" in ref_df else "__sheet_year__"
    if default_year is None and year_column in ref_df.columns:
        parsed = [
            parse_datetime_scalar(value, default_year=int(year) if pd.notna(year) else None)
            for value, year in zip(ref_df[col], ref_df[year_column])
        ]
        all_dates = pd.to_datetime(pd.Series(parsed, index=ref_df.index), errors="coerce")
    else:
        all_dates = to_datetime(ref_df[col], default_year=default_year)
    valid = all_dates.dropna()
    if (valid.dt.year < 2000).any():
        raise ToolPlanError("Yearless dates need period.default_year or source year metadata")
    evidence = {
        "period": {"column": col, "from": start.date().isoformat(), "to": end.date().isoformat()},
        "data_date_min": valid.min().date().isoformat() if len(valid) else None,
        "data_date_max": valid.max().date().isoformat() if len(valid) else None,
        "unparseable_dates": int(all_dates.isna().sum()),
    }
    if valid.empty:
        raise ToolPlanError("No parseable dates in selected date column")
    if valid.max() < start or valid.min() > end:
        evidence["outside_data_range"] = True
    dates = all_dates.loc[df.index]
    mask = dates.dt.normalize().between(start.normalize(), end.normalize(), inclusive="both")
    return df.loc[mask.fillna(False)], evidence


def _metric_series(df: pd.DataFrame, metric: dict[str, Any]) -> pd.Series:
    op = metric.get("op")
    kind = metric.get("number_kind", "money")
    if op in {"sum", "avg", "min", "max"}:
        return _numeric(df[_require_column(df, metric.get("column"))], kind)
    if op in {"sum_product", "sum_difference"}:
        columns = metric.get("columns")
        if not isinstance(columns, list) or len(columns) != 2:
            raise ToolPlanError(f"{op} needs exactly two columns")
        left = _numeric(df[_require_column(df, columns[0])], kind)
        right = _numeric(df[_require_column(df, columns[1])], metric.get("second_number_kind", kind))
        return left * right if op == "sum_product" else left - right
    raise ToolPlanError(f"Metric {op!r} does not produce a numeric series")


def _aggregate(df: pd.DataFrame, metric: dict[str, Any]) -> Any:
    op = metric.get("op")
    if op not in _METRICS:
        raise ToolPlanError(f"Unsupported metric {op!r}")
    if op == "count_rows":
        return len(df)
    if op == "count_distinct":
        return int(df[_require_column(df, metric.get("column"))].nunique(dropna=True))
    values = _metric_series(df, metric).dropna()
    if values.empty:
        raise ToolPlanError("Metric column has no valid numeric values after filtering")
    result = {"sum": values.sum, "avg": values.mean, "min": values.min, "max": values.max,
              "sum_product": values.sum, "sum_difference": values.sum}[op]()
    decimals = metric.get("round_decimals")
    if decimals is not None:
        if not isinstance(decimals, int) or decimals not in {0, 1, 2, 3, 4}:
            raise ToolPlanError("round_decimals must be an integer from 0 to 4")
        return round_half_up(float(result), decimals)
    return _plain(result)


def _base_query(store: BusinessStore, args: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    full_df = _load_tables(store, args)
    initial_rows = len(full_df)
    df = _apply_filters(full_df, args.get("filters"))
    filtered_rows = len(df)
    df, date_evidence = _apply_period(df, args.get("period"), full_df=full_df)
    df, shift_evidence = _apply_shift(df, args.get("shift"))
    evidence = {"source_tables": args["tables"], "loaded_rows": initial_rows, "rows_after_filters": filtered_rows,
                "rows_in_period": len(df), **date_evidence, **shift_evidence}
    source_cols = [
        c for c in ("__dm_table__", "__dm_row__", "Nguồn file", "Nguồn sheet", "Dòng nguồn", "__source_file__", "__sheet__")
        if c in df.columns
    ]
    evidence["sample_source_rows"] = [
        _plain(record) for record in df[source_cols].head(5).to_dict("records")
    ]
    return df, evidence


def _unsupported_metric(store: BusinessStore, args: dict[str, Any]) -> str | None:
    manifest = getattr(store, "schema_manifest", {})
    metric = args.get("metric")
    if not isinstance(metric, dict):
        return None
    columns = metric.get("columns")
    names = columns if isinstance(columns, list) else [metric.get("column")]
    period = args.get("period")
    cutoff = args.get("as_of_date")
    if not cutoff and isinstance(period, dict) and period.get("kind") == "as_of":
        cutoff = resolve_period(period)["to"]
    tables = args.get("tables") or []
    tables = [tables] if isinstance(tables, str) else tables
    if not isinstance(tables, list) or not all(isinstance(table, str) for table in tables):
        tables = []
    table_details = [manifest.get("tables", {}).get(table, {}) for table in tables]
    for name in names:
        if not isinstance(name, str):
            continue
        if name in manifest.get("unavailable", {}):
            return manifest["unavailable"][name]
        if any(name in entry.get("empty_columns", ()) for entry in table_details) and all(
            name not in entry.get("columns", {}) and name not in entry.get("column_aliases", {})
            for entry in table_details
        ):
            return f"Cột {name} không có giá trị trong các bảng đã chọn"
        snapshot = manifest.get("snapshot_dates", {}).get(name)
        if snapshot and cutoff and snapshot != cutoff:
            return f"{name} chỉ có tại ngày {snapshot}"
    return None


def execute_tool(store: BusinessStore, plan: dict[str, Any]) -> dict[str, Any]:
    """Execute one whitelisted plan and return a compact result with provenance."""
    if not isinstance(plan, dict) or not isinstance(plan.get("args"), dict):
        raise ToolPlanError("Plan must contain an args object")
    tool = plan.get("tool")
    args = plan["args"]
    if tool == "lot_inventory_as_of":
        catalog = store.catalog()
        if "LoHang_ChiTiet" not in catalog:
            raise ToolPlanError("lot_inventory_as_of requires normalized lot data")
        pos = "chi_tiet_don_lo" in catalog
        cutoff = date.fromisoformat(args["as_of_date"])
        lots = lot_inventory_as_of(lambda name: store.read_table(name, catalog), cutoff.isoformat(), pos=pos)
        if args.get("sku") is not None:
            lots = lots.loc[lots["MaHangHoa" if pos else "Mã SKU"].eq(str(args["sku"]))]
        if args.get("expiry_days") is not None:
            end = cutoff + timedelta(days=int(args["expiry_days"]))
            lots = lots.loc[lots["Hạn dùng chuẩn"].astype("string").between(cutoff.isoformat(), end.isoformat())]
        if lots["Số lượng tồn quy đổi"].isna().any():
            return {"tool": tool, "value": None, "suggested_type": "unanswerable",
                    "evidence": {"reason": "Thiếu ngày trả hàng để xác định tồn tại mốc hỏi"}}
        lots = lots.loc[lots["Số lượng tồn quy đổi"].gt(0)]
        return {"tool": tool, "value": _plain({
            "lots": len(lots), "quantity": lots["Số lượng tồn quy đổi"].sum(),
            "cost": lots["Tiền vốn lô tồn"].sum() if pos and lots["Tiền vốn lô tồn"].notna().all() else None,
        })}
    if tool == "phone_debt_as_of":
        balances, schedule = phone_debt_as_of(store.read_table, args["as_of_date"])
        if args.get("order_id") is not None:
            key = str(args["order_id"])
            balances = balances.loc[balances["Khóa đơn"].eq(key)]
            schedule = schedule.loc[schedule["Khóa đơn"].eq(key)]
        overdue = schedule.loc[schedule["Quá hạn"]]
        return {"tool": tool, "value": _plain({
            "outstanding": balances["Tiền còn nợ"].sum(),
            "outstanding_orders": len(balances),
            "overdue_periods": len(overdue),
            "overdue_amount": overdue["Tiền kỳ còn thiếu"].sum(),
        })}
    if tool == "resolve_period":
        return {"tool": tool, "value": resolve_period(args)}
    if tool == "catalog":
        return {"tool": tool, "value": {key: {"columns": entry["columns"], "rows": entry["rows"]}
                                       for key, entry in store.catalog().items()}}
    if tool == "values":
        df, evidence = _base_query(store, args)
        col = _require_column(df, args.get("column"))
        counts = df[col].value_counts(dropna=False).head(min(int(args.get("limit", 25)), 50))
        return {"tool": tool, "value": [{"value": _plain(k), "rows": int(v)} for k, v in counts.items()], "evidence": evidence}
    if tool == "resolve_entity":
        df, evidence = _base_query(store, args)
        col = _require_column(df, args.get("column"))
        query = str(args.get("query") or "").strip()
        if not query:
            raise ToolPlanError("resolve_entity.query is required")
        counts = df[col].dropna().astype("string").value_counts()
        if len(counts) > 20_000:
            raise ToolPlanError("Too many distinct entities; add filters first")

        def normalized(value: str) -> str:
            text = unicodedata.normalize("NFD", value.strip().casefold())
            return "".join(ch for ch in text if unicodedata.category(ch) != "Mn").replace("đ", "d")

        needle = normalized(query)
        candidates = [
            {"value": value, "rows": int(count), "score": round(fuzz.WRatio(needle, normalized(value)), 1),
             "normalized_exact": needle == normalized(value)}
            for value, count in counts.items()
        ]
        candidates.sort(key=lambda item: (item["score"], item["rows"]), reverse=True)
        return {"tool": tool, "value": candidates[: min(max(int(args.get("limit", 8)), 1), 20)],
                "evidence": evidence}
    if tool == "lookup":
        df, evidence = _base_query(store, args)
        cols = args.get("columns") or []
        if not isinstance(cols, list) or not cols or len(cols) > 15:
            raise ToolPlanError("lookup.columns must contain 1 to 15 names")
        limit = min(max(int(args.get("limit", 10)), 1), 30)
        selected = pd.DataFrame({col: df[_require_column(df, col)].head(limit) for col in cols})
        records = selected.where(pd.notna(selected), None).to_dict("records")
        return {"tool": tool, "value": _plain(records), "evidence": evidence}
    if tool == "aggregate":
        reason = _unsupported_metric(store, args)
        if reason:
            return {"tool": tool, "value": None, "suggested_type": "unanswerable", "evidence": {"reason": reason}}
        metric = args.get("metric")
        if not isinstance(metric, dict):
            raise ToolPlanError("aggregate.metric must be an object")
        variants = args.get("variants")
        if isinstance(variants, list) and 2 <= len(variants) <= 6:
            parts = []
            for var in variants:
                if not isinstance(var, dict):
                    raise ToolPlanError("Each variant in aggregate.variants must be an object")
                merged = {**args, **var}
                merged.pop("variants", None)
                if "filters" in var:
                    merged["filters"] = (args.get("filters") or []) + (var.get("filters") or [])
                v_df, v_ev = _base_query(store, merged)
                if v_ev.get("outside_data_range"):
                    return {"tool": tool, "value": None, "parts": parts + [{"value": None, "evidence": v_ev}],
                            "suggested_type": "unanswerable"}
                parts.append({"value": _aggregate(v_df, var.get("metric") or metric), "evidence": v_ev})
            return {"tool": tool, "value": [p["value"] for p in parts], "parts": parts}

        df, evidence = _base_query(store, args)
        if evidence.get("outside_data_range"):
            return {"tool": tool, "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
        groups = args.get("group_by") or []
        if not isinstance(groups, list) or len(groups) > 2:
            raise ToolPlanError("group_by supports at most two columns")
        groups = [_require_column(df, col) for col in groups]
        if {"Định danh khách", "Tên khách chuẩn", "Nhóm khách chuẩn"}.intersection(groups) and "Là khách lẻ" in df:
            df = df.loc[df["Là khách lẻ"].eq(0) & df["Định danh khách"].notna()]
        if not groups:
            value = _aggregate(df, metric)
        elif len(groups) == 1 and (
            pd.api.types.is_string_dtype(df[groups[0]].dtype) or pd.api.types.is_object_dtype(df[groups[0]].dtype)
        ):
            gcol = groups[0]
            sub_df = df.copy()
            sub_df["__dm_fold_group__"] = _fold_series(sub_df[gcol])
            rows = []
            for fkey, part in sub_df.groupby("__dm_fold_group__", dropna=False, sort=False):
                disp = _pick_canonical_label(part[gcol]) if pd.notna(fkey) and fkey != "" else None
                rows.append({"group": {gcol: _plain(disp)}, "value": _aggregate(part, metric)})
            rows.sort(key=lambda row: row["value"] if isinstance(row["value"], (int, float)) else str(row["value"]),
                      reverse=args.get("sort", "desc") == "desc")
            value = rows[: min(max(int(args.get("limit", 20)), 1), 100)]
        else:
            rows = []
            for key, part in df.groupby(groups, dropna=False, sort=False):
                keys = key if isinstance(key, tuple) else (key,)
                rows.append({"group": {col: _plain(item) for col, item in zip(groups, keys)},
                             "value": _aggregate(part, metric)})
            rows.sort(key=lambda row: row["value"] if isinstance(row["value"], (int, float)) else str(row["value"]),
                      reverse=args.get("sort", "desc") == "desc")
            value = rows[: min(max(int(args.get("limit", 20)), 1), 100)]
        return {"tool": tool, "value": value, "evidence": evidence}
    if tool == "convert_units":
        df, evidence = _base_query(store, args)
        if evidence.get("outside_data_range"):
            return {"tool": tool, "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
        if df.empty:
            raise ToolPlanError("No rows match the unit-conversion query")
        qty_col = _require_column(df, args.get("quantity_column"))
        factor_col = _require_column(df, args.get("factor_column"))
        quantities = _numeric(df[qty_col], "qty")
        factors = _numeric(df[factor_col], "qty")
        if quantities.isna().any() or factors.isna().any() or (factors <= 0).any():
            raise ToolPlanError("Unit conversion has missing quantities or invalid factors")
        value = round_half_up(float((quantities * factors).sum()), int(args.get("round_decimals", 2)))
        return {"tool": tool, "value": value, "evidence": evidence}
    if tool == "balance":
        terms = args.get("terms")
        if not isinstance(terms, list) or not 2 <= len(terms) <= 5:
            raise ToolPlanError("balance.terms must contain 2 to 5 signed queries")
        parts = []
        total = 0.0
        for term in terms:
            if not isinstance(term, dict) or term.get("sign") not in {1, -1} or not isinstance(term.get("query"), dict):
                raise ToolPlanError("Each balance term needs sign +1/-1 and a query object")
            term_args = term["query"]
            metric = term_args.get("metric")
            if not isinstance(metric, dict):
                raise ToolPlanError("Each balance term needs query.metric")
            df, evidence = _base_query(store, term_args)
            if evidence.get("outside_data_range"):
                raise ToolPlanError("Balance term lies wholly outside its data range")
            amount = _aggregate(df, metric)
            if not isinstance(amount, (int, float)):
                raise ToolPlanError("Balance terms must produce numbers")
            total += term["sign"] * amount
            parts.append({"sign": term["sign"], "value": amount, "evidence": evidence})
        decimals = args.get("round_decimals", 0)
        if not isinstance(decimals, int) or decimals not in {0, 1, 2, 3, 4}:
            raise ToolPlanError("round_decimals must be 0 to 4")
        return {"tool": tool, "value": round_half_up(total, decimals), "parts": parts}
    if tool in {"compare", "ratio"}:
        metric = args.get("metric")
        if not isinstance(metric, dict):
            raise ToolPlanError("metric must be an object")
        variants = args.get("variants")
        if isinstance(variants, list) and len(variants) == 1 and isinstance(variants[0], dict):
            base_var = {}
            for k in ("period", "shift", "filters"):
                if k in args:
                    base_var[k] = args[k]
            variants = [base_var, variants[0]]
        if not isinstance(variants, list) or len(variants) != 2 or not all(isinstance(v, dict) for v in variants):
            raise ToolPlanError("compare/ratio require exactly two variant objects")
        results = []
        for variant in variants:
            merged = {**args, **variant}
            merged.pop("variants", None)
            if "filters" in variant:
                merged["filters"] = (args.get("filters") or []) + (variant.get("filters") or [])
            df, evidence = _base_query(store, merged)
            if evidence.get("outside_data_range"):
                return {"tool": tool, "value": None, "parts": results + [{"value": None, "evidence": evidence}],
                        "suggested_type": "unanswerable"}
            results.append({"value": _aggregate(df, metric), "evidence": evidence})
        left, right = results[0]["value"], results[1]["value"]
        if tool == "ratio":
            if right == 0:
                raise ToolPlanError("Denominator is zero")
            value = round_half_up(left / right * 100, 2)
        else:
            mode = args.get("mode", "difference")
            if mode == "difference":
                value = _plain(left - right)
            elif mode == "percent_change":
                if right == 0:
                    raise ToolPlanError("Baseline is zero")
                value = round_half_up((left - right) / right * 100, 2)
            else:
                raise ToolPlanError("compare.mode must be difference or percent_change")
        return {"tool": tool, "value": value, "parts": results}
    if tool == "rank":
        return _rank(store, args)
    if tool == "debt_flow":
        return _debt_flow(store, args)
    if tool == "revenue_clean":
        return _revenue_clean(store, args)
    raise ToolPlanError(f"Unsupported tool {tool!r}")


def _rank(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    df, evidence = _base_query(store, args)
    if evidence.get("outside_data_range"):
        return {"tool": "rank", "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
    entity_col = _require_column(df, args.get("entity_col"))
    entity_type = args.get("entity_type", "general")
    metric = args.get("metric")
    if not isinstance(metric, dict):
        raise ToolPlanError("rank requires a metric object")

    if entity_type == "customer" and {"Là khách lẻ", "Định danh khách"}.issubset(df.columns):
        df = df.loc[df["Là khách lẻ"].eq(0) & df["Định danh khách"].notna()]
    if entity_type == "item" and "Là mặt hàng" in df:
        df = df.loc[df["Là mặt hàng"].eq(1)]
    df = df[df[entity_col].notna() & (df[entity_col].astype(str).str.strip() != "")]
    if not df.empty:
        ent_folded = _fold_series(df[entity_col])
        if entity_type == "customer":
            df = df[~ent_folded.isin(_WALKIN_CUSTOMER_FOLDED)]
        elif entity_type == "item":
            df = df[~ent_folded.isin(_SERVICE_FEE_FOLDED)]

    if df.empty:
        out_fmt = args.get("output_format", "list")
        cols = args.get("table_columns") or ["entity", "metric"]
        return {"tool": "rank", "value": [] if out_fmt == "list" else {"columns": cols, "rows": []}, "evidence": evidence}

    code_col = args.get("code_col")
    if entity_type == "customer" and "Định danh khách" in df:
        code_col = "Định danh khách"
    rows = []
    if code_col and code_col in df.columns:
        sub_df = df[df[code_col].notna() & (df[code_col].astype(str).str.strip() != "")].copy()
        sub_df["__dm_code_key__"] = sub_df[code_col].astype(str).str.strip()
        for code_val, part in sub_df.groupby("__dm_code_key__", dropna=False, sort=False):
            ent_val = _pick_canonical_label(part[entity_col])
            val = _aggregate(part, metric)
            rows.append({"entity": _plain(ent_val), "code": str(code_val), "value": val})
    else:
        sub_df = df.copy()
        sub_df["__dm_fold_key__"] = _fold_series(sub_df[entity_col])
        for fkey, part in sub_df.groupby("__dm_fold_key__", dropna=False, sort=False):
            if pd.isna(fkey) or fkey == "":
                continue
            ent_val = _pick_canonical_label(part[entity_col])
            val = _aggregate(part, metric)
            tie_code = unicodedata.normalize("NFC", str(ent_val)).casefold()
            rows.append({"entity": _plain(ent_val), "code": tie_code, "value": val})

    desc = args.get("sort", "desc") == "desc"
    def sort_key(row: dict[str, Any]) -> tuple[Any, str]:
        val = row["value"]
        metric_part = -val if desc and isinstance(val, (int, float)) else (val if not desc and isinstance(val, (int, float)) else 0)
        return (metric_part, row["code"])

    rows.sort(key=sort_key)
    k = min(max(int(args.get("k", 5)), 1), 50)
    top_rows = rows[:k]

    output_format = args.get("output_format", "list")
    if output_format == "table":
        cols = args.get("table_columns") or ["entity", "metric"]
        table_rows = [[r["entity"], r["value"]] for r in top_rows]
        res_value = {"columns": cols, "rows": table_rows}
    else:
        res_value = [r["entity"] for r in top_rows]

    return {"tool": "rank", "value": res_value, "evidence": evidence, "total_entities": len(rows)}


_PAYMENT_METHOD_COL_CANDIDATES = (
    "phương thức thanh toán", "phuong thuc thanh toan",
    "phương thức tt", "phuong thuc tt",
    "hình thức thanh toán", "hinh thuc thanh toan", "pttt",
)
_CHANNEL_COL_CANDIDATES = ("kênh bán", "kenh ban", "bán qua", "ban qua", "kênh", "kenh")
_CUST_CODE_COL_CANDIDATES = ("mã kh", "ma kh", "số kh", "so kh", "mã khách hàng", "ma khach hang", "id kh")
_CUST_NAME_COL_CANDIDATES = ("khách hàng", "khach hang", "tên khách hàng", "ten khach hang", "bên mua", "ben mua")


def _debt_flow(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    catalog = store.catalog()
    order_table = args.get("order_table")
    payment_table = args.get("payment_table")
    if not order_table or not payment_table:
        raise ToolPlanError("debt_flow requires order_table and payment_table")

    mode = args.get("mode", "both")
    valid_modes = {"both", "debt_added", "repayment", "total_outstanding", "debtor_count", "outstanding_top_k"}
    if mode not in valid_modes:
        raise ToolPlanError(f"Unsupported debt_flow mode {mode!r}; expected one of {sorted(valid_modes)}")

    df_orders = _strip_subtotal_rows(store.read_table(order_table, catalog), group_key=args.get("order_id_col"))
    df_payments = _strip_subtotal_rows(store.read_table(payment_table, catalog), group_key=args.get("payment_order_id_col"))

    order_id_col = _require_column(df_orders, args.get("order_id_col"))
    payment_order_id_col = _require_column(df_payments, args.get("payment_order_id_col"))
    order_date_col = _require_column(df_orders, args.get("order_date_col"))
    payment_date_col = _require_column(df_payments, args.get("payment_date_col"))
    order_total_col = _require_column(df_orders, args.get("order_total_col"))
    payment_amount_col = _require_column(df_payments, args.get("payment_amount_col"))

    status_col = args.get("status_col")
    if not status_col:
        found_st = [c for c in df_orders.columns if c.strip().lower() in _STATUS_COL_CANDIDATES]
        if found_st:
            status_col = found_st[0]
    if status_col:
        status_col = _require_column(df_orders, status_col)
        st_fold = _fold_series(df_orders[status_col])
        df_orders = df_orders[~st_fold.str.contains(r"huy|cancel|khong giao duoc", regex=True, na=False)]

    method_col = args.get("payment_method_col")
    if not method_col:
        found_mc = [c for c in df_orders.columns if c.strip().lower() in _PAYMENT_METHOD_COL_CANDIDATES]
        if found_mc:
            method_col = found_mc[0]

    decimals = int(args.get("round_decimals", 0))
    df_orders = df_orders.copy()
    df_payments = df_payments.copy()
    df_orders["__dm_order_dt__"] = to_datetime(df_orders[order_date_col]).dt.normalize()
    df_payments["__dm_pay_dt__"] = to_datetime(df_payments[payment_date_col]).dt.normalize()
    df_orders["__dm_order_amount__"] = _numeric(df_orders[order_total_col], "money")
    df_payments["__dm_pay_amount__"] = _numeric(df_payments[payment_amount_col], "money")

    df_orders = df_orders.dropna(subset=[order_id_col, "__dm_order_dt__"])
    df_payments = df_payments.dropna(subset=[payment_order_id_col, "__dm_pay_dt__"])

    # Cumulative outstanding debt modes as of a cutoff date (Rulebook §4)
    if mode in {"total_outstanding", "debtor_count", "outstanding_top_k"}:
        cutoff_raw = args.get("cutoff_date")
        period = args.get("period")
        if cutoff_raw:
            cutoff_dt = pd.Timestamp(parse_datetime_scalar(cutoff_raw)).normalize()
        elif isinstance(period, dict):
            window = resolve_period(period)
            cutoff_dt = pd.Timestamp(window["to"]).normalize()
        elif args.get("as_of_date"):
            cutoff_dt = pd.Timestamp(args["as_of_date"]).normalize()
        else:
            raise ToolPlanError(f"debt_flow mode={mode!r} requires period, cutoff_date, or as_of_date")

        # Exclude COD and marketplace orders for cumulative outstanding debt per Rulebook §4
        if method_col and method_col in df_orders.columns:
            m_fold = _fold_series(df_orders[method_col])
            df_orders = df_orders[~m_fold.str.contains(r"\bcod\b|thu ho", regex=True, na=False)]

        channel_col = args.get("channel_col")
        if not channel_col:
            found_ch = [c for c in df_orders.columns if c.strip().lower() in _CHANNEL_COL_CANDIDATES]
            if found_ch:
                channel_col = found_ch[0]
        if channel_col and channel_col in df_orders.columns:
            ch_fold = _fold_series(df_orders[channel_col])
            df_orders = df_orders[~ch_fold.str.contains(r"san tmdt|shopee|lazada|tiktok|san", regex=True, na=False)]

        elig_orders = df_orders[df_orders["__dm_order_dt__"] <= cutoff_dt].drop_duplicates(subset=[order_id_col], keep="first").copy()
        elig_pay = df_payments[df_payments["__dm_pay_dt__"] <= cutoff_dt]
        paid_by_oid = elig_pay.groupby(payment_order_id_col)["__dm_pay_amount__"].sum()
        elig_orders["__dm_paid__"] = elig_orders[order_id_col].map(paid_by_oid).fillna(0.0)
        elig_orders["__dm_outstanding__"] = elig_orders["__dm_order_amount__"] - elig_orders["__dm_paid__"]
        pos_orders = elig_orders[elig_orders["__dm_outstanding__"] > 1e-6].copy()

        total_out = round_half_up(float(pos_orders["__dm_outstanding__"].sum()) if len(pos_orders) else 0.0, decimals)
        ev = {
            "cutoff_date": cutoff_dt.date().isoformat(),
            "considered_orders": len(elig_orders),
            "positive_outstanding_orders": len(pos_orders),
            "total_outstanding_vnd": total_out,
        }
        if mode == "total_outstanding":
            return {"tool": "debt_flow", "value": total_out, "evidence": ev}

        # Identify customer code and customer name columns
        cust_col = args.get("customer_col")
        code_col = args.get("customer_code_col")
        if not code_col:
            found_cc = [c for c in pos_orders.columns if c.strip().lower() in _CUST_CODE_COL_CANDIDATES]
            if found_cc:
                code_col = found_cc[0]
        name_col = args.get("customer_name_col")
        if not name_col:
            found_nc = [c for c in pos_orders.columns if c.strip().lower() in _CUST_NAME_COL_CANDIDATES]
            if found_nc:
                name_col = found_nc[0]
        if cust_col:
            cust_col = _require_column(pos_orders, cust_col)
            if not code_col and cust_col.strip().lower() in _CUST_CODE_COL_CANDIDATES:
                code_col = cust_col
            elif not name_col:
                name_col = cust_col
        group_col = code_col or cust_col or name_col
        if not group_col or group_col not in pos_orders.columns:
            raise ToolPlanError("debt_flow debtor_count/outstanding_top_k requires customer_col")

        # Filter out walk-in / uncoded customers per Rulebook §3 & §4
        g_raw = pos_orders[group_col]
        g_str = g_raw.astype(str).str.strip()
        g_fold = _fold_series(g_raw)
        valid_cust_mask = (
            g_raw.notna()
            & (g_str != "")
            & ~g_str.str.lower().isin({"nan", "none", "<na>"})
            & ~g_fold.isin(_WALKIN_CUSTOMER_FOLDED)
        )
        if name_col and name_col in pos_orders.columns and name_col != group_col:
            valid_cust_mask = valid_cust_mask & ~_fold_series(pos_orders[name_col]).isin(_WALKIN_CUSTOMER_FOLDED)

        named_orders = pos_orders[valid_cust_mask].copy()
        if named_orders.empty:
            if mode == "debtor_count":
                return {"tool": "debt_flow", "value": 0, "evidence": ev}
            cols = args.get("table_columns") or ["khach_hang", "so_tien_no"]
            return {"tool": "debt_flow", "value": {"columns": cols, "rows": []}, "evidence": ev}

        if code_col and group_col == code_col:
            named_orders["__dm_cust_key__"] = named_orders[code_col].astype(str).str.strip()
        else:
            named_orders["__dm_cust_key__"] = _fold_series(named_orders[group_col])

        cust_sums = named_orders.groupby("__dm_cust_key__", sort=False)["__dm_outstanding__"].sum()
        cust_sums = cust_sums[cust_sums > 1e-6]
        ev["distinct_debtors"] = int(len(cust_sums))

        if mode == "debtor_count":
            return {"tool": "debt_flow", "value": int(len(cust_sums)), "evidence": ev}

        # Map customer codes to display names for outstanding_top_k
        name_lookup_map: dict[str, str] = {}
        cust_lookup = args.get("customer_lookup")
        if isinstance(cust_lookup, dict) and cust_lookup.get("table"):
            ldf = store.read_table(cust_lookup["table"], catalog)
            lid = _require_column(ldf, cust_lookup.get("id_col"))
            lname = _require_column(ldf, cust_lookup.get("name_col"))
            for r_id, part_df in ldf.dropna(subset=[lid, lname]).groupby(lid, sort=False):
                best = _pick_canonical_label(part_df[lname])
                if best:
                    name_lookup_map[str(r_id).strip()] = str(best)
        elif code_col and group_col == code_col:
            # Auto-detect dedicated customer master table in catalog if available
            for tkey, tmeta in catalog.items():
                if tkey.startswith("COMBINED") or tkey == order_table or tkey == payment_table:
                    continue
                tcols = tmeta.get("columns", [])
                found_lid = [c for c in tcols if c.strip().lower() in _CUST_CODE_COL_CANDIDATES]
                found_lname = [c for c in tcols if c.strip().lower() in _CUST_NAME_COL_CANDIDATES]
                if found_lid and found_lname and len(tcols) <= 10:
                    try:
                        ldf = store.read_table(tkey, catalog)
                        for r_id, part_df in ldf.dropna(subset=[found_lid[0], found_lname[0]]).groupby(found_lid[0], sort=False):
                            best = _pick_canonical_label(part_df[found_lname[0]])
                            if best:
                                name_lookup_map[str(r_id).strip()] = str(best)
                        break
                    except Exception:
                        pass

        ranked_debtors = []
        for ckey, amt in cust_sums.items():
            part = named_orders[named_orders["__dm_cust_key__"] == ckey]
            disp_name = name_lookup_map.get(str(ckey))
            if not disp_name and name_col and name_col in part.columns:
                disp_name = _pick_canonical_label(part[name_col])
            if not disp_name:
                disp_name = _pick_canonical_label(part[group_col])
            tie_key = str(ckey) if (code_col and group_col == code_col) else unicodedata.normalize("NFC", str(disp_name)).casefold()
            ranked_debtors.append({
                "name": _plain(disp_name),
                "code": tie_key,
                "amount": round_half_up(float(amt), decimals),
            })

        ranked_debtors.sort(key=lambda r: (-r["amount"], r["code"]))
        k = min(max(int(args.get("k", 3)), 1), 50)
        top_k = ranked_debtors[:k]
        out_fmt = args.get("output_format", "table")
        if out_fmt == "list":
            return {"tool": "debt_flow", "value": [r["name"] for r in top_k], "evidence": ev}
        cols = args.get("table_columns") or ["khach_hang", "so_tien_no"]
        return {
            "tool": "debt_flow",
            "value": {"columns": cols, "rows": [[r["name"], r["amount"]] for r in top_k]},
            "evidence": ev,
        }

    # Period flow modes: both, debt_added, repayment
    if method_col and method_col in df_orders.columns:
        debt_vals = [_fold_text_scalar(x) for x in args.get("debt_method_values", ["ghi nợ", "ghi no", "debt", "nợ", "no", "công nợ", "cong no"])]
        df_orders = df_orders[_fold_series(df_orders[method_col]).isin(debt_vals)]

    customer_filter = args.get("customer_filter")
    if customer_filter:
        cust_filter_fold = _fold_text_scalar(customer_filter)
        cust_col = args.get("customer_col")
        cust_lookup = args.get("customer_lookup")
        if cust_lookup and isinstance(cust_lookup, dict):
            lookup_table = cust_lookup.get("table")
            lookup_df = store.read_table(lookup_table, catalog)
            id_col = _require_column(lookup_df, cust_lookup.get("id_col"))
            name_col = _require_column(lookup_df, cust_lookup.get("name_col"))
            l_fold = _fold_series(lookup_df[name_col])
            matched_ids = lookup_df[l_fold == cust_filter_fold][id_col].unique()
            if len(matched_ids) == 0:
                matched_ids = lookup_df[l_fold.str.contains(cust_filter_fold, regex=False, na=False)][id_col].unique()
            if cust_col:
                cust_col = _require_column(df_orders, cust_col)
                df_orders = df_orders[df_orders[cust_col].isin(matched_ids)]
        elif cust_col:
            cust_col = _require_column(df_orders, cust_col)
            c_fold = _fold_series(df_orders[cust_col])
            m_exact = c_fold == cust_filter_fold
            if m_exact.any():
                df_orders = df_orders[m_exact]
            else:
                df_orders = df_orders[c_fold.str.contains(cust_filter_fold, regex=False, na=False)]

    period = args.get("period")
    if not period or not isinstance(period, dict):
        raise ToolPlanError("debt_flow requires a period object")
    window = resolve_period(period)
    start_dt = pd.Timestamp(window["from"]).normalize()
    end_dt = pd.Timestamp(window["to"]).normalize()

    df_orders = df_orders.drop_duplicates(subset=[order_id_col], keep="first")
    in_period_orders = df_orders[(df_orders["__dm_order_dt__"] >= start_dt) & (df_orders["__dm_order_dt__"] <= end_dt)]
    m_pay = df_payments.merge(
        df_orders[[order_id_col, "__dm_order_dt__"]].drop_duplicates(subset=[order_id_col]),
        left_on=payment_order_id_col,
        right_on=order_id_col,
        how="inner",
    )

    m_same_day = m_pay[(m_pay["__dm_pay_dt__"] == m_pay["__dm_order_dt__"]) & (m_pay[order_id_col].isin(in_period_orders[order_id_col]))]
    same_day_paid = float(m_same_day["__dm_pay_amount__"].sum()) if len(m_same_day) else 0.0
    total_order_amount = float(in_period_orders["__dm_order_amount__"].sum()) if len(in_period_orders) else 0.0
    new_debt = max(0.0, total_order_amount - same_day_paid)

    m_after_day = m_pay[
        (m_pay["__dm_pay_dt__"] > m_pay["__dm_order_dt__"])
        & (m_pay["__dm_pay_dt__"] >= start_dt)
        & (m_pay["__dm_pay_dt__"] <= end_dt)
    ]
    repayment_paid = float(m_after_day["__dm_pay_amount__"].sum()) if len(m_after_day) else 0.0

    rounded_new = round_half_up(new_debt, decimals)
    rounded_repay = round_half_up(repayment_paid, decimals)

    if mode == "debt_added":
        val = rounded_new
    elif mode == "repayment":
        val = rounded_repay
    else:
        val = [rounded_new, rounded_repay]

    return {
        "tool": "debt_flow",
        "value": val,
        "evidence": {
            "period": {"from": start_dt.date().isoformat(), "to": end_dt.date().isoformat()},
            "in_period_debt_orders": len(in_period_orders),
            "order_total_sum": total_order_amount,
            "same_day_paid_sum": same_day_paid,
            "new_debt_added": rounded_new,
            "repayment_received": rounded_repay,
        },
    }


_REVENUE_CLEAN_MODES = {
    "revenue", "order_count", "avg_order_value", "cancel_rate",
    "compare_percent", "compare_diff",
    "peak_day", "lowest_day",
    "count_days_gte", "count_days_gt", "count_days_lte", "count_days_lt",
    "list",
}


def _revenue_clean(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    """Rulebook §1, §2, §5, §8 compliant revenue, order count, AOV, cancel rate, daily analysis, and period comparison."""
    catalog = store.catalog()
    order_id_col = args.get("order_id_col")
    date_col = args.get("date_col")
    status_col = args.get("status_col")
    amount_col = args.get("amount_col")
    mode = args.get("mode") or args.get("metric_mode")
    if not mode:
        if args.get("output_format") == "date":
            mode = "peak_day"
        else:
            mode = "revenue"
    if mode not in _REVENUE_CLEAN_MODES:
        raise ToolPlanError(f"Unsupported revenue_clean mode {mode!r}")

    prep = dict(args.get("prep") or {})
    if order_id_col and not prep.get("ffill_group_by"):
        prep["ffill_group_by"] = order_id_col
    group_key = prep.get("ffill_group_by")
    if group_key and not order_id_col:
        order_id_col = group_key

    ffill_cols = list(prep.get("ffill") or [])
    shift_spec = args.get("shift")
    shift_col = shift_spec.get("column") if isinstance(shift_spec, dict) else None
    for col in (date_col, status_col, args.get("customer_col"), shift_col):
        if isinstance(col, str) and col and col != group_key and col not in ffill_cols:
            ffill_cols.append(col)
    if group_key:
        prep["ffill"] = ffill_cols
        if "dedupe_exact" not in prep:
            prep["dedupe_exact"] = args.get("dedupe_exact", True)

    load_args = {**args, "prep": prep}
    df_all = _load_tables(store, load_args)
    initial_rows = len(df_all)
    if "Đơn hợp lệ" in df_all:
        order_id_col = "Khóa đơn"
        date_col = "Ngày chuẩn" if "Ngày chuẩn" in df_all else date_col
        status_col = "Trạng thái chuẩn"
        if "Thành tiền dòng hàng" in df_all:
            amount_col = "Thành tiền dòng hàng"

    if order_id_col:
        order_id_col = _require_column(df_all, order_id_col)
    if not status_col:
        found_st = [c for c in df_all.columns if c.strip().lower() in _STATUS_COL_CANDIDATES]
        if found_st:
            status_col = found_st[0]
    elif status_col:
        status_col = _require_column(df_all, status_col)
    if date_col:
        date_col = _require_column(df_all, date_col)
    if amount_col:
        amount_col = _require_column(df_all, amount_col)

    # Order-level cancellation and return identification (Rulebook §1: bỏ cả đơn)
    is_cancelled = pd.Series(False, index=df_all.index)
    is_returned = pd.Series(False, index=df_all.index)
    if status_col and status_col in df_all.columns:
        st_norm = df_all[status_col].astype(str).str.strip().str.casefold()
        row_cancel = st_norm.str.contains(_CANCEL_PATTERNS, regex=True, na=False)
        row_return = st_norm.str.contains(_RETURN_PATTERNS, regex=True, na=False)
        if order_id_col:
            cancel_oids = set(df_all.loc[row_cancel, order_id_col].dropna().unique())
            return_oids = set(df_all.loc[row_return, order_id_col].dropna().unique())
            is_cancelled = df_all[order_id_col].isin(cancel_oids)
            is_returned = df_all[order_id_col].isin(return_oids)
        else:
            is_cancelled = row_cancel
            is_returned = row_return

    return_table = args.get("return_table")
    if return_table and order_id_col and "Đơn hợp lệ" not in df_all:
        ret_df = _strip_subtotal_rows(store.read_table(return_table, catalog))
        ret_oid_col = _require_column(ret_df, args.get("return_order_id_col") or order_id_col)
        ext_ret_oids = set(ret_df[ret_oid_col].dropna().unique())
        is_returned = is_returned | df_all[order_id_col].isin(ext_ret_oids)

    df_all = df_all.copy()
    df_all["__dm_is_cancelled__"] = is_cancelled
    df_all["__dm_is_returned__"] = is_returned

    def _eval_slice(slice_args: dict[str, Any], slice_mode: str) -> tuple[Any, dict[str, Any]]:
        sub = _apply_filters(df_all, slice_args.get("filters"))
        rows_after_filters = len(sub)
        period_spec = slice_args.get("period")
        if period_spec and isinstance(period_spec, dict) and not period_spec.get("column") and date_col:
            period_spec = {**period_spec, "column": date_col}
        sub, date_ev = _apply_period(sub, period_spec, full_df=df_all)
        sub, shift_ev = _apply_shift(sub, slice_args.get("shift"))
        ev = {
            "source_tables": args["tables"],
            "loaded_rows": initial_rows,
            "rows_after_filters": rows_after_filters,
            "rows_in_period": len(sub),
            **date_ev,
            **shift_ev,
        }
        if ev.get("outside_data_range"):
            return None, ev

        if slice_mode == "cancel_rate":
            if order_id_col:
                denom = int(sub[order_id_col].nunique(dropna=True))
                numer = int(sub.loc[sub["__dm_is_cancelled__"], order_id_col].nunique(dropna=True))
            else:
                denom = len(sub)
                numer = int(sub["__dm_is_cancelled__"].sum())
            if denom == 0:
                raise ToolPlanError("No orders placed in period for cancel_rate")
            ev["cancelled_orders"] = numer
            ev["total_orders_placed"] = denom
            return round_half_up(numer / denom * 100.0, 2), ev

        valid = sub.loc[~sub["__dm_is_cancelled__"] & ~sub["__dm_is_returned__"]]
        valid_orders = int(valid[order_id_col].nunique(dropna=True)) if order_id_col else len(valid)
        ev["valid_orders"] = valid_orders
        ev["valid_rows"] = len(valid)

        if slice_mode == "order_count":
            return valid_orders, ev

        if slice_mode in {"peak_day", "lowest_day", "count_days_gte", "count_days_gt", "count_days_lte", "count_days_lt"}:
            d_col = date_col or (period_spec.get("column") if isinstance(period_spec, dict) else None)
            d_col = _require_column(valid, d_col)
            default_year = period_spec.get("default_year") if isinstance(period_spec, dict) else None
            year_column = "Năm nguồn" if "Năm nguồn" in valid else "__sheet_year__"
            if default_year is None and year_column in valid.columns:
                parsed_d = [
                    parse_datetime_scalar(v, default_year=int(y) if pd.notna(y) else None)
                    for v, y in zip(valid[d_col], valid[year_column])
                ]
                dt_series = pd.to_datetime(pd.Series(parsed_d, index=valid.index), errors="coerce")
            else:
                dt_series = to_datetime(valid[d_col], default_year=default_year)
            day_strs = dt_series.dt.strftime("%Y-%m-%d")
            daily_df = valid.copy()
            daily_df["__dm_day__"] = day_strs
            daily_df = daily_df.dropna(subset=["__dm_day__"])
            if daily_df.empty:
                if slice_mode in {"peak_day", "lowest_day"}:
                    raise ToolPlanError("No valid dated rows for daily peak/lowest calculation")
                return 0, ev

            if amount_col and amount_col in daily_df.columns and slice_args.get("metric_mode") != "order_count":
                daily_df["__dm_val__"] = _numeric(daily_df[amount_col], "money").fillna(0.0)
                daily_totals = daily_df.groupby("__dm_day__")["__dm_val__"].sum()
            elif order_id_col:
                daily_totals = daily_df.groupby("__dm_day__")[order_id_col].nunique(dropna=True).astype(float)
            else:
                daily_totals = daily_df.groupby("__dm_day__").size().astype(float)

            ev["days_with_valid_sales"] = int(len(daily_totals))
            if slice_mode in {"peak_day", "lowest_day"}:
                items = list(daily_totals.items())
                if slice_mode == "peak_day":
                    items.sort(key=lambda kv: (-float(kv[1]), str(kv[0])))
                else:
                    items.sort(key=lambda kv: (float(kv[1]), str(kv[0])))
                best_day, best_val = items[0]
                ev["best_day"] = str(best_day)
                ev["best_day_value"] = _plain(round_half_up(float(best_val), 0))
                ev["top_days"] = [[str(d), _plain(round_half_up(float(v), 0))] for d, v in items[:3]]
                return str(best_day), ev

            raw_thresh = slice_args.get("threshold") if slice_args.get("threshold") is not None else args.get("threshold")
            if raw_thresh is None:
                raise ToolPlanError(f"revenue_clean mode={slice_mode!r} requires a numeric threshold")
            thresh = float(raw_thresh)
            if slice_mode == "count_days_gte":
                matched_days = daily_totals[daily_totals >= thresh]
            elif slice_mode == "count_days_gt":
                matched_days = daily_totals[daily_totals > thresh]
            elif slice_mode == "count_days_lte":
                matched_days = daily_totals[daily_totals <= thresh]
            else:
                matched_days = daily_totals[daily_totals < thresh]
            ev["threshold"] = _plain(thresh)
            ev["matched_days_count"] = int(len(matched_days))
            return int(len(matched_days)), ev

        req_amount_col = _require_column(valid, amount_col)
        amounts = _numeric(valid[req_amount_col], "money").dropna()
        rev_sum = float(amounts.sum()) if len(amounts) else 0.0
        decimals = int(args.get("round_decimals", 0))

        if slice_mode == "avg_order_value":
            if valid_orders == 0:
                raise ToolPlanError("No valid orders in period for avg_order_value")
            return round_half_up(rev_sum / valid_orders, 0), ev

        return round_half_up(rev_sum, decimals), ev

    variants = args.get("variants")
    if mode == "list":
        if not isinstance(variants, list) or not 2 <= len(variants) <= 6 or not all(isinstance(v, dict) for v in variants):
            raise ToolPlanError("revenue_clean mode='list' requires variants with 2 to 6 objects")
        base_metric_mode = args.get("metric_mode", "revenue")
        parts = []
        for var in variants:
            merged_filters = (args.get("filters") or []) + (var.get("filters") or [])
            v_args = {**args, **var, "filters": merged_filters}
            val, ev = _eval_slice(v_args, var.get("metric_mode") or base_metric_mode)
            if ev.get("outside_data_range"):
                return {
                    "tool": "revenue_clean",
                    "value": None,
                    "parts": parts + [{"value": None, "evidence": ev}],
                    "suggested_type": "unanswerable",
                }
            parts.append({"value": val, "evidence": ev})
        return {"tool": "revenue_clean", "value": [p["value"] for p in parts], "parts": parts}

    has_variants = isinstance(variants, list) and len(variants) > 0
    if has_variants or mode in {"compare_percent", "compare_diff"}:
        if isinstance(variants, list) and len(variants) == 1 and isinstance(variants[0], dict):
            base_var = {}
            for k in ("period", "shift", "filters"):
                if k in args:
                    base_var[k] = args[k]
            variants = [base_var, variants[0]]
        if not isinstance(variants, list) or len(variants) != 2 or not all(isinstance(v, dict) for v in variants):
            raise ToolPlanError("revenue_clean comparison requires variants with exactly 2 objects")
        base_metric_mode = args.get("metric_mode", "revenue")
        parts = []
        for var in variants:
            merged_filters = (args.get("filters") or []) + (var.get("filters") or [])
            v_args = {**args, **var, "filters": merged_filters}
            val, ev = _eval_slice(v_args, var.get("metric_mode") or base_metric_mode)
            if ev.get("outside_data_range"):
                return {
                    "tool": "revenue_clean",
                    "value": None,
                    "parts": parts + [{"value": None, "evidence": ev}],
                    "suggested_type": "unanswerable",
                }
            parts.append({"value": val, "evidence": ev})
        left, right = parts[0]["value"], parts[1]["value"]
        cmp_mode = "percent_change" if mode == "compare_percent" else (
            "difference" if mode == "compare_diff" else args.get("compare_mode", "percent_change")
        )
        if cmp_mode == "percent_change":
            if right == 0:
                raise ToolPlanError("Baseline revenue is zero")
            out_val = round_half_up((left - right) / right * 100.0, 2)
        else:
            out_val = _plain(left - right)
        return {"tool": "revenue_clean", "value": out_val, "parts": parts}

    val, ev = _eval_slice(args, mode)
    if ev.get("outside_data_range"):
        return {"tool": "revenue_clean", "value": None, "evidence": ev, "suggested_type": "unanswerable"}
    return {"tool": "revenue_clean", "value": val, "evidence": ev}
