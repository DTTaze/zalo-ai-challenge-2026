"""Classify source payment labels without changing their original values."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

import pandas as pd


def _fold(value: Any) -> str:
    if pd.isna(value):
        return ""
    lowered = " ".join(unicodedata.normalize("NFC", str(value)).strip().casefold().split())
    return "".join(
        char for char in unicodedata.normalize("NFD", lowered)
        if unicodedata.category(char) != "Mn"
    ).replace("đ", "d")


def payment_method(value: Any) -> str | None:
    """Return a known method; leave unfamiliar labels unresolved."""
    method = _fold(value)
    if not method:
        return None
    if re.search(r"\bcod\b|\bthu ho\b", method):
        return "COD"
    if re.search(r"\b(?:ghi no|cong no|tra gop|mua chiu|debt|credit)\b|^no$", method):
        return "Ghi nợ"
    if re.search(r"\b(?:chuyen khoan|transfer)\b|^ck$", method):
        return "Chuyển khoản"
    if re.search(r"\b(?:tien mat|cash)\b|^tm$", method):
        return "Tiền mặt"
    if re.search(r"\b(?:ewallet|vi dien tu|momo|zalopay)\b", method):
        return "Ví điện tử"
    if re.search(r"\bcard\b|^the$", method):
        return "Thẻ"
    return None


def profile_payment_method(frame: pd.DataFrame, column: str) -> dict[str, Any]:
    """Summarize payment labels, retaining source addresses for unknown ones."""
    raw = frame[column]
    classified = raw.map(payment_method)
    empty = raw.isna() | raw.astype("string").str.strip().eq("").fillna(False)
    unknown = ~empty & classified.isna()
    examples = []
    for _, row in frame.loc[unknown].head(5).iterrows():
        examples.append({
            "value": str(row[column]),
            "file": row.get("__source_file__"),
            "sheet": row.get("__sheet__"),
            "row": row.get("__source_row__"),
        })
    return {
        "column": column,
        "counts": {method: int(classified.eq(method).sum()) for method in (
            "Ghi nợ", "COD", "Chuyển khoản", "Tiền mặt", "Ví điện tử", "Thẻ",
        )},
        "empty_rows": int(empty.sum()),
        "unknown_rows": int(unknown.sum()),
        "unknown_examples": examples,
    }
