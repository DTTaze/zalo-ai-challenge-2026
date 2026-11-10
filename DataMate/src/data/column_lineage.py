"""Trace exported columns to source header candidates without inventing joins."""

from __future__ import annotations

from typing import Any

import pandas as pd


def attach_source_candidates(
    tables: dict[str, pd.DataFrame],
    manifest: dict[str, Any],
) -> None:
    """Annotate legacy projected columns with possible source headers.

    Exact source identity is known only when the loader itself supplies it.
    Public transforms can join, copy, or calculate fields, so a matching header
    is marked as a candidate rather than a verified one-to-one mapping.
    """
    sources = manifest.get("source", {})
    for table, frame in tables.items():
        details = manifest.get("tables", {}).get(table)
        if details is None:
            continue
        file_names = set(frame["Nguồn file"].dropna().astype(str)) if "Nguồn file" in frame else set()
        aliases = details.get("column_aliases", {})
        mapping = []
        for column in frame:
            source_names = {column, *(original for original, renamed in aliases.items() if renamed == column)}
            candidates = []
            for source in sources.values():
                location = source.get("source", {})
                if file_names and location.get("file") not in file_names:
                    continue
                for item in source.get("source_columns", []):
                    if item["column"] in source_names:
                        candidates.append({
                            "file": location.get("file"),
                            "sheet": location.get("sheet"),
                            "position": item["position"],
                            "header_row": item["header_row"],
                            "raw_header": item["raw_header"],
                        })
            mapping.append({
                "column": column,
                "source_candidates": candidates,
                "transform": "parse_money_or_derived" if column in details.get("money_columns", []) else "unknown",
                "status": "source_header_candidate" if candidates else "derived_or_unresolved",
            })
        details["column_mapping"] = mapping
