"""Ranking tool for customers, items, staff, and general entities."""

from __future__ import annotations

import unicodedata
from typing import Any

import pandas as pd

from src.data.data_store import BusinessStore
from src.domain.tools.errors import ToolPlanError
from src.domain.tools.query_engine import (
    _WALKIN_CUSTOMER_FOLDED, _SERVICE_FEE_FOLDED, _aggregate, _base_query,
    _fold_series, _identity_series, _invalid_money_in_selection, _is_name_label_column,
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

    invalid = _invalid_money_in_selection(store, df, args["tables"], metric, args.get("join"))
    if invalid:
        return {"tool": "rank", "value": None, "evidence": {**evidence, **invalid},
                "suggested_type": "unanswerable"}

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
        name_entity = entity_type in {"customer", "item", "staff"} or _is_name_label_column(entity_col)
        sub_df["__dm_entity_key__"] = (
            _identity_series(sub_df[entity_col]) if name_entity else _fold_series(sub_df[entity_col])
        )
        for fkey, part in sub_df.groupby("__dm_entity_key__", dropna=False, sort=False):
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
