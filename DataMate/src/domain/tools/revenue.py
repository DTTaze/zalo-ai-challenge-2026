"""Rulebook-aware revenue, order, cancellation, and daily metrics."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.dm_helpers import parse_datetime_scalar, to_datetime
from src.data.order_status import order_status
from src.domain.sanitizer import round_half_up
from src.domain.tools.errors import ToolPlanError
from src.domain.tools.ranking import rank_frame
from src.domain.tools.query_engine import (
    _CANCEL_PATTERNS, _RETURN_PATTERNS, _STATUS_COL_CANDIDATES,
    _apply_filters, _apply_period, _apply_shift, _invalid_money_in_selection, _load_tables, _numeric,
    _require_column, _strip_subtotal_rows, _unsupported_metric,
)
from src.domain.tools.serialization import plain as _plain


_REVENUE_CLEAN_MODES = {
    "revenue", "order_count", "avg_order_value", "cancel_rate",
    "compare_percent", "compare_diff",
    "peak_day", "lowest_day",
    "count_days_gte", "count_days_gt", "count_days_lte", "count_days_lt",
    "list", "rank",
}


def revenue_clean_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    """Rulebook §1, §2, §5, §8 compliant revenue, order count, AOV, cancel rate, daily analysis, and period comparison."""
    catalog = store.catalog()
    order_id_col = args.get("order_id_col")
    date_col = args.get("date_col")
    status_col = args.get("status_col")
    amount_col = args.get("amount_col")
    mode = args.get("mode") or args.get("metric_mode")
    if not mode:
        if args.get("entity_col") and args.get("metric"):
            mode = "rank"
        elif args.get("output_format") == "date":
            mode = "peak_day"
        else:
            mode = "revenue"
    if mode not in _REVENUE_CLEAN_MODES:
        raise ToolPlanError(f"Unsupported revenue_clean mode {mode!r}")
    if mode == "rank" and args.get("variants"):
        raise ToolPlanError("revenue_clean mode='rank' does not support comparison variants")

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
        status_col = df_all.attrs.get("column_aliases", {}).get("trang_thai_don_hang")
        if status_col:
            status_col = _require_column(df_all, status_col)
        else:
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
    unknown_status = pd.Series(False, index=df_all.index)
    if status_col and status_col in df_all.columns:
        raw_status = df_all[status_col]
        st_norm = raw_status.astype(str).str.strip().str.casefold()
        classified = raw_status.map(order_status)
        row_cancel = st_norm.str.contains(_CANCEL_PATTERNS, regex=True, na=False) | classified.eq("huỷ")
        row_return = st_norm.str.contains(_RETURN_PATTERNS, regex=True, na=False) | classified.eq("trả hàng")
        nonempty_status = raw_status.notna() & raw_status.astype("string").str.strip().ne("").fillna(False)
        unknown_status = nonempty_status & classified.isna()
        if order_id_col:
            order_ids = df_all[order_id_col]
            missing_order_id = order_ids.isna() | order_ids.astype("string").str.strip().eq("").fillna(False)
            cancel_oids = set(order_ids.loc[row_cancel & ~missing_order_id].unique())
            return_oids = set(order_ids.loc[row_return & ~missing_order_id].unique())
            unknown_oids = set(order_ids.loc[unknown_status & ~missing_order_id].unique())
            is_cancelled = order_ids.isin(cancel_oids) | (missing_order_id & row_cancel)
            is_returned = order_ids.isin(return_oids) | (missing_order_id & row_return)
            unknown_status = order_ids.isin(unknown_oids) | (missing_order_id & unknown_status)
        else:
            is_cancelled = row_cancel
            is_returned = row_return

    return_table = args.get("return_table")
    if return_table and order_id_col and "Đơn hợp lệ" not in df_all:
        ret_df = _strip_subtotal_rows(store.read_table(return_table, catalog))
        ret_oid_col = _require_column(ret_df, args.get("return_order_id_col") or order_id_col)
        ext_ret_oids = set(ret_df[ret_oid_col].dropna().unique())
        is_returned = is_returned | df_all[order_id_col].isin(ext_ret_oids)

    unknown_status = unknown_status & ~is_cancelled & ~is_returned
    df_all = df_all.copy()
    df_all["__dm_is_cancelled__"] = is_cancelled
    df_all["__dm_is_returned__"] = is_returned
    df_all["__dm_status_unknown__"] = unknown_status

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
        unresolved = sub["__dm_status_unknown__"]
        if unresolved.any():
            ev["unanswerable_reason"] = "unresolved_order_status"
            ev["unknown_status_rows"] = int(unresolved.sum())
            ev["unknown_status_orders"] = (
                int(sub.loc[unresolved, order_id_col].nunique(dropna=True)) if order_id_col
                else int(unresolved.sum())
            )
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

        if slice_mode == "rank":
            rank_metric = slice_args.get("metric") or args.get("metric")
            if rank_metric is None:
                rank_metric = {"op": "sum", "column": amount_col, "number_kind": "money"}
            if not isinstance(rank_metric, dict):
                raise ToolPlanError("revenue_clean rank metric must be an object")
            reason = _unsupported_metric(store, {**slice_args, "metric": rank_metric})
            if reason:
                ev.update({"unanswerable_reason": "unsupported_metric", "reason": reason})
                return None, ev
            ranked = rank_frame(store, valid, ev, {
                **slice_args,
                "metric": rank_metric,
            })
            if ranked.get("suggested_type") == "unanswerable":
                return None, ranked["evidence"]
            ev["total_entities"] = ranked["total_entities"]
            return ranked["value"], ev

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
                invalid = _invalid_money_in_selection(
                    store, daily_df, args["tables"], {"op": "sum", "column": amount_col, "number_kind": "money"},
                )
                if invalid:
                    ev.update(invalid)
                    return None, ev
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
        invalid = _invalid_money_in_selection(
            store, valid, args["tables"], {"op": "sum", "column": req_amount_col, "number_kind": "money"},
        )
        if invalid:
            ev.update(invalid)
            return None, ev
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
            if ev.get("outside_data_range") or ev.get("unanswerable_reason"):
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
        if base_metric_mode == "rank" or any(var.get("metric_mode") == "rank" for var in variants):
            raise ToolPlanError("revenue_clean comparisons require numeric modes")
        parts = []
        for var in variants:
            merged_filters = (args.get("filters") or []) + (var.get("filters") or [])
            v_args = {**args, **var, "filters": merged_filters}
            val, ev = _eval_slice(v_args, var.get("metric_mode") or base_metric_mode)
            if ev.get("outside_data_range") or ev.get("unanswerable_reason"):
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
    if ev.get("outside_data_range") or ev.get("unanswerable_reason"):
        return {"tool": "revenue_clean", "value": None, "evidence": ev, "suggested_type": "unanswerable"}
    return {"tool": "revenue_clean", "value": val, "evidence": ev}
