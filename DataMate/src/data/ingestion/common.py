"""Source header and year helpers shared by CSV and Excel readers."""

from __future__ import annotations

import re
import unicodedata
from typing import Any


_YEAR_RE = re.compile(r"(202[0-9])")


def _extract_year(*names: str) -> int | None:
    for name in names:
        m = _YEAR_RE.search(name)
        if m:
            return int(m.group(1))
    return None


def _build_clean_columns(
    header_row: tuple[Any, ...],
    prev_row: tuple[Any, ...] | None,
    width: int,
) -> list[str]:
    cols: list[str] = []
    seen: dict[str, int] = {}
    used: set[str] = set()
    for i in range(width):
        raw = header_row[i] if i < len(header_row) else None
        if (raw is None or str(raw).strip() == "") and prev_row and i < len(prev_row):
            # Inherit vertically merged label from upper header row if unique
            up = prev_row[i]
            if isinstance(up, str) and up.strip():
                raw = up
        name = unicodedata.normalize("NFC", str(raw).strip()) if raw is not None and str(raw).strip() else f"col_{i}"
        base = name
        suffix = seen.get(base, 0)
        while name in used:
            suffix += 1
            name = f"{base}_{suffix}"
        seen[base] = suffix
        used.add(name)
        cols.append(name)
    return cols
