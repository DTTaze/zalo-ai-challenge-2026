"""Shared, conservative classification of source order status labels."""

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


def order_status(value: Any) -> str | None:
    """Return a known status, leaving unfamiliar nonempty labels unresolved."""
    status = _fold(value)
    if not status:
        return None
    if re.search(r"\b(?:huy|cancel|void)|khong giao duoc", status):
        return "huỷ"
    if re.search(r"tra (?:hang|lai|may)|^khach tra$|khach mang tra|returned|return|doi tra|hoan (?:hang|tra)|hang tra ve", status):
        return "trả hàng"
    if re.search(r"dang giao|cho giao|dang van chuyen|dang ship|dang xu ly|shipping|delivering|in.transit|chua giao", status):
        return "đang giao"
    if re.search(r"hoan thanh|hoan tat|thanh cong|completed|complete|delivered|fulfilled|paid|da giao|da ban|da xu ly|da lay|da xong|^xong$|^ok$|^done$|^success$", status):
        return "hoàn thành"
    return None


def profile_order_status(frame: pd.DataFrame, column: str) -> dict[str, Any]:
    """Summarize classified, empty, and unresolved source labels."""
    raw = frame[column]
    classified = raw.map(order_status)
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
        "counts": {status: int(classified.eq(status).sum()) for status in (
            "hoàn thành", "đang giao", "huỷ", "trả hàng"
        )},
        "empty_rows": int(empty.sum()),
        "unknown_rows": int(unknown.sum()),
        "unknown_examples": examples,
    }
