"""Conservative quantity parsing after semantic role detection."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

from src.data.dm_helpers import to_qty


_PLACEHOLDERS = {"", "-", "—", "–", "nan", "none", "null"}
_AMBIGUOUS_SEPARATOR = re.compile(r"[+-]?\d{1,3}[.,]\d{3}")
_NON_QUANTITY = re.compile(r"%|\d\s*[/:]\s*\d")


def normalize_quantity_column(
    frame: pd.DataFrame, column: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse a verified quantity field, retaining source evidence on failure.

    A low parse rate leaves the original column untouched. Source identifiers are
    never considered by this function; the caller supplies a semantic candidate.
    """
    raw = frame[column]
    meaningful = raw.notna() & ~raw.astype("string").str.strip().str.casefold().isin(_PLACEHOLDERS).fillna(False)
    parsed = pd.to_numeric(to_qty(raw), errors="coerce")
    parsed = parsed.mask(raw.map(lambda value: isinstance(value, str) and bool(_NON_QUANTITY.search(value))))
    parsed = parsed.where(np.isfinite(parsed))
    parse_rate = float(parsed[meaningful].notna().mean()) if meaningful.any() else 0.0
    report: dict[str, Any] = {"parse_rate": round(parse_rate, 4)}
    if not meaningful.any() or parse_rate < 0.8:
        report["status"] = "insufficient_numeric_evidence"
        return frame, report

    failed = meaningful & parsed.isna()
    report["status"] = "parsed_with_errors" if failed.any() else "parsed"
    report["invalid_rows"] = [
        {
            "file": row.get("__source_file__"),
            "sheet": row.get("__sheet__"),
            "row": row.get("__source_row__"),
            "value": str(row[column]),
        }
        for _, row in frame.loc[failed].iterrows()
    ]
    uncertain = meaningful & raw.map(
        lambda value: isinstance(value, str) and bool(_AMBIGUOUS_SEPARATOR.fullmatch(value.strip()))
    )
    if uncertain.any():
        report["ambiguous_tokens"] = {
            str(token): int(count) for token, count in raw.loc[uncertain].value_counts().items()
        }

    result = frame.copy()
    observed = parsed.dropna()
    if ((observed % 1 == 0) & (observed >= -(2**63)) & (observed < 2**63)).all():
        result[column] = parsed.astype("Int64")
    else:
        result[column] = parsed.astype("Float64")
    return result, report
