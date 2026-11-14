"""Shared table loading, filtering, metrics, and query evidence for registered tools."""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import datetime
from typing import Any

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.dm_helpers import parse_datetime_scalar, to_datetime, to_money, to_qty
from src.domain.period_tools import resolve_period
from src.domain.sanitizer import round_half_up
from src.domain.tools.errors import ToolDataError, ToolPlanError
from src.domain.tools.serialization import plain as _plain


_METRICS = {"count_rows", "count_distinct", "sum", "avg", "weighted_avg", "min", "max", "sum_product", "sum_difference"}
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
    alias = df.attrs.get("column_aliases", {}).get(cleaned)
    if alias in df.columns:
        return alias
    # Models sometimes emit SQL-style ``table.column`` although tool plans use
    # dataframe column names. Accept the suffix only after an exact-name miss.
    if "." in cleaned:
        suffix = cleaned.rsplit(".", 1)[-1].strip().strip("'\"")
        if suffix in df.columns:
            return suffix
        dimension_suffix = f"dim__{suffix}"
        if dimension_suffix in df.columns:
            return dimension_suffix
        suffix_alias = df.attrs.get("column_aliases", {}).get(suffix)
        if suffix_alias in df.columns:
            return suffix_alias
        cleaned = suffix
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
    raise ToolPlanError(f"Column {name!r} is not present. Available: {list(df.columns)}")


def _join_columns(df: pd.DataFrame, names: Any) -> list[str]:
    """Resolve one or several ordered join columns without dropping key parts."""
    if isinstance(names, str):
        names = [names]
    if not isinstance(names, list) or not 1 <= len(names) <= 3 or not all(isinstance(name, str) for name in names):
        raise ToolPlanError("Join keys must be a column or a list of 1 to 3 columns")
    resolved = [_require_column(df, name) for name in names]
    if len(set(resolved)) != len(resolved):
        raise ToolPlanError("Join key columns must be distinct")
    return resolved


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


def _identity_scalar(value: Any) -> str:
    """Ignore case, whitespace, and punctuation without losing Vietnamese letters."""
    if pd.isna(value):
        return ""
    normalized = unicodedata.normalize("NFC", str(value)).casefold()
    return "".join(
        char for char in normalized
        if not char.isspace() and not unicodedata.category(char).startswith("P")
    )


def _identity_series(series: pd.Series) -> pd.Series:
    """Attach an unaccented spelling only when it has one accented candidate."""
    s_str = series.astype("string")
    keys = {value: _identity_scalar(value) for value in s_str.dropna().unique()}
    accented_by_fold: dict[str, set[str]] = {}
    for key in keys.values():
        folded = _fold_text_scalar(key)
        if key != folded:
            accented_by_fold.setdefault(folded, set()).add(key)
    mapping = {}
    for value, key in keys.items():
        candidates = accented_by_fold.get(_fold_text_scalar(key), set())
        mapping[value] = next(iter(candidates)) if key == _fold_text_scalar(key) and len(candidates) == 1 else key
    return s_str.map(mapping)


def _identity_value_mask(series: pd.Series, values: list[Any]) -> pd.Series:
    """Resolve spelling variants without selecting two different accented names."""
    identities = _identity_series(series)
    available = set(identities.dropna().unique())
    targets = []
    for value in values:
        key = _identity_scalar(value)
        if key in available:
            targets.append(key)
            continue
        folded = _fold_text_scalar(key)
        candidates = [candidate for candidate in available if _fold_text_scalar(candidate) == folded]
        if len(candidates) > 1:
            raise ToolPlanError(f"Ambiguous spelling {value!r}; use a name with exact Vietnamese diacritics")
        targets.append(candidates[0] if candidates else key)
    return identities.isin(targets)


def _identity_contains_mask(series: pd.Series, value: Any) -> pd.Series:
    identities = _identity_series(series)
    target = _identity_scalar(value)
    exact = identities.str.contains(target, regex=False, na=False)
    if exact.any():
        return exact
    folded = identities.map(_fold_text_scalar)
    candidate = folded.str.contains(_fold_text_scalar(target), regex=False, na=False)
    matched = identities.loc[candidate].dropna().unique()
    by_fold: dict[str, set[str]] = {}
    for key in matched:
        by_fold.setdefault(_fold_text_scalar(key), set()).add(key)
    if any(len(keys) > 1 for keys in by_fold.values()):
        raise ToolPlanError(f"Ambiguous spelling {value!r}; use a name with exact Vietnamese diacritics")
    return candidate


def _is_name_label_column(column: str) -> bool:
    header = re.sub(r"[^a-z0-9]+", " ", _fold_text_scalar(column).replace("_", " ")).strip()
    words = set(header.split())
    if words.intersection({"ma", "id", "code", "sku", "so"}):
        return False
    return bool(words.intersection({"khach", "customer", "client", "ten", "name", "nhom", "group", "category"})
                or any(phrase in header for phrase in ("san pham", "mat hang", "hang ban", "ten goi")))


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
_INTERNAL_META_COLS = {
    "__dm_row__", "__dm_table__", "__source_file__", "__source_row__",
    "__sheet__", "__sheet_year__", "Nguồn file", "Nguồn sheet", "Dòng nguồn",
}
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
    source_table: str,
    oid_col: str,
    qty_col: str,
) -> set[Any]:
    """Find all order IDs across sibling/combined sheets that have negative quantity return rows."""
    if store is None or not catalog:
        return set()
    cache_attr = "_dm_neg_orders_cache"
    neg_cache: dict[tuple[str, str, str], set[Any]] = getattr(store, cache_attr, {})
    cache_key = (source_table, oid_col, qty_col)
    if cache_key in neg_cache:
        return neg_cache[cache_key]

    neg_oids: set[Any] = set()
    # A manifest-backed combined table proves which fragments belong together.
    related_groups = [
        key for key, details in catalog.items()
        if source_table in details.get("source_tables", [])
        and oid_col in details.get("columns", []) and qty_col in details.get("columns", [])
    ]
    if related_groups:
        target_keys = related_groups
    elif store.schema_manifest.get("pipeline") == "common":
        # Without grouping evidence, another table's matching column names are
        # insufficient reason to propagate its return status into this table.
        target_keys = []
    else:
        # Bundles created before provenance manifests had no group membership.
        target_keys = [
            key for key, details in catalog.items()
            if key != source_table
            and oid_col in details.get("columns", []) and qty_col in details.get("columns", [])
        ]
    if target_keys:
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
    source_table: str = "",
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
    global_neg_orders = _global_negative_return_orders(store, catalog, source_table, oid_col, qty_col)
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
                frame, group_key=eff_gk, filters=args.get("filters"), store=store,
                catalog=catalog, source_table=name,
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
    join_evidence: list[dict[str, Any]] = []
    for join_index, join in enumerate(joins):
        if not isinstance(join, dict):
            raise ToolPlanError("Each join must be an object")
        right_name = join.get("table")
        right = store.read_table(right_name, catalog)
        left_on = _join_columns(df, join.get("left_on"))
        right_on = _join_columns(right, join.get("right_on"))
        if len(left_on) != len(right_on):
            raise ToolPlanError("Join sides must have the same number of key columns")
        right_cols = join.get("columns") or []
        if (not isinstance(right_cols, list) or len(right_cols) > 15
                or not all(isinstance(c, str) for c in right_cols)
                or len(set(right_cols)) != len(right_cols)):
            raise ToolPlanError("join.columns must contain at most 15 columns")
        resolved = {col: _require_column(right, col) for col in right_cols}
        right = right[list(dict.fromkeys([*right_on, *resolved.values()]))].copy()
        right = right.dropna(subset=right_on)
        source_lookup_rows = len(right)
        right = right.drop_duplicates()
        if right.duplicated(subset=right_on).any():
            raise ToolPlanError("Join key is not unique in the lookup table; would multiply rows")
        output_cols = [f"dim__{c}" for c in right_cols]
        if set(output_cols).intersection(df.columns):
            raise ToolPlanError("Join output column already exists; repeated dimensions need distinct columns")
        key_names = [f"__dm_join_key_{join_index}_{part}__" for part in range(len(right_on))]
        lookup = pd.DataFrame({
            **{key: right[column] for key, column in zip(key_names, right_on)},
            **{f"dim__{col}": right[actual] for col, actual in resolved.items()},
        })
        left_rows = len(df)
        left_non_null = int(df[left_on].notna().all(axis=1).sum())
        df = df.merge(lookup, how="left", left_on=left_on, right_on=key_names, validate="many_to_one")
        matched = int(df[key_names[0]].notna().sum())
        if len(df) != left_rows:
            raise ToolPlanError("Join changed the number of source rows")
        df = df.drop(columns=key_names)
        join_evidence.append({
            "table": right_name,
            "left_on": left_on[0] if len(left_on) == 1 else left_on,
            "right_on": right_on[0] if len(right_on) == 1 else right_on,
            "source_rows": left_rows, "lookup_rows": len(right),
            "duplicate_lookup_rows_removed": source_lookup_rows - len(right),
            "null_left_rows": left_rows - left_non_null,
            "matched_non_null_rows": matched,
            "unmatched_non_null_rows": left_non_null - matched,
            "match_rate": round(matched / left_non_null, 6) if left_non_null else None,
        })
        df.attrs["column_aliases"] = shared_aliases
    df.attrs["join_evidence"] = join_evidence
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
        normalized_cols = {c.strip().lower(): c for c in df.columns}
        found_tc = [normalized_cols[candidate] for candidate in _TIME_COL_CANDIDATES if candidate in normalized_cols]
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
            if use_exact_accents:
                mask = _norm_ws_series(s).isin([_norm_ws_scalar(x) for x in value])
            elif _is_name_label_column(col) and not pd.api.types.is_numeric_dtype(s.dtype):
                mask = _identity_value_mask(s, value)
            else:
                mask = _fold_series(s).isin([_fold_text_scalar(x) for x in value])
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
                if op in {"contains", "not_contains"}:
                    if use_exact_accents:
                        mask = _norm_ws_series(s).str.contains(_norm_ws_scalar(value), regex=False, na=False)
                    elif _is_name_label_column(col) and not pd.api.types.is_numeric_dtype(s.dtype):
                        mask = _identity_contains_mask(s, value)
                    else:
                        mask = _fold_series(s).str.contains(_fold_text_scalar(value), regex=False, na=False)
                    if op == "not_contains":
                        mask = ~mask
                else:
                    if use_exact_accents:
                        mask = _norm_ws_series(s).eq(_norm_ws_scalar(value))
                    elif _is_name_label_column(col) and not pd.api.types.is_numeric_dtype(s.dtype):
                        mask = _identity_value_mask(s, [value])
                    else:
                        mask = _fold_series(s).eq(_fold_text_scalar(value))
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
    if op == "weighted_avg":
        columns = metric.get("columns")
        if not isinstance(columns, list) or len(columns) != 2:
            raise ToolPlanError("weighted_avg needs price and quantity columns")
        price_col = _require_column(df, columns[0])
        quantity_col = _require_column(df, columns[1])
        prices = _numeric(df[price_col], metric.get("number_kind", "money"))
        weights = _numeric(df[quantity_col], metric.get("second_number_kind", "qty"))
        if df.empty:
            raise ToolDataError("no_weighted_average_rows", {"price_column": price_col, "quantity_column": quantity_col})
        missing_price = prices.isna()
        missing_quantity = weights.isna()
        nonpositive_quantity = weights.le(0).fillna(False)
        bad_rows = missing_price | missing_quantity | nonpositive_quantity
        if bad_rows.any():
            source_cols = [
                name for name in ("__source_file__", "__sheet__", "__source_row__", "Nguồn file", "Nguồn sheet", "Dòng nguồn")
                if name in df
            ]
            examples = df.loc[bad_rows, list(dict.fromkeys([*source_cols, price_col, quantity_col]))].head(5)
            raise ToolDataError("invalid_weighted_average_input", {
                "price_column": price_col, "quantity_column": quantity_col,
                "missing_price_rows": int(missing_price.sum()),
                "missing_quantity_rows": int(missing_quantity.sum()),
                "nonpositive_quantity_rows": int(nonpositive_quantity.sum()),
                "examples": [_plain(record) for record in examples.to_dict("records")],
            })
        result = float((prices * weights).sum() / weights.sum())
        decimals = metric.get("round_decimals")
        if decimals is not None:
            if not isinstance(decimals, int) or decimals not in {0, 1, 2, 3, 4}:
                raise ToolPlanError("round_decimals must be an integer from 0 to 4")
            return round_half_up(result, decimals)
        return _plain(result)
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
    join_evidence = full_df.attrs.get("join_evidence", [])
    initial_rows = len(full_df)
    df = _apply_filters(full_df, args.get("filters"))
    filtered_rows = len(df)
    df, date_evidence = _apply_period(df, args.get("period"), full_df=full_df)
    df, shift_evidence = _apply_shift(df, args.get("shift"))
    evidence = {"source_tables": args["tables"], "loaded_rows": initial_rows, "rows_after_filters": filtered_rows,
                "rows_in_period": len(df), "joins": join_evidence, **date_evidence, **shift_evidence}
    source_cols = [
        c for c in ("__dm_table__", "__dm_row__", "Nguồn file", "Nguồn sheet", "Dòng nguồn", "__source_file__", "__sheet__")
        if c in df.columns
    ]
    evidence["sample_source_rows"] = [
        _plain(record) for record in df[source_cols].head(5).to_dict("records")
    ]
    return df, evidence


def _invalid_money_in_selection(
    store: BusinessStore, df: pd.DataFrame, tables: list[str] | str,
    metric: dict[str, Any], joins: Any = None,
) -> dict[str, Any] | None:
    """Find source cells whose failed money parse survives the query filters."""
    op = metric.get("op")
    if op not in {"sum", "avg", "weighted_avg", "min", "max", "sum_product", "sum_difference"}:
        return None
    raw_columns = metric.get("columns") if op in {"sum_product", "sum_difference", "weighted_avg"} else [metric.get("column")]
    if not isinstance(raw_columns, list):
        return None
    money_columns = [
        _require_column(df, name) for index, name in enumerate(raw_columns)
        if (metric.get("number_kind", "money") if index == 0 else
            metric.get("second_number_kind", metric.get("number_kind", "money"))) == "money"
    ]
    if not money_columns:
        return None
    manifest = store.schema_manifest
    profiles = manifest.get("tables", {})
    combined = manifest.get("combined_tables", {})
    if isinstance(tables, str):
        tables = [tables]
    source_cols = ("__source_file__", "__sheet__", "__source_row__")
    has_locators = all(column in df for column in source_cols)
    examples: list[dict[str, Any]] = []
    total = 0
    join_specs = [joins] if isinstance(joins, dict) else joins if isinstance(joins, list) else []
    for column in money_columns:
        if not column.startswith("dim__"):
            continue
        for join in join_specs:
            if not isinstance(join, dict) or column not in [f"dim__{name}" for name in (join.get("columns") or [])]:
                continue
            right_name = join["table"]
            members = combined.get(right_name, {}).get("source_tables", [right_name])
            right = store.read_table(right_name)
            right_col = _require_column(right, column.removeprefix("dim__"))
            invalid = [
                {**record, "column": right_col, "table": member, "join_table": right_name}
                for member in members
                for record in profiles.get(member, {}).get("invalid_money_rows", {}).get(right_col, [])
            ]
            if not invalid:
                continue
            left_on = _join_columns(df, join["left_on"])
            right_on = _join_columns(right, join["right_on"])
            selected_keys = set(df[left_on].dropna().itertuples(index=False, name=None))
            if not selected_keys:
                continue
            if all(name in right for name in source_cols):
                wanted_locs = {
                    (str(record.get("file")), str(record.get("sheet")), str(record.get("row")))
                    for record in invalid
                }
                key_by_loc: dict[tuple[str, str, str], set[tuple[Any, ...]]] = {}
                for values in right[[*source_cols, *right_on]].itertuples(index=False, name=None):
                    file, sheet, row = map(str, values[:3])
                    key = tuple(values[3:])
                    if (file, sheet, row) in wanted_locs and all(pd.notna(part) for part in key):
                        key_by_loc.setdefault((file, sheet, row), set()).add(key)
                matched = [
                    record for record in invalid
                    if key_by_loc.get((str(record.get("file")), str(record.get("sheet")), str(record.get("row"))), set())
                    & selected_keys
                ]
            else:
                right_keys = set(right[right_on].dropna().itertuples(index=False, name=None))
                matched = invalid if right_keys & selected_keys else []
            total += len(matched)
            examples.extend(matched[:max(0, 5 - len(examples))])
    for table in tables:
        selected = df[df["__dm_table__"].eq(table)] if "__dm_table__" in df else df
        if selected.empty:
            continue
        members = combined.get(table, {}).get("source_tables", [table])
        for column in money_columns:
            if column.startswith("dim__"):
                continue
            invalid = [
                {**record, "column": column, "table": member}
                for member in members
                for record in profiles.get(member, {}).get("invalid_money_rows", {}).get(column, [])
            ]
            if not invalid:
                continue
            if has_locators:
                selected_locs = set(zip(*(selected[name].map(str) for name in source_cols)))
                matched = [record for record in invalid if (
                    str(record.get("file")), str(record.get("sheet")), str(record.get("row"))
                ) in selected_locs]
            else:
                matched = invalid  # Without row locators the error cannot be scoped safely.
            total += len(matched)
            examples.extend(matched[:max(0, 5 - len(examples))])
    if not total:
        return None
    return {
        "unanswerable_reason": "invalid_money_values",
        "invalid_money_rows": total,
        "invalid_money_examples": examples,
    }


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
    profiles = manifest.get("tables", {})
    combined = manifest.get("combined_tables", {})
    table_details = [
        profiles.get(member, {})
        for table in tables
        for member in combined.get(table, {}).get("source_tables", [table])
    ]
    for name in names:
        if not isinstance(name, str):
            continue
        if name in manifest.get("unavailable", {}):
            return manifest["unavailable"][name]
        if table_details and all(
            name in entry.get("empty_columns", ())
            or entry.get("column_aliases", {}).get(name) in entry.get("empty_columns", ())
            for entry in table_details
        ):
            return f"Cột {name} không có giá trị trong các bảng đã chọn"
        snapshot = manifest.get("snapshot_dates", {}).get(name)
        if snapshot and cutoff and snapshot != cutoff:
            return f"{name} chỉ có tại ngày {snapshot}"
    return None
