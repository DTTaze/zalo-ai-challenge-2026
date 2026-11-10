"""Recognize marketplace sales channels from source labels."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

import pandas as pd


def is_marketplace_channel(value: Any) -> bool:
    """Return true only for explicit marketplace labels, not similar words."""
    if pd.isna(value):
        return False
    lowered = " ".join(unicodedata.normalize("NFC", str(value)).strip().casefold().split())
    folded = "".join(
        char for char in unicodedata.normalize("NFD", lowered)
        if unicodedata.category(char) != "Mn"
    ).replace("đ", "d")
    return bool(re.search(
        r"\b(?:shopee|lazada|tiktok(?: shop)?|tiki|sendo)\b"
        r"|^san$|\b(?:san (?:tmdt|thuong mai dien tu|online)|ban qua san|qua san|kenh san)\b",
        folded,
    ))
