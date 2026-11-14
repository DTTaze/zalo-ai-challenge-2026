"""Aggregate, comparison, unit conversion, and signed-balance tools."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.unit_rules import is_base_quantity_header, unit_key
from src.domain.sanitizer import round_half_up
from src.domain.tools.base_quantity import base_quantities
from src.domain.tools.errors import ToolPlanError
from src.domain.tools.query_engine import (
    _aggregate, _base_query, _fold_series, _identity_series, _invalid_money_in_selection,
    _is_name_label_column, _numeric, _pick_canonical_label,
    _require_column, _unsupported_metric,
)
from src.domain.tools.serialization import plain as _plain


def aggregate_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    tool = 'aggregate'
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
            var_metric = var.get("metric") or metric
            reason = _unsupported_metric(store, {**merged, "metric": var_metric})
            if reason:
                return {"tool": tool, "value": None, "parts": parts + [{"value": None, "evidence": {"reason": reason}}],
                        "suggested_type": "unanswerable"}
            v_df, v_ev = _base_query(store, merged)
            if v_ev.get("outside_data_range"):
                return {"tool": tool, "value": None, "parts": parts + [{"value": None, "evidence": v_ev}],
                        "suggested_type": "unanswerable"}
            invalid = _invalid_money_in_selection(store, v_df, merged["tables"], var_metric, merged.get("join"))
            if invalid:
                return {"tool": tool, "value": None, "parts": parts + [{"value": None, "evidence": {**v_ev, **invalid}}],
                        "suggested_type": "unanswerable"}
            parts.append({"value": _aggregate(v_df, var_metric), "evidence": v_ev})
        values = [p["value"] for p in parts]
        variant_output = args.get("variant_output")
        if variant_output in {"max_period", "min_period"}:
            if not values or not all(isinstance(value, (int, float)) for value in values):
                raise ToolPlanError("variant_output period extreme requires numeric variant values")
            index = (max if variant_output == "max_period" else min)(
                range(len(values)), key=values.__getitem__,
            )
            variant = variants[index]
            label = variant.get("label")
            if not label and isinstance(variant.get("period"), dict):
                start = str(variant["period"].get("from") or "")
                match = pd.Series([start]).str.extract(r"^(\d{4})-(\d{1,2})-").iloc[0]
                if match.notna().all():
                    label = f"{int(match.iloc[1])}/{int(match.iloc[0])}"
            if not label:
                label = str(index + 1)
            return {
                "tool": tool, "value": label, "parts": parts,
                "evidence": {"selected_variant": index, "selected_value": values[index]},
            }
        return {"tool": tool, "value": values, "parts": parts}

    reason = _unsupported_metric(store, args)
    if reason:
        return {"tool": tool, "value": None, "suggested_type": "unanswerable", "evidence": {"reason": reason}}
    df, evidence = _base_query(store, args)
    if evidence.get("outside_data_range"):
        return {"tool": tool, "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
    invalid = _invalid_money_in_selection(store, df, args["tables"], metric, args.get("join"))
    if invalid:
        return {"tool": tool, "value": None, "evidence": {**evidence, **invalid},
                "suggested_type": "unanswerable"}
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
        sub_df["__dm_identity_group__"] = (
            _identity_series(sub_df[gcol]) if _is_name_label_column(gcol) else _fold_series(sub_df[gcol])
        )
        rows = []
        for fkey, part in sub_df.groupby("__dm_identity_group__", dropna=False, sort=False):
            disp = _pick_canonical_label(part[gcol]) if pd.notna(fkey) and fkey != "" else None
            rows.append({"group": {gcol: _plain(disp)}, "value": _aggregate(part, metric)})
        rows.sort(key=lambda row: row["value"] if isinstance(row["value"], (int, float)) else str(row["value"]),
                  reverse=args.get("sort", "desc") == "desc")
        value = rows
    else:
        rows = []
        for key, part in df.groupby(groups, dropna=False, sort=False):
            keys = key if isinstance(key, tuple) else (key,)
            rows.append({"group": {col: _plain(item) for col, item in zip(groups, keys)},
                         "value": _aggregate(part, metric)})
        rows.sort(key=lambda row: row["value"] if isinstance(row["value"], (int, float)) else str(row["value"]),
                  reverse=args.get("sort", "desc") == "desc")
        value = rows
    if groups:
        having = args.get("having")
        if having is not None:
            if not isinstance(having, dict) or having.get("op") not in {"gt", "gte", "lt", "lte", "eq"}:
                raise ToolPlanError("having must contain op gt|gte|lt|lte|eq and a numeric value")
            try:
                threshold = float(having.get("value"))
            except (TypeError, ValueError) as exc:
                raise ToolPlanError("having.value must be numeric") from exc
            operations = {
                "gt": lambda value: value > threshold,
                "gte": lambda value: value >= threshold,
                "lt": lambda value: value < threshold,
                "lte": lambda value: value <= threshold,
                "eq": lambda value: value == threshold,
            }
            value = [row for row in value if isinstance(row.get("value"), (int, float)) and operations[having["op"]](row["value"])]
        if args.get("group_result") == "count":
            value = len(value)
        else:
            raw_limit = args.get("limit")
            limit = 20 if raw_limit is None else int(raw_limit)
            value = value[: min(max(limit, 1), 100)]
    return {"tool": tool, "value": value, "evidence": evidence}

def convert_units_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    tool = 'convert_units'
    df, evidence = _base_query(store, args)
    if evidence.get("outside_data_range"):
        return {"tool": tool, "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
    if df.empty:
        raise ToolPlanError("No rows match the unit-conversion query")
    qty_col = _require_column(df, args.get("quantity_column"))
    if is_base_quantity_header(qty_col):
        raise ToolPlanError("Quantity column is already converted; use aggregate instead")
    if args.get("unit_conversion") is not None:
        if args.get("factor_column") or args.get("product_column") or args.get("unit_column"):
            raise ToolPlanError("unit_conversion cannot be combined with legacy conversion arguments")
        converted, unit_evidence = base_quantities(store, df, qty_col, args["unit_conversion"])
        evidence.update(unit_evidence)
        if len(unit_evidence["base_units"]) != 1:
            evidence["unanswerable_reason"] = "incompatible_base_units"
            return {"tool": tool, "value": None, "evidence": evidence,
                    "suggested_type": "unanswerable"}
        evidence["base_unit"] = unit_evidence["base_units"][0]
        value = round_half_up(float(converted.sum()), int(args.get("round_decimals", 2)))
        return {"tool": tool, "value": value, "evidence": evidence}
    quantities = _numeric(df[qty_col], "qty")
    if args.get("factor_column"):
        factor_col = _require_column(df, args["factor_column"])
        factors = _numeric(df[factor_col], "qty")
        evidence["unit_rule_source"] = factor_col
    else:
        if not args.get("product_column") or not args.get("unit_column"):
            raise ToolPlanError("convert_units needs factor_column or product_column and unit_column")
        product_col = _require_column(df, args["product_column"])
        unit_col = _require_column(df, args["unit_column"])
        rules = store.schema_manifest.get("unit_rules", {}).get("rules", [])
        lookup = {(unit_key(rule["product"]), unit_key(rule["unit"])): rule for rule in rules}
        matched = [lookup.get((unit_key(product), unit_key(unit))) for product, unit in
                   zip(df[product_col], df[unit_col])]
        missing = [i for i, rule in enumerate(matched) if rule is None]
        evidence["unit_rule_source"] = "README.md"
        if missing:
            evidence["unanswerable_reason"] = "missing_or_conflicting_unit_rule"
            evidence["missing_rule_rows"] = len(missing)
            evidence["missing_rule_examples"] = [
                {"product": str(df.iloc[i][product_col]), "unit": str(df.iloc[i][unit_col])}
                for i in missing[:5]
            ]
            return {"tool": tool, "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
        base_units = {unit_key(rule["base_unit"]) for rule in matched if rule is not None}
        if len(base_units) != 1:
            evidence["unanswerable_reason"] = "incompatible_base_units"
            evidence["base_units"] = sorted({rule["base_unit"] for rule in matched if rule is not None})
            return {"tool": tool, "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
        evidence["base_unit"] = matched[0]["base_unit"]
        evidence["readme_lines"] = sorted({line for rule in matched if rule is not None
                                           for line in rule.get("source_lines", [rule["source_line"]])})
        factors = pd.Series([rule["factor"] for rule in matched], index=df.index, dtype="float64")
    invalid = quantities.isna() | factors.isna() | factors.le(0)
    if invalid.any():
        evidence["unanswerable_reason"] = "invalid_unit_conversion_input"
        evidence["invalid_unit_rows"] = int(invalid.sum())
        evidence["invalid_unit_examples"] = [
            {
                "file": _plain(row.get("__source_file__")),
                "sheet": _plain(row.get("__sheet__")),
                "row": _plain(row.get("__source_row__")),
                "quantity": _plain(row[qty_col]),
                "factor": _plain(row[factor_col]) if args.get("factor_column") else _plain(factor),
            }
            for (_, row), factor in zip(df.loc[invalid].head(5).iterrows(), factors.loc[invalid].head(5))
        ]
        return {"tool": tool, "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
    value = round_half_up(float((quantities * factors).sum()), int(args.get("round_decimals", 2)))
    return {"tool": tool, "value": value, "evidence": evidence}

def balance_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    tool = 'balance'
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
        reason = _unsupported_metric(store, term_args)
        if reason:
            return {"tool": tool, "value": None, "parts": parts + [{"value": None, "evidence": {"reason": reason}}],
                    "suggested_type": "unanswerable"}
        df, evidence = _base_query(store, term_args)
        if evidence.get("outside_data_range"):
            raise ToolPlanError("Balance term lies wholly outside its data range")
        invalid = _invalid_money_in_selection(store, df, term_args["tables"], metric, term_args.get("join"))
        if invalid:
            return {"tool": tool, "value": None, "parts": parts + [{"value": None, "evidence": {**evidence, **invalid}}],
                    "suggested_type": "unanswerable"}
        amount = _aggregate(df, metric)
        if not isinstance(amount, (int, float)):
            raise ToolPlanError("Balance terms must produce numbers")
        total += term["sign"] * amount
        parts.append({"sign": term["sign"], "value": amount, "evidence": evidence})
    decimals = args.get("round_decimals", 0)
    if not isinstance(decimals, int) or decimals not in {0, 1, 2, 3, 4}:
        raise ToolPlanError("round_decimals must be 0 to 4")
    return {"tool": tool, "value": round_half_up(total, decimals), "parts": parts}


def _comparison_tool(store: BusinessStore, args: dict[str, Any], tool: str) -> dict[str, Any]:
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
        reason = _unsupported_metric(store, {**merged, "metric": metric})
        if reason:
            return {"tool": tool, "value": None, "parts": results + [{"value": None, "evidence": {"reason": reason}}],
                    "suggested_type": "unanswerable"}
        df, evidence = _base_query(store, merged)
        if evidence.get("outside_data_range"):
            return {"tool": tool, "value": None, "parts": results + [{"value": None, "evidence": evidence}],
                    "suggested_type": "unanswerable"}
        invalid = _invalid_money_in_selection(store, df, merged["tables"], metric, merged.get("join"))
        if invalid:
            return {"tool": tool, "value": None, "parts": results + [{"value": None, "evidence": {**evidence, **invalid}}],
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


def compare_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    return _comparison_tool(store, args, "compare")


def ratio_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    return _comparison_tool(store, args, "ratio")
