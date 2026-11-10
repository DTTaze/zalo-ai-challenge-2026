"""Read-only value inspection and entity-resolution tools."""

from __future__ import annotations

import unicodedata
from typing import Any

import pandas as pd
from rapidfuzz import fuzz

from src.data.data_store import BusinessStore
from src.domain.tools.errors import ToolPlanError
from src.domain.tools.query_engine import _base_query, _require_column
from src.domain.tools.serialization import plain


def values_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    df, evidence = _base_query(store, args)
    col = _require_column(df, args.get("column"))
    counts = df[col].value_counts(dropna=False).head(min(int(args.get("limit", 25)), 50))
    return {"tool": "values", "value": [{"value": plain(k), "rows": int(v)} for k, v in counts.items()],
            "evidence": evidence}


def resolve_entity_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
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
    return {"tool": "resolve_entity", "value": candidates[: min(max(int(args.get("limit", 8)), 1), 20)],
            "evidence": evidence}


def lookup_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    df, evidence = _base_query(store, args)
    cols = args.get("columns") or []
    if not isinstance(cols, list) or not cols or len(cols) > 15:
        raise ToolPlanError("lookup.columns must contain 1 to 15 names")
    limit = min(max(int(args.get("limit", 10)), 1), 30)
    selected = pd.DataFrame({col: df[_require_column(df, col)].head(limit) for col in cols})
    records = selected.where(pd.notna(selected), None).to_dict("records")
    return {"tool": "lookup", "value": plain(records), "evidence": evidence}
