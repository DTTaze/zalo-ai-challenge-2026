"""Evidence for possible code-key relationships in unfamiliar schemas."""

from __future__ import annotations

import unicodedata
from collections import Counter
from typing import Any

import pandas as pd


def _identifier(value: Any) -> str | None:
    if pd.isna(value):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    result = unicodedata.normalize("NFC", str(value)).strip()
    return result or None


def profile_key_relationships(
    tables: dict[str, pd.DataFrame], profiles: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Measure overlap and lookup uniqueness; never create a join automatically."""
    keys: dict[tuple[str, str, str], Counter[str]] = {}
    for table, frame in tables.items():
        for item in profiles.get(table, {}).get("profile", {}).get("join_key_candidates", []):
            column = item["column"]
            values = frame[column].map(_identifier).dropna()
            if not values.empty:
                keys[table, column, item["family"]] = Counter(values)

    candidates: list[dict[str, Any]] = []
    for (left_table, left_col, family), left_counts in keys.items():
        left_rows = sum(left_counts.values())
        for (right_table, right_col, right_family), right_counts in keys.items():
            if left_table == right_table or family != right_family:
                continue
            shared = left_counts.keys() & right_counts.keys()
            if len(shared) < 2:
                continue
            matched_rows = sum(left_counts[key] for key in shared)
            right_unique = all(count == 1 for count in right_counts.values())
            candidates.append({
                "left_table": left_table, "left_column": left_col,
                "right_table": right_table, "right_column": right_col,
                "key_family": family, "status": (
                    "many_to_one_candidate" if right_unique and len(left_counts) < left_rows
                    else "one_to_one_direction_unresolved" if right_unique
                    else "lookup_not_unique"
                ),
                "left_non_null_rows": left_rows,
                "matched_non_null_rows": matched_rows,
                "unmatched_non_null_rows": left_rows - matched_rows,
                "distinct_matching_keys": len(shared),
                "right_distinct_keys": len(right_counts),
                "right_repeated_keys": sum(count > 1 for count in right_counts.values()),
                "match_rate": round(matched_rows / left_rows, 6),
            })
    return sorted(candidates, key=lambda item: (
        item["left_table"], -item["match_rate"], -item["matched_non_null_rows"], item["right_table"],
    ))


def profile_order_relationships(
    tables: dict[str, pd.DataFrame], profiles: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Compatibility wrapper for existing callers of the order-only profiler."""
    return [item for item in profile_key_relationships(tables, profiles) if item["key_family"] == "order_id"]
