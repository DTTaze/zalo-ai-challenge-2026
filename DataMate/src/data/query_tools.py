"""Validated, deterministic DataMate queries over a profiler-backed DuckDB store.

The model selects table/column names and parameters. It never supplies SQL.
"""

from __future__ import annotations

import math
import unicodedata
from datetime import date, datetime
from typing import Any

import pandas as pd
from rapidfuzz import fuzz

from src.data.data_store import BusinessStore
from src.data.dm_helpers import parse_datetime_scalar, to_datetime, to_money, to_qty
from src.domain.period_tools import resolve_period
from src.domain.sanitizer import round_half_up


class ToolPlanError(ValueError):
    """The requested operation is unsupported or unsafe to answer with this tool."""


_METRICS = {"count_rows", "count_distinct", "sum", "avg", "min", "max", "sum_product", "sum_difference"}
_FILTERS = {"eq", "neq", "in", "contains", "not_contains", "gt", "gte", "lt", "lte", "is_null", "not_null"}


def _require_column(df: pd.DataFrame, name: Any) -> str:
    if not isinstance(name, str) or name not in df.columns:
        raise ToolPlanError(f"Column {name!r} is not present. Available: {list(df.columns)}")
    return name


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
        source_cols = [col for col in ("__source_file__", "__sheet__") if col in frame.columns]
        if group_key:
            _require_column(frame, group_key)
            frame[group_key] = frame[group_key].replace(r"^\s*$", pd.NA, regex=True)
            frame[group_key] = (
                frame.groupby(source_cols, sort=False, dropna=False)[group_key].ffill()
                if source_cols else frame[group_key].ffill()
            )
        for col in ffill:
            _require_column(frame, col)
            if col != group_key:
                frame[col] = frame.groupby(source_cols + [group_key], sort=False, dropna=False)[col].ffill()
        frame["__dm_table__"] = name
        parts.append(frame)
    df = pd.concat(parts, ignore_index=True, sort=False)

    if prep.get("dedupe_exact"):
        if not group_key:
            raise ToolPlanError("dedupe_exact requires a record/order key")
        data_cols = [c for c in df.columns if c != "__dm_row__" and c != "__dm_table__"]
        data_cols.append("__dm_table__")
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
        for col in right_cols:
            _require_column(right, col)
        right = right[[right_on] + [c for c in right_cols if c != right_on]].copy()
        right = right.drop_duplicates()
        if right[right_on].duplicated().any():
            raise ToolPlanError("Join key is not unique in the lookup table; would multiply rows")
        output_cols = [f"dim__{c}" for c in right_cols]
        if set(output_cols).intersection(df.columns):
            raise ToolPlanError("Join output column already exists; repeated dimensions need distinct columns")
        if right_on in right_cols:
            right[f"dim__{right_on}"] = right[right_on]
        right = right.rename(columns={c: f"dim__{c}" for c in right_cols if c != right_on})
        key_name = f"__dm_join_key_{join_index}__"
        right = right.rename(columns={right_on: key_name})
        df = df.merge(right, how="left", left_on=left_on, right_on=key_name, validate="many_to_one")
        df = df.drop(columns=[key_name])
    return df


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
        if op in {"is_null", "not_null"}:
            mask = s.isna() if op == "is_null" else s.notna()
        elif op in {"eq", "neq", "in", "contains", "not_contains"}:
            normalized = s.astype("string").str.strip().str.casefold()
            if op == "in":
                if not isinstance(value, list) or len(value) > 100:
                    raise ToolPlanError("in filter needs a list of at most 100 values")
                mask = normalized.isin([str(x).strip().casefold() for x in value])
            elif op in {"contains", "not_contains"}:
                mask = normalized.str.contains(str(value).strip().casefold(), regex=False, na=False)
                if op == "not_contains":
                    mask = ~mask
            else:
                mask = normalized == str(value).strip().casefold()
                if op == "neq":
                    mask = ~mask
        else:
            numeric = _numeric(s, item.get("number_kind", "plain"))
            try:
                threshold = float(value)
            except (TypeError, ValueError) as exc:
                raise ToolPlanError("Numeric filter value must be a number") from exc
            mask = {"gt": numeric > threshold, "gte": numeric >= threshold, "lt": numeric < threshold, "lte": numeric <= threshold}[op]
        df = df.loc[mask.fillna(False)]
    return df


def _apply_period(df: pd.DataFrame, period: Any) -> tuple[pd.DataFrame, dict[str, Any]]:
    if not period:
        return df, {}
    if not isinstance(period, dict):
        raise ToolPlanError("period must be an object")
    col = _require_column(df, period.get("column"))
    window = resolve_period(period)
    start = pd.Timestamp(window["from"])
    end = pd.Timestamp(window["to"])
    if end < start:
        raise ToolPlanError("period.to precedes period.from")
    default_year = period.get("default_year")
    if default_year is None and "__sheet_year__" in df.columns:
        parsed = [
            parse_datetime_scalar(value, default_year=int(year) if pd.notna(year) else None)
            for value, year in zip(df[col], df["__sheet_year__"])
        ]
        dates = pd.to_datetime(pd.Series(parsed, index=df.index), errors="coerce")
    else:
        dates = to_datetime(df[col], default_year=default_year)
    valid = dates.dropna()
    if (valid.dt.year < 2000).any():
        raise ToolPlanError("Yearless dates need period.default_year or __sheet_year__ metadata")
    evidence = {
        "period": {"column": col, "from": start.date().isoformat(), "to": end.date().isoformat()},
        "data_date_min": valid.min().date().isoformat() if len(valid) else None,
        "data_date_max": valid.max().date().isoformat() if len(valid) else None,
        "unparseable_dates": int(dates.isna().sum()),
    }
    if valid.empty:
        raise ToolPlanError("No parseable dates in selected date column")
    if valid.max() < start or valid.min() > end:
        evidence["outside_data_range"] = True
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
    df = _load_tables(store, args)
    initial_rows = len(df)
    df = _apply_filters(df, args.get("filters"))
    filtered_rows = len(df)
    df, date_evidence = _apply_period(df, args.get("period"))
    evidence = {"source_tables": args["tables"], "loaded_rows": initial_rows, "rows_after_filters": filtered_rows,
                "rows_in_period": len(df), **date_evidence}
    source_cols = [c for c in ("__dm_table__", "__dm_row__", "__source_file__", "__sheet__") if c in df.columns]
    evidence["sample_source_rows"] = [
        _plain(record) for record in df[source_cols].head(5).to_dict("records")
    ]
    return df, evidence


def execute_tool(store: BusinessStore, plan: dict[str, Any]) -> dict[str, Any]:
    """Execute one whitelisted plan and return a compact result with provenance."""
    if not isinstance(plan, dict) or not isinstance(plan.get("args"), dict):
        raise ToolPlanError("Plan must contain an args object")
    tool = plan.get("tool")
    args = plan["args"]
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
        for col in cols:
            _require_column(df, col)
        limit = min(max(int(args.get("limit", 10)), 1), 30)
        records = df[cols].head(limit).where(pd.notna(df[cols].head(limit)), None).to_dict("records")
        return {"tool": tool, "value": _plain(records), "evidence": evidence}
    if tool == "aggregate":
        df, evidence = _base_query(store, args)
        if evidence.get("outside_data_range"):
            return {"tool": tool, "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
        metric = args.get("metric")
        if not isinstance(metric, dict):
            raise ToolPlanError("aggregate.metric must be an object")
        groups = args.get("group_by") or []
        if not isinstance(groups, list) or len(groups) > 2:
            raise ToolPlanError("group_by supports at most two columns")
        for col in groups:
            _require_column(df, col)
        if not groups:
            value = _aggregate(df, metric)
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
    raise ToolPlanError(f"Unsupported tool {tool!r}")
