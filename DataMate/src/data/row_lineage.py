"""Check whether normalized tables still reference each ingested source row."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import pandas as pd


_SOURCE_COLUMNS = ("Nguồn file", "Nguồn sheet", "Dòng nguồn")


def audit_normalized_source_rows(
    source: dict[str, pd.DataFrame], normalized: dict[str, pd.DataFrame],
    accounted_rows: list[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Report source rows lacking a locator in the resulting tables.

    An unreferenced row may have been filtered, deduplicated, or used to enrich
    another table. The audit deliberately leaves that reason unresolved.
    """
    referenced: dict[tuple[str, str], set[int]] = defaultdict(set)
    accounted: dict[tuple[str, str], dict[int, str]] = defaultdict(dict)
    for item in accounted_rows or []:
        accounted[str(item["file"]), str(item["sheet"])][int(item["row"])] = str(item["reason"])
    for frame in normalized.values():
        if not set(_SOURCE_COLUMNS).issubset(frame.columns):
            continue
        locators = frame[list(_SOURCE_COLUMNS)].dropna()
        for (file_name, sheet_name), group in locators.groupby(
            ["Nguồn file", "Nguồn sheet"], dropna=False, sort=False,
        ):
            rows = pd.to_numeric(group["Dòng nguồn"], errors="coerce").dropna()
            referenced[str(file_name), str(sheet_name)].update(rows.astype("int64"))

    audit: dict[str, dict[str, Any]] = {}
    for table, frame in source.items():
        origin = frame.attrs.get("source", {})
        key = (str(origin.get("file", "")), str(origin.get("sheet", "")))
        if "__source_row__" not in frame:
            audit[table] = {"source_rows": len(frame), "referenced_rows": 0,
                            "unreferenced_rows": len(frame), "unreferenced_sample": [],
                            "status": "missing_source_locators"}
            continue
        rows = set(pd.to_numeric(frame["__source_row__"], errors="coerce").dropna().astype("int64"))
        missing = rows - referenced.get(key, set())
        explained = missing & accounted.get(key, {}).keys()
        unresolved = missing - explained
        reasons: dict[str, int] = {}
        for row in explained:
            reason = accounted[key][row]
            reasons[reason] = reasons.get(reason, 0) + 1
        audit[table] = {
            "source_rows": len(rows),
            "referenced_rows": len(rows) - len(missing),
            "unreferenced_rows": len(missing),
            "accounted_without_locator": reasons,
            "unresolved_rows": len(unresolved),
            "unresolved_sample": [int(row) for row in sorted(unresolved)[:20]],
            "status": "needs_reason" if unresolved else "accounted",
        }
    return audit
