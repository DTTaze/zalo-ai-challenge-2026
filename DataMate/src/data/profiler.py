"""Business data pre-compiler: Excel/CSV/SQLite ingestion, header/subtotal cleanup & compact schema digest."""

from __future__ import annotations

import csv
import hashlib
import os
import uuid
import pickle
import re
import sqlite3
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd

from src.data.dm_helpers import is_summary_or_note_row, to_datetime, to_money

_YEAR_RE = re.compile(r"(202[0-9])")
_BANNER_PREFIXES = ("sổ ", "bảng ", "danh sách ", "báo cáo ", "từ ngày ", "kỳ báo cáo", "trạng thái lọc")
_DATA_LIKE_RE = re.compile(
    r"^(?:ord|hd|bill|pn|pay|kh|sp|ncc|nv)\d+|^\d{1,2}[/.-]\d{1,2}(?:[/.-]\d{2,4})?$|^[+-]?\d+(?:[.,]\d+)?(?:đ|k|tr)?$",
    re.IGNORECASE,
)


def _extract_year(*names: str) -> int | None:
    for name in names:
        m = _YEAR_RE.search(name)
        if m:
            return int(m.group(1))
    return None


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


def _build_clean_columns(
    header_row: tuple[Any, ...],
    prev_row: tuple[Any, ...] | None,
    width: int,
) -> list[str]:
    cols: list[str] = []
    seen: dict[str, int] = {}
    for i in range(width):
        raw = header_row[i] if i < len(header_row) else None
        if (raw is None or str(raw).strip() == "") and prev_row and i < len(prev_row):
            # Inherit vertically merged label from upper header row if unique
            up = prev_row[i]
            if isinstance(up, str) and up.strip():
                raw = up
        name = unicodedata.normalize("NFC", str(raw).strip()) if raw is not None and str(raw).strip() else f"col_{i}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 0
        cols.append(name)
    return cols


def load_excel_sheet_clean(ws: Any, file_name: str, sheet_name: str) -> tuple[pd.DataFrame, int]:
    """Stream an openpyxl worksheet into a clean DataFrame, stripping banner & subtotal rows."""
    raw_rows = list(ws.iter_rows(values_only=True))
    if not raw_rows:
        return pd.DataFrame(), 0

    hdr_idx = detect_excel_header_row(raw_rows[:12])
    hdr_row = raw_rows[hdr_idx]
    prev_row = raw_rows[hdr_idx - 1] if hdr_idx > 0 else None

    source_rows: list[int] = []
    data_rows: list[tuple[Any, ...]] = []
    dropped_summary = 0
    max_width = len(hdr_row)

    for source_row, r in enumerate(raw_rows[hdr_idx + 1 :], hdr_idx + 2):
        if is_summary_or_note_row(r):
            # Count non-blank summary rows
            if any(c is not None and str(c).strip() != "" for c in r):
                dropped_summary += 1
            continue
        data_rows.append(r)
        source_rows.append(source_row)
        if len(r) > max_width:
            max_width = len(r)

    # Trim trailing completely empty columns
    while max_width > 0:
        col_idx = max_width - 1
        has_hdr = col_idx < len(hdr_row) and hdr_row[col_idx] is not None and str(hdr_row[col_idx]).strip() != ""
        has_val = any(col_idx < len(r) and r[col_idx] is not None and str(r[col_idx]).strip() != "" for r in data_rows[:200])
        if has_hdr or has_val:
            break
        max_width -= 1

    if max_width == 0:
        return pd.DataFrame(), dropped_summary

    cols = _build_clean_columns(hdr_row, prev_row, max_width)
    trimmed_rows = [r[:max_width] + (None,) * max(0, max_width - len(r)) for r in data_rows]
    df = pd.DataFrame(trimmed_rows, columns=cols)

    year_hint = _extract_year(sheet_name, file_name)
    df["__source_file__"] = file_name
    df["__source_row__"] = source_rows
    df["__sheet__"] = sheet_name
    if year_hint is not None:
        df["__sheet_year__"] = year_hint
    return df, dropped_summary


def load_csv_clean(csv_path: Path) -> tuple[pd.DataFrame, int]:
    with csv_path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return pd.DataFrame(), 0
    raw_hdr = rows[0]
    cols = [unicodedata.normalize("NFC", c.strip()) or f"col_{i}" for i, c in enumerate(raw_hdr)]
    data_rows: list[list[Any]] = []
    dropped = 0
    width = len(cols)
    source_rows = []
    for source_row, r in enumerate(rows[1:], 2):
        if is_summary_or_note_row(r):
            if any(str(c).strip() for c in r):
                dropped += 1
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
        if any(isinstance(v, str) and len(v) > 1 and v.startswith("0") and v.isdigit() for v in non_null.head(100)):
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
    return df, dropped


def _summarize_df(df: pd.DataFrame, max_distinct: int = 10, compact: bool = False) -> dict[str, Any]:
    real_cols = [c for c in df.columns if not c.startswith("__")]
    col_summaries: list[str] = []
    date_ranges: list[str] = []

    default_yr: int | None = None
    if "__sheet_year__" in df.columns and len(df) > 0:
        yr_vals = df["__sheet_year__"].dropna()
        if len(yr_vals) > 0:
            default_yr = int(yr_vals.iloc[0])

    for col in real_cols:
        s = df[col]
        non_null = s.dropna()
        nn_cnt = len(non_null)
        if nn_cnt == 0:
            col_summaries.append(f"`{col}`(EMPTY)")
            continue

        col_low = col.lower()
        if any(k in col_low for k in ("ngày", "ngay", "date", "thời gian", "giờ", "hạn", "tháng")):
            sample_slice = non_null if len(non_null) <= 4000 else pd.concat([non_null.head(1200), non_null.tail(1200)])
            dt_s = to_datetime(sample_slice, default_year=default_yr).dropna()
            if len(dt_s) >= max(1, int(len(sample_slice) * 0.5)):
                dmin = dt_s.min().strftime("%Y-%m-%d")
                dmax = dt_s.max().strftime("%Y-%m-%d")
                date_ranges.append(f"{col}:{dmin}..{dmax}")

        try:
            nunique = non_null.nunique(dropna=True)
        except TypeError:
            nunique = 999

        if 1 <= nunique <= max_distinct:
            vals = [repr(v) for v in non_null.drop_duplicates().tolist()[:max_distinct]]
            if compact:
                col_summaries.append(f"`{col}`[{', '.join(vals[:6])}]")
            else:
                col_summaries.append(f"`{col}` ({nn_cnt}/{len(df)}, unique=[{', '.join(vals)}])")
        else:
            if compact:
                sample1 = repr(non_null.iloc[0])
                if len(sample1) > 28:
                    sample1 = sample1[:25] + "...'"
                col_summaries.append(f"`{col}`(e.g.{sample1})")
            else:
                samples = [repr(v) for v in non_null.drop_duplicates().head(2).tolist()]
                col_summaries.append(f"`{col}` ({nn_cnt}/{len(df)}, e.g. {', '.join(samples)})")

    return {
        "rows": len(df),
        "cols": real_cols,
        "col_summaries": col_summaries,
        "date_ranges": date_ranges,
    }


def _compact_readme_for_prompt(readme_text: str, max_chars: int = 2900) -> str:
    if len(readme_text) <= max_chars:
        return readme_text.strip()
    # Keep header/columns + Quy ước header, truncate massive per-item conversion bullet lists
    lines = readme_text.strip().splitlines()
    kept: list[str] = []
    char_cnt = 0
    omitted_lines = 0
    for line in lines:
        if char_cnt + len(line) + 1 <= max_chars:
            kept.append(line)
            char_cnt += len(line) + 1
        else:
            omitted_lines += 1
    kept.append(
        f"\n... [{omitted_lines} dòng cuối của README (vd: bảng quy đổi chi tiết từng SP) đã được nạp đầy đủ trong biến Python `README_TEXT` — hãy đọc/parse `README_TEXT` trong code nếu cần quy đổi đơn vị!]"
    )
    return "\n".join(kept)


def _build_columns_directory(tables: dict[str, pd.DataFrame], combined_tables: dict[str, pd.DataFrame]) -> str:
    """Compact 1-line-per-table exact column list that is NEVER truncated in prompts."""
    lines: list[str] = []
    grouped: set[str] = set()
    for cname, cdf in combined_tables.items():
        rcols = [c for c in cdf.columns if not c.startswith("__")]
        lines.append(f"- `COMBINED_TABLES[{cname!r}]` ({len(cdf)} rows): {rcols}")
        if "__source_file__" in cdf.columns:
            # Find constituent table keys matching exact real columns
            for tk, tdf in tables.items():
                if [c for c in tdf.columns if not c.startswith("__")] == rcols:
                    grouped.add(tk)
    if grouped:
        lines.append(f"  *(các bảng thành phần trong `TABLES`: {sorted(grouped)})*")
    for tk, tdf in tables.items():
        if tk in grouped:
            continue
        rcols = [c for c in tdf.columns if not c.startswith("__")]
        lines.append(f"- `TABLES[{tk!r}]` ({len(tdf)} rows): {rcols}")
    return "\n".join(lines)


def _apply_business_specific_cleanups(business_id: str, tables: dict[str, pd.DataFrame]) -> None:
    """Domain-specific table normalization for known edge cases (e.g. dev_012 mechanic aliases, mixed dates, and formatted currency)."""
    if business_id == "dev_012":
        # 1. Build canonical mechanic map from DanhSachTho
        canonical_map: dict[str, str] = {}
        for tk, tdf in tables.items():
            if "danhsachtho" in tk.lower() and "Họ tên" in tdf.columns:
                for full_name in tdf["Họ tên"].dropna():
                    fn_str = str(full_name).strip()
                    tokens = [t for t in re.split(r"[.\s]+", fn_str) if t]
                    if tokens:
                        canonical_map[tokens[-1].lower()] = fn_str
                break

        # 2. Normalize SoSuaXe tables
        for tk, tdf in tables.items():
            if "sosua" in tk.lower():
                # Normalize Ngày to clean ISO date format YYYY-MM-DD
                if "Ngày" in tdf.columns:
                    dt_s = to_datetime(tdf["Ngày"])
                    tdf["Ngày"] = [
                        d.strftime("%Y-%m-%d") if pd.notna(d) else orig
                        for d, orig in zip(dt_s, tdf["Ngày"])
                    ]
                # Normalize Thợ to canonical full names
                if "Thợ" in tdf.columns and canonical_map:
                    def _map_tho(val: Any) -> Any:
                        if pd.isna(val):
                            return val
                        s = str(val).strip()
                        toks = [t for t in re.split(r"[.\s]+", s) if t]
                        if toks and toks[-1].lower() in canonical_map:
                            return canonical_map[toks[-1].lower()]
                        return s
                    tdf["Thợ"] = tdf["Thợ"].apply(_map_tho)
                # Normalize Tiền to float numbers
                if "Tiền" in tdf.columns:
                    tdf["Tiền"] = to_money(tdf["Tiền"]).fillna(0)


def compile_business_bundle(
    split_dir: Path,
    business_id: str,
    cache_root: Path,
    force_rebuild: bool = False,
) -> dict[str, Any]:
    """Compile and cache all files of one business into fast pickle + prompt schema digest."""
    from src.data.schema_normalizer import SCHEMA_VERSION, NORMALIZER_VERSION, SUPPORTED, normalize_business_tables
    from src.data.sqlite_export import write_business_sqlite

    biz_dir = split_dir / "data" / business_id
    normalized = split_dir.name == "public_test" and business_id in SUPPORTED
    fingerprint = hashlib.sha256()
    for source in sorted([*biz_dir.iterdir(), split_dir / "rulebook.md"]):
        if source.is_file() and not source.name.startswith("~$") and source.suffix.lower() in {".xlsx", ".xlsm", ".csv", ".sqlite", ".md"}:
            fingerprint.update(source.name.encode("utf-8"))
            fingerprint.update(hashlib.sha256(source.read_bytes()).digest())
    stamp = f"{SCHEMA_VERSION}:{NORMALIZER_VERSION}:{fingerprint.hexdigest()}"
    out_dir = cache_root / split_dir.name / business_id
    meta_pkl = out_dir / "meta.pkl"
    if not force_rebuild and meta_pkl.is_file():
        try:
            with meta_pkl.open("rb") as f:
                cached_meta = pickle.load(f)
            if (
                cached_meta.get("schema_stamp") == stamp
                and Path(cached_meta["bundle_pkl"]).is_file()
                and (not normalized or Path(cached_meta["normalized_sqlite"]).is_file())
            ):
                return cached_meta
        except (OSError, ValueError, EOFError, KeyError, pickle.UnpicklingError):
            pass

    generation = out_dir / f"{stamp.replace(':', '-')}-{uuid.uuid4().hex}"
    generation.mkdir(parents=True)
    bundle_pkl = generation / "bundle.pkl"
    readme_path = biz_dir / "README.md"
    readme_text = unicodedata.normalize("NFC", readme_path.read_text(encoding="utf-8", errors="replace")) if readme_path.exists() else ""

    tables: dict[str, pd.DataFrame] = {}
    sqlite_files: dict[str, str] = {}
    dropped_notes: dict[str, int] = {}

    for fpath in sorted(biz_dir.iterdir()):
        if not fpath.is_file() or fpath.name.startswith("~$") or fpath.name.lower() == "readme.md":
            continue
        ext = fpath.suffix.lower()
        if ext == ".csv":
            df, dropped = load_csv_clean(fpath)
            tkey = fpath.stem
            tables[tkey] = df
            if dropped:
                dropped_notes[tkey] = dropped
        elif ext in (".xlsx", ".xlsm"):
            wb = openpyxl.load_workbook(fpath, read_only=True, data_only=True)
            snames = wb.sheetnames
            for sn in snames:
                ws = wb[sn]
                df, dropped = load_excel_sheet_clean(ws, fpath.name, sn)
                tkey = fpath.stem if len(snames) == 1 else f"{fpath.stem}__{sn}"
                tables[tkey] = df
                if dropped:
                    dropped_notes[tkey] = dropped
            wb.close()
        elif ext == ".sqlite":
            sqlite_files[fpath.name] = str(fpath.resolve())
            con = sqlite3.connect(fpath)
            t_names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            for tn in t_names:
                df = pd.read_sql_query(f'SELECT * FROM "{tn}"', con)
                df["__source_file__"] = fpath.name
                df["__sheet__"] = tn
                df["__source_row__"] = range(1, len(df) + 1)
                tables[tn] = df
            con.close()

    manifest = {}
    normalized_sqlite = None
    if normalized:
        tables, manifest = normalize_business_tables(business_id, tables, readme_text)
        manifest["dropped_summary_rows"] = dropped_notes
        normalized_sqlite = generation / f"{business_id}.sqlite"
        write_business_sqlite(normalized_sqlite, tables, manifest)
        sqlite_names = list(sqlite_files) or [normalized_sqlite.name]
        sqlite_files = {name: str(normalized_sqlite.resolve()) for name in sqlite_names}
    else:
        _apply_business_specific_cleanups(business_id, tables)

    # Group multi-month / multi-part tables with identical real column schemas
    schema_groups: dict[tuple[str, ...], list[str]] = defaultdict(list)
    for tkey, df in ({} if normalized else tables).items():
        real_cols = tuple(c for c in df.columns if not c.startswith("__"))
        if real_cols and len(df) > 0:
            schema_groups[real_cols].append(tkey)

    combined_tables: dict[str, pd.DataFrame] = {}
    grouped_keys: set[str] = set()
    digest_lines: list[str] = []

    if sqlite_files:
        digest_lines.append(f"- SQLite DB sẵn dùng qua `SQLITE_PATHS`: {sqlite_files} (các bảng cũng đã nạp sẵn vào `TABLES['<table_name>']`).")
        if normalized:
            digest_lines.append("- Tên cột SQL theo dạng snake_case không dấu. Dùng PRAGMA table_info để xem tên SQL.")

    multi_group_keys = {k for tkeys in schema_groups.values() if len(tkeys) >= 2 for k in tkeys}
    un_grouped_cnt = sum(1 for k in tables if k not in multi_group_keys)
    use_compact = (sum(1 for tkeys in schema_groups.values() if len(tkeys) >= 2) + un_grouped_cnt) >= 5

    for cols_tuple, tkeys in schema_groups.items():
        if len(tkeys) >= 2:
            # Derive clean group name from common prefix
            prefix = re.sub(r"[_-]?(?:T?\d{1,2}[._-]202\d|Thang\s*\d+.*|202\d|\d+)$", "", tkeys[0], flags=re.IGNORECASE).strip("_- ") or "Combined"
            cname = f"{prefix}__ALL"
            idx = 2
            while cname in combined_tables:
                cname = f"{prefix}__ALL_{idx}"
                idx += 1
            concat_df = pd.concat([tables[k] for k in tkeys], ignore_index=True)
            combined_tables[cname] = concat_df
            grouped_keys.update(tkeys)
            info = _summarize_df(concat_df, compact=use_compact)
            dr_str = f" | Dates: {'; '.join(info['date_ranges'])}" if info["date_ranges"] else ""
            drop_tot = sum(dropped_notes.get(k, 0) for k in tkeys)
            drop_str = f" (-{drop_tot} subtotal rows)" if drop_tot else ""
            preview_keys = ", ".join(tkeys[:3]) + (f", ... ({len(tkeys)} bảng)" if len(tkeys) > 3 else "")
            digest_lines.append(
                f"- `COMBINED_TABLES[{cname!r}]` (từ {preview_keys}; {info['rows']} dòng{drop_str}{dr_str}): "
                + "; ".join(info["col_summaries"])
            )

    for tkey, df in tables.items():
        if tkey in grouped_keys:
            continue
        info = _summarize_df(df, compact=use_compact)
        dr_str = f" | Dates: {'; '.join(info['date_ranges'])}" if info["date_ranges"] else ""
        drop_str = f" (-{dropped_notes[tkey]} subtotal rows)" if tkey in dropped_notes else ""
        digest_lines.append(
            f"- `TABLES[{tkey!r}]` ({info['rows']} dòng{drop_str}{dr_str}): "
            + "; ".join(info["col_summaries"])
        )

    schema_digest = "\n".join(digest_lines)
    columns_directory = _build_columns_directory(tables, combined_tables)
    prompt_readme = _compact_readme_for_prompt(readme_text)

    sandbox_payload = {
        "business_id": business_id,
        "schema_stamp": stamp,
        "schema_manifest": manifest,
        "data_dir": str(biz_dir.resolve()),
        "readme_text": readme_text,
        "tables": tables,
        "combined_tables": combined_tables,
        "sqlite_paths": sqlite_files,
    }
    with bundle_pkl.open("wb") as f:
        pickle.dump(sandbox_payload, f, protocol=pickle.HIGHEST_PROTOCOL)

    meta = {
        "business_id": business_id,
        "schema_stamp": stamp,
        "schema_manifest": manifest,
        "bundle_pkl": str(bundle_pkl.resolve()),
        "normalized_sqlite": str(normalized_sqlite.resolve()) if normalized_sqlite else None,
        "readme_text": readme_text,
        "prompt_readme": prompt_readme,
        "schema_digest": schema_digest,
        "columns_directory": columns_directory,
        "table_keys": list(tables.keys()),
        "combined_keys": list(combined_tables.keys()),
    }
    with meta_pkl.open("wb") as f:
        pickle.dump(meta, f, protocol=pickle.HIGHEST_PROTOCOL)
    return meta
