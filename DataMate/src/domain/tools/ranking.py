"""Ranking tool for customers, items, staff, and general entities."""

from __future__ import annotations

import unicodedata
from typing import Any

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.toppings import ToppingDataError, split_toppings
from src.domain.tools.base_quantity import base_quantities
from src.domain.tools.errors import ToolDataError, ToolPlanError
from src.domain.tools.query_engine import (
    _WALKIN_CUSTOMER_FOLDED, _SERVICE_FEE_FOLDED, _aggregate, _base_query,
    _fold_series, _identity_series, _invalid_money_in_selection, _is_name_label_column, _numeric,
    _pick_canonical_label, _require_column, _unsupported_metric,
)
from src.domain.tools.serialization import plain as _plain


def rank_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    reason = _unsupported_metric(store, args)
    if reason:
        return {"tool": "rank", "value": None, "evidence": {"reason": reason}, "suggested_type": "unanswerable"}
    df, evidence = _base_query(store, args)
    if evidence.get("outside_data_range"):
        return {"tool": "rank", "value": None, "evidence": evidence, "suggested_type": "unanswerable"}
    return rank_frame(store, df, evidence, args)


def rank_frame(
    store: BusinessStore, df: pd.DataFrame, evidence: dict[str, Any], args: dict[str, Any],
) -> dict[str, Any]:
    """Rank an already selected frame, preserving the shared entity rules."""
    entity_col = _require_column(df, args.get("entity_col"))
    entity_type = args.get("entity_type", "general")
    metric = args.get("metric")
    if not isinstance(metric, dict):
        raise ToolPlanError("rank requires a metric object")

    code_col = args.get("code_col")
    if entity_type == "customer" and "Định danh khách" in df:
        code_col = "Định danh khách"
    if entity_type == "customer" and not code_col:
        code_col = df.attrs.get("column_aliases", {}).get("ma_khach_hang")
    if code_col:
        code_col = _require_column(df, code_col)
    if entity_type == "customer" and {"Là khách lẻ", "Định danh khách"}.issubset(df.columns):
        df = df.loc[df["Là khách lẻ"].eq(0)]
    if entity_type == "item" and "Là mặt hàng" in df:
        df = df.loc[df["Là mặt hàng"].eq(1)]
    if entity_type == "customer" and code_col:
        codes = df[code_col].astype("string").str.strip()
        missing = codes.isna() | codes.str.casefold().isin({"", "nan", "none", "null", "-"}).fillna(False)
        evidence["excluded_uncoded_customer_rows"] = int(missing.sum())
        df = df.loc[~missing]
    else:
        df = df[df[entity_col].notna() & (df[entity_col].astype(str).str.strip() != "")]
    if not df.empty:
        ent_folded = _fold_series(df[entity_col])
        if entity_type == "customer":
            df = df[~ent_folded.isin(_WALKIN_CUSTOMER_FOLDED)]
        elif entity_type == "item":
            df = df[~ent_folded.isin(_SERVICE_FEE_FOLDED)]
    topping_spec = args.get("topping_split")
    if topping_spec is not None:
        if entity_type != "item" or not isinstance(topping_spec, dict):
            raise ToolPlanError("topping_split requires item ranking and a column mapping")
        if not all(isinstance(topping_spec.get(key), str) and topping_spec[key]
                   for key in ("product_column", "quantity_column", "amount_column")):
            raise ToolPlanError("topping_split requires product_column, quantity_column, amount_column")
        product_col = _require_column(df, topping_spec["product_column"])
        if product_col != entity_col:
            raise ToolPlanError("topping_split product_column must match the ranked item column")
        quantity_col = _require_column(df, topping_spec["quantity_column"])
        amount_col = _require_column(df, topping_spec["amount_column"])
        try:
            df = split_toppings(df, product_col, quantity_col, amount_col)
        except ToppingDataError as error:
            row = error.row
            raise ToolDataError(error.reason, {"topping_source": {
                "file": _plain(row.get("__source_file__")), "sheet": _plain(row.get("__sheet__")),
                "row": _plain(row.get("__source_row__")),
                "product": _plain(row.get(product_col)), "amount": _plain(row.get(amount_col)),
            }}) from error
        evidence.update(df.attrs["topping_expansion"])
        if code_col:
            df.loc[df["Loại mục"].eq("Topping"), code_col] = pd.NA
    conversion = metric.get("unit_conversion")
    if conversion is not None:
        if entity_type != "item" or metric.get("op") != "sum" or metric.get("number_kind") != "qty":
            raise ToolPlanError("unit_conversion requires item ranking by summed quantity")
        if not isinstance(conversion, dict) or _require_column(df, conversion.get("product_column")) != entity_col:
            raise ToolPlanError("unit_conversion product_column must match the ranked item column")
        if not df.empty:
            quantity_col = _require_column(df, metric.get("column"))
            converted, unit_evidence = base_quantities(store, df, quantity_col, conversion)
            df = df.copy()
            df["__dm_rank_base_quantity__"] = converted
            evidence.update(unit_evidence)
        metric = {**metric, "column": "__dm_rank_base_quantity__"}
    invalid = _invalid_money_in_selection(store, df, args["tables"], metric, args.get("join"))
    if invalid:
        return {"tool": "rank", "value": None, "evidence": {**evidence, **invalid},
                "suggested_type": "unanswerable"}
    if metric.get("op") in {"sum", "avg", "min", "max"} and metric.get("number_kind") == "qty" and not df.empty:
        quantity_col = _require_column(df, metric.get("column"))
        missing = _numeric(df[quantity_col], "qty").isna()
        if missing.any():
            source_cols = [col for col in ("__source_file__", "__sheet__", "__source_row__", "__dm_row__") if col in df]
            examples = df.loc[missing, [*source_cols, quantity_col]].head(5)
            evidence.update({
                "unanswerable_reason": "invalid_quantity_values",
                "invalid_quantity_rows": int(missing.sum()),
                "invalid_quantity_examples": [_plain(record) for record in examples.to_dict("records")],
            })
            return {"tool": "rank", "value": None, "evidence": evidence, "suggested_type": "unanswerable"}

    if df.empty:
        out_fmt = args.get("output_format", "list")
        cols = args.get("table_columns") or ["entity", "metric"]
        return {"tool": "rank", "value": [] if out_fmt == "list" else {"columns": cols, "rows": []}, "evidence": evidence}

    rows = []
    sub_df = df.copy()
    name_entity = entity_type in {"customer", "item", "staff"} or _is_name_label_column(entity_col)
    sub_df["__dm_entity_key__"] = (
        _identity_series(sub_df[entity_col]) if name_entity else _fold_series(sub_df[entity_col])
    )
    if code_col:
        codes = sub_df[code_col].astype("string").str.strip()
        codes = codes.mask(codes.str.casefold().isin({"", "nan", "none", "null", "-"}))
        candidate_codes = {
            key: set(part[code_col].astype("string").str.strip().dropna())
            for key, part in sub_df.loc[codes.notna()].groupby("__dm_entity_key__", sort=False)
        }
        resolved_codes = codes.copy()
        missing_codes = codes.isna()
        for key in sub_df.loc[missing_codes, "__dm_entity_key__"].dropna().unique():
            candidates = candidate_codes.get(key, set())
            if len(candidates) > 1:
                raise ToolDataError("ambiguous_missing_entity_code", {
                    "entity": _pick_canonical_label(sub_df.loc[sub_df["__dm_entity_key__"].eq(key), entity_col]),
                    "candidate_codes": sorted(candidates),
                })
            if candidates:
                resolved_codes.loc[missing_codes & sub_df["__dm_entity_key__"].eq(key)] = next(iter(candidates))
        evidence["missing_code_rows"] = int(missing_codes.sum())
        evidence["resolved_missing_code_rows"] = int((missing_codes & resolved_codes.notna()).sum())
    else:
        resolved_codes = pd.Series(pd.NA, index=sub_df.index, dtype="string")
    sub_df["__dm_rank_key__"] = [
        f"code:{code}" if pd.notna(code) else f"name:{name}"
        for code, name in zip(resolved_codes, sub_df["__dm_entity_key__"])
    ]
    for _, part in sub_df.groupby("__dm_rank_key__", sort=False):
        group_codes = resolved_codes.loc[part.index].dropna()
        ent_val = _pick_canonical_label(part[entity_col])
        if ent_val is None and entity_type == "customer" and not group_codes.empty:
            ent_val = str(group_codes.iloc[0])
        val = _aggregate(part, metric)
        tie_code = str(group_codes.iloc[0]) if not group_codes.empty else unicodedata.normalize("NFC", str(ent_val)).casefold()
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
