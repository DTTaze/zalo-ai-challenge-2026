"""CSV reader with physical-line provenance and safe identifier typing."""

from __future__ import annotations

import csv
import unicodedata
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.dm_helpers import is_summary_or_note_row
from src.data.ingestion.common import _build_clean_columns, _extract_year


def load_csv_clean(csv_path: Path) -> tuple[pd.DataFrame, int]:
    with csv_path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        rows: list[tuple[int, list[str]]] = []
        next_line = 1
        for row in reader:
            rows.append((next_line, row))
            next_line = reader.line_num + 1
    if not rows:
        empty = pd.DataFrame()
        empty.attrs["source"] = {"file": csv_path.name, "sheet": "csv"}
        empty.attrs["source_columns"] = []
        empty.attrs["removed_rows"] = []
        empty.attrs["source_row_audit"] = {
            "records_total": 0, "header_row": None, "kept": 0, "removed": 0, "unaccounted": 0,
        }
        return empty, 0
    raw_hdr = rows[0][1]
    width = max(len(row) for _, row in rows)
    cols = _build_clean_columns(tuple(raw_hdr), None, width)
    data_rows: list[list[Any]] = []
    dropped = 0
    source_rows = []
    removed_rows: list[dict[str, Any]] = []
    for source_row, r in rows[1:]:
        if len(raw_hdr) > 1 and r[:len(raw_hdr)] == raw_hdr and not any(cell.strip() for cell in r[len(raw_hdr):]):
            removed_rows.append({"row": source_row, "reason": "repeated_header"})
            continue
        if is_summary_or_note_row(r):
            if any(str(c).strip() for c in r):
                dropped += 1
                removed_rows.append({"row": source_row, "reason": "summary_or_note"})
            else:
                removed_rows.append({"row": source_row, "reason": "blank"})
            continue
        padded = r[:width] + [None] * max(0, width - len(r))
        # Convert empty strings to None for consistent null semantics with Excel/SQLite
        cleaned = [unicodedata.normalize("NFC", c.strip()) if c is not None and c.strip() != "" else None for c in padded]
        data_rows.append(cleaned)
        source_rows.append(source_row)

    df = pd.DataFrame(data_rows, columns=cols)
    # Infer numeric columns safely when 100% of non-null values are pure integers/floats
    for c in cols:
        non_null = df[c].dropna()
        if len(non_null) == 0:
            continue
        # Do not convert phone numbers / barcodes / leading-zero codes ('098...', '001') to int!
        if any(isinstance(v, str) and len(v) > 1 and v.startswith("0") and v.isdigit() for v in non_null):
            continue
        converted = pd.to_numeric(non_null, errors="coerce")
        if converted.notna().all():
            df[c] = pd.to_numeric(df[c], errors="coerce")

    year_hint = _extract_year(csv_path.stem)
    df["__source_file__"] = csv_path.name
    df["__source_row__"] = source_rows
    df["__sheet__"] = "csv"
    if year_hint is not None:
        df["__sheet_year__"] = year_hint
    df.attrs["source_columns"] = [
        {"position": index + 1, "header_row": 1, "raw_header": raw_hdr[index] if index < len(raw_hdr) else None, "column": name}
        for index, name in enumerate(cols)
    ]
    df.attrs["source"] = {"file": csv_path.name, "sheet": "csv"}
    df.attrs["removed_rows"] = removed_rows
    df.attrs["source_row_audit"] = {
        "records_total": len(rows), "header_row": rows[0][0],
        "kept": len(df), "removed": len(removed_rows),
        "unaccounted": len(rows) - 1 - len(df) - len(removed_rows),
    }
    return df, dropped
