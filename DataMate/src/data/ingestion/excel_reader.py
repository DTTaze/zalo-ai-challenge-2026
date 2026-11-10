"""Excel worksheet reader with source-row and header provenance."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from src.data.dm_helpers import is_summary_or_note_row
from src.data.ingestion.common import _build_clean_columns, _extract_year


_BANNER_PREFIXES = ("sổ ", "bảng ", "danh sách ", "báo cáo ", "từ ngày ", "kỳ báo cáo", "trạng thái lọc")
_DATA_LIKE_RE = re.compile(
    r"^(?:ord|hd|bill|pn|pay|kh|sp|ncc|nv)\d+|^\d{1,2}[/.-]\d{1,2}(?:[/.-]\d{2,4})?$|^[+-]?\d+(?:[.,]\d+)?(?:đ|k|tr)?$",
    re.IGNORECASE,
)


def _is_header_candidate(row: tuple[Any, ...], max_non_empty: int) -> bool:
    non_empty = [c for c in row if c is not None and str(c).strip() != ""]
    if not non_empty:
        return False
    threshold = max(2, int(max_non_empty * 0.65)) if max_non_empty >= 3 else max_non_empty
    if len(non_empty) < threshold:
        return False
    # Every cell in a header row must be string-like and not look like a transaction ID / date / price
    for cell in non_empty:
        if not isinstance(cell, str):
            return False
        s = cell.strip()
        if len(s) > 65 or _DATA_LIKE_RE.match(s):
            return False
    if len(non_empty) == 1 and non_empty[0].strip().lower().startswith(_BANNER_PREFIXES):
        return False
    return True


def detect_excel_header_row(preview_rows: list[tuple[Any, ...]]) -> int:
    """Return 0-based index of the true column header row among top rows of an Excel sheet."""
    if not preview_rows:
        return 0
    max_non_empty = max(
        (sum(1 for c in r if c is not None and str(c).strip() != "") for r in preview_rows),
        default=0,
    )
    if max_non_empty == 0:
        return 0

    for idx, row in enumerate(preview_rows[:10]):
        if _is_header_candidate(row, max_non_empty):
            # Check if the immediately following row is a wider sub-header (2-level merged header)
            if idx + 1 < len(preview_rows):
                next_row = preview_rows[idx + 1]
                cur_cnt = sum(1 for c in row if c is not None and str(c).strip() != "")
                nxt_cnt = sum(1 for c in next_row if c is not None and str(c).strip() != "")
                if nxt_cnt > cur_cnt and _is_header_candidate(next_row, max_non_empty):
                    return idx + 1
            return idx
    return 0


def load_excel_sheet_clean(ws: Any, file_name: str, sheet_name: str) -> tuple[pd.DataFrame, int]:
    """Stream an openpyxl worksheet into a clean DataFrame, stripping banner & subtotal rows."""
    raw_rows = list(ws.iter_rows(values_only=True))
    if not raw_rows:
        empty = pd.DataFrame()
        empty.attrs["source"] = {"file": file_name, "sheet": sheet_name}
        empty.attrs["source_columns"] = []
        empty.attrs["removed_rows"] = []
        empty.attrs["source_row_audit"] = {
            "records_total": 0, "header_row": None, "kept": 0, "removed": 0, "unaccounted": 0,
        }
        return empty, 0

    hdr_idx = detect_excel_header_row(raw_rows[:12])
    hdr_row = raw_rows[hdr_idx]
    prev_row = raw_rows[hdr_idx - 1] if hdr_idx > 0 else None

    source_rows: list[int] = []
    removed_rows: list[dict[str, Any]] = [
        {"row": row + 1, "reason": "pre_header"} for row in range(hdr_idx)
    ]
    data_rows: list[tuple[Any, ...]] = []
    dropped_summary = 0
    max_width = len(hdr_row)

    for source_row, r in enumerate(raw_rows[hdr_idx + 1 :], hdr_idx + 2):
        if (
            any(cell is not None and str(cell).strip() for cell in hdr_row)
            and r[:len(hdr_row)] == hdr_row
            and not any(cell is not None and str(cell).strip() for cell in r[len(hdr_row):])
        ):
            removed_rows.append({"row": source_row, "reason": "repeated_header"})
            continue
        if is_summary_or_note_row(r):
            # Count non-blank summary rows
            if any(c is not None and str(c).strip() != "" for c in r):
                dropped_summary += 1
                removed_rows.append({"row": source_row, "reason": "summary_or_note"})
            else:
                removed_rows.append({"row": source_row, "reason": "blank"})
            continue
        data_rows.append(r)
        source_rows.append(source_row)
        if len(r) > max_width:
            max_width = len(r)

    # Trim trailing completely empty columns
    while max_width > 0:
        col_idx = max_width - 1
        has_hdr = col_idx < len(hdr_row) and hdr_row[col_idx] is not None and str(hdr_row[col_idx]).strip() != ""
        has_val = any(col_idx < len(r) and r[col_idx] is not None and str(r[col_idx]).strip() != "" for r in data_rows)
        if has_hdr or has_val:
            break
        max_width -= 1

    if max_width == 0:
        empty = pd.DataFrame()
        empty.attrs["source"] = {"file": file_name, "sheet": sheet_name}
        empty.attrs["source_columns"] = []
        empty.attrs["removed_rows"] = removed_rows
        empty.attrs["source_row_audit"] = {
            "records_total": len(raw_rows), "header_row": hdr_idx + 1,
            "kept": 0, "removed": len(removed_rows),
            "unaccounted": len(raw_rows) - 1 - len(removed_rows),
        }
        return empty, dropped_summary

    cols = _build_clean_columns(hdr_row, prev_row, max_width)
    trimmed_rows = [r[:max_width] + (None,) * max(0, max_width - len(r)) for r in data_rows]
    df = pd.DataFrame(trimmed_rows, columns=cols)

    year_hint = _extract_year(sheet_name, file_name)
    df["__source_file__"] = file_name
    df["__source_row__"] = source_rows
    df["__sheet__"] = sheet_name
    if year_hint is not None:
        df["__sheet_year__"] = year_hint
    df.attrs["source_columns"] = [
        {
            "position": index + 1,
            "header_row": hdr_idx + 1,
            "raw_header": str(hdr_row[index]) if index < len(hdr_row) and hdr_row[index] is not None else None,
            "column": name,
        }
        for index, name in enumerate(cols)
    ]
    df.attrs["source"] = {"file": file_name, "sheet": sheet_name}
    df.attrs["removed_rows"] = removed_rows
    df.attrs["source_row_audit"] = {
        "records_total": len(raw_rows), "header_row": hdr_idx + 1,
        "kept": len(df), "removed": len(removed_rows),
        "unaccounted": len(raw_rows) - 1 - len(df) - len(removed_rows),
    }
    return df, dropped_summary
