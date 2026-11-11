"""Business data pre-compiler: Excel/CSV/SQLite ingestion, header/subtotal cleanup & compact schema digest."""

from __future__ import annotations

import hashlib
import os
import uuid
import pickle
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd

from src.data.dm_helpers import to_datetime, to_money
from src.data.ingestion.common import _build_clean_columns, _extract_year
from src.data.ingestion.csv_reader import load_csv_clean
from src.data.ingestion.excel_reader import _is_header_candidate, detect_excel_header_row, load_excel_sheet_clean
from src.data.ingestion.sqlite_reader import load_sqlite_tables


_FRAGMENT_SHEET_RE = re.compile(
    r"^(?:(?:t|thang|month|m)[_\s.-]*0?[1-9]|(?:t|thang|month|m)[_\s.-]*1[0-2])"
    r"(?:[_\s.-]*20\d{2})?$|^20\d{2}(?:[_\s.-]*(?:0?[1-9]|1[0-2]))?$"
    r"|^(?:part|phan|sheet)[_\s.-]*\d+$",
    re.IGNORECASE,
)


def _fragment_family(table_key: str, frame: pd.DataFrame) -> str | None:
    """Recognize period/part fragments; equal headers alone do not prove a union."""
    source_file = frame.attrs.get("source", {}).get("file")
    if not source_file and "__source_file__" in frame and not frame.empty:
        source_file = str(frame["__source_file__"].iloc[0])
    stem = Path(source_file).stem if source_file else table_key.split("__", 1)[0]
    if "__" in table_key:
        sheet = frame.attrs.get("source", {}).get("sheet") or table_key.split("__", 1)[1]
        folded = "".join(
            char for char in unicodedata.normalize("NFD", str(sheet).casefold())
            if unicodedata.category(char) != "Mn"
        )
        if not _FRAGMENT_SHEET_RE.fullmatch(folded):
            return None
    elif not re.search(r"[_-](?:20\d{2}|\d+)$", stem):
        return None
    family = re.sub(r"(?:[_-](?:20\d{2}|\d+))$", "", stem)
    return family.strip("_- ") or None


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


def _build_columns_directory(
    tables: dict[str, pd.DataFrame],
    combined_tables: dict[str, pd.DataFrame],
    combined_sources: dict[str, list[str]] | None = None,
) -> str:
    """Compact 1-line-per-table exact column list that is NEVER truncated in prompts."""
    lines: list[str] = []
    grouped: set[str] = set()
    for cname, cdf in combined_tables.items():
        rcols = [c for c in cdf.columns if not c.startswith("__")]
        lines.append(f"- `COMBINED_TABLES[{cname!r}]` ({len(cdf)} rows): {rcols}")
        grouped.update((combined_sources or {}).get(cname, []))
    if grouped:
        lines.append(f"  *(các bảng thành phần trong `TABLES`: {sorted(grouped)})*")
    for tk, tdf in tables.items():
        if tk in grouped:
            continue
        rcols = [c for c in tdf.columns if not c.startswith("__")]
        lines.append(f"- `TABLES[{tk!r}]` ({len(tdf)} rows): {rcols}")
    return "\n".join(lines)


def _normalize_workshop_tables(tables: dict[str, pd.DataFrame]) -> None:
    """Prepare workshop fields when the source schema identifies their roles."""
    mechanics = [
        frame for frame in tables.values()
        if "Họ tên" in frame and "Thợ" not in frame
    ]
    canonical: dict[str, set[str]] = defaultdict(set)
    for frame in mechanics:
        for full_name in frame["Họ tên"].dropna():
            name = str(full_name).strip()
            tokens = [token for token in re.split(r"[.\s]+", name) if token]
            if tokens:
                canonical[tokens[-1].casefold()].add(name)
    unambiguous = {key: next(iter(names)) for key, names in canonical.items() if len(names) == 1}

    for frame in tables.values():
        if not {"Thợ", "Ngày", "Tiền"}.issubset(frame):
            continue
        parsed_dates = to_datetime(frame["Ngày"])
        frame["Ngày"] = [
            date.strftime("%Y-%m-%d") if pd.notna(date) else raw
            for date, raw in zip(parsed_dates, frame["Ngày"])
        ]
        if unambiguous:
            def full_name(value: Any) -> Any:
                if pd.isna(value):
                    return value
                text = str(value).strip()
                if text in unambiguous.values():
                    return text
                tokens = [token for token in re.split(r"[.\s]+", text) if token]
                return unambiguous.get(tokens[-1].casefold(), text) if tokens else text

            frame["Thợ"] = frame["Thợ"].map(full_name)
        frame["Tiền"] = to_money(frame["Tiền"])


def compile_business_bundle(
    split_dir: Path,
    business_id: str,
    cache_root: Path,
    force_rebuild: bool = False,
    *,
    normalization_mode: str = "common",
) -> dict[str, Any]:
    """Compile and cache all files of one business into fast pickle + prompt schema digest."""
    from src.data.common_normalizer import COMMON_VERSION, normalize_common_tables
    from src.data.unit_rules import parse_readme_unit_rules
    from src.data.column_lineage import attach_source_candidates
    from src.data.row_lineage import audit_normalized_source_rows
    from src.data.schema_normalizer import SCHEMA_VERSION, NORMALIZER_VERSION, normalize_business_tables
    from src.data.sqlite_export import write_business_sqlite

    biz_dir = split_dir / "data" / business_id
    if normalization_mode not in {"common", "legacy_public_export"}:
        raise ValueError(f"Unsupported normalization mode: {normalization_mode}")
    normalized = normalization_mode == "legacy_public_export"
    fingerprint = hashlib.sha256()
    for source in sorted([*biz_dir.iterdir(), split_dir / "rulebook.md", split_dir / "calendar.csv"]):
        if source.is_file() and not source.name.startswith("~$") and source.suffix.lower() in {".xlsx", ".xlsm", ".csv", ".sqlite", ".md"}:
            fingerprint.update(source.name.encode("utf-8"))
            with source.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256")
            fingerprint.update(digest.digest())
    mode_version = f"legacy-{NORMALIZER_VERSION}" if normalized else f"common-{COMMON_VERSION}"
    stamp = f"{normalization_mode}:{SCHEMA_VERSION}:{mode_version}:{fingerprint.hexdigest()}"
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
    collided_keys: set[str] = set()
    sqlite_files: dict[str, str] = {}
    dropped_notes: dict[str, int] = {}

    def insert_table(proposed: str, frame: pd.DataFrame, source_name: str) -> str:
        key = proposed
        if key in tables:
            collided_keys.add(key)
            suffix = re.sub(r"[^A-Za-z0-9]+", "_", source_name).strip("_")
            key = f"{proposed}__{suffix}"
            number = 2
            while key in tables:
                key = f"{proposed}__{suffix}_{number}"
                number += 1
            collided_keys.add(key)
        tables[key] = frame
        return key

    for fpath in sorted(biz_dir.iterdir()):
        if not fpath.is_file() or fpath.name.startswith("~$") or fpath.name.lower() == "readme.md":
            continue
        ext = fpath.suffix.lower()
        if ext == ".csv":
            df, dropped = load_csv_clean(fpath)
            tkey = insert_table(fpath.stem, df, fpath.name)
            if dropped:
                dropped_notes[tkey] = dropped
        elif ext in (".xlsx", ".xlsm"):
            wb = openpyxl.load_workbook(fpath, read_only=True, data_only=True)
            snames = wb.sheetnames
            for sn in snames:
                ws = wb[sn]
                df, dropped = load_excel_sheet_clean(ws, fpath.name, sn)
                proposed = fpath.stem if len(snames) == 1 else f"{fpath.stem}__{sn}"
                tkey = insert_table(proposed, df, fpath.name)
                if dropped:
                    dropped_notes[tkey] = dropped
            wb.close()
        elif ext == ".sqlite":
            sqlite_files[fpath.name] = str(fpath.resolve())
            for tn, df in load_sqlite_tables(fpath):
                insert_table(tn, df, fpath.name)

    manifest = {}
    normalized_sqlite = None
    if normalized:
        source_tables = tables.copy()
        source_provenance = {
            name: {
                "source": frame.attrs.get("source", {}),
                "source_columns": frame.attrs.get("source_columns", []),
                "removed_rows": frame.attrs.get("removed_rows", []),
                "source_row_audit": frame.attrs.get("source_row_audit", {}),
            }
            for name, frame in tables.items()
        }
        tables, manifest = normalize_business_tables(business_id, tables, readme_text)
        manifest["normalization_row_audit"] = audit_normalized_source_rows(
            source_tables, tables,
            manifest.get("sales_reconciliation", {}).get("excluded_rows", [])
            + manifest.get("pos_reconciliation", {}).get("excluded_rows", [])
            + manifest.get("enrichment_source_rows", []),
        )
        for name, provenance in source_provenance.items():
            manifest["source"].setdefault(name, {}).update(provenance)
        attach_source_candidates(tables, manifest)
        manifest["dropped_summary_rows"] = dropped_notes
        normalized_sqlite = generation / f"{business_id}.sqlite"
        write_business_sqlite(normalized_sqlite, tables, manifest)
        sqlite_names = list(sqlite_files) or [normalized_sqlite.name]
        sqlite_files = {name: str(normalized_sqlite.resolve()) for name in sqlite_names}
    else:
        tables, manifest = normalize_common_tables(tables)
        manifest["unit_rules"] = parse_readme_unit_rules(readme_text)
        manifest["dropped_summary_rows"] = dropped_notes
        _normalize_workshop_tables(tables)
        for table, frame in tables.items():
            manifest["tables"][table]["columns"] = {
                col: {"dtype": str(frame[col].dtype), "null_count": int(frame[col].isna().sum())}
                for col in frame if not col.startswith("__")
            }

    # Group multi-month / multi-part tables with identical real column schemas
    schema_groups: dict[tuple[str, tuple[str, ...]], list[str]] = defaultdict(list)
    for tkey, df in ({} if normalized else tables).items():
        if tkey in collided_keys:
            continue
        # Source column order and entirely empty extra columns do not change
        # a fragment. Use pre-parse emptiness: an invalid money cell may become
        # null after parsing but its source column still has evidence to retain.
        source_empty = set(manifest["tables"][tkey]["empty_columns"])
        real_cols = tuple(sorted(
            c for c in df.columns if not c.startswith("__") and c not in source_empty
        ))
        source_family = _fragment_family(tkey, df)
        if source_family and real_cols and len(df) > 0:
            schema_groups[source_family, real_cols].append(tkey)

    combined_tables: dict[str, pd.DataFrame] = {}
    combined_sources: dict[str, list[str]] = {}
    grouped_keys: set[str] = set()
    digest_lines: list[str] = []

    if sqlite_files:
        digest_lines.append(f"- SQLite DB sẵn dùng qua `SQLITE_PATHS`: {sqlite_files} (các bảng cũng đã nạp sẵn vào `TABLES['<table_name>']`).")
        if normalized:
            digest_lines.append("- Tên cột SQL theo dạng snake_case không dấu. Dùng PRAGMA table_info để xem tên SQL.")

    multi_group_keys = {k for tkeys in schema_groups.values() if len(tkeys) >= 2 for k in tkeys}
    un_grouped_cnt = sum(1 for k in tables if k not in multi_group_keys)
    use_compact = (sum(1 for tkeys in schema_groups.values() if len(tkeys) >= 2) + un_grouped_cnt) >= 5

    for (source_family, _), tkeys in schema_groups.items():
        if len(tkeys) >= 2:
            prefix = source_family.strip("_- ") or "Combined"
            cname = f"{prefix}__ALL"
            idx = 2
            while cname in combined_tables:
                cname = f"{prefix}__ALL_{idx}"
                idx += 1
            concat_df = pd.concat([tables[k] for k in tkeys], ignore_index=True)
            combined_tables[cname] = concat_df
            combined_sources[cname] = tkeys
            if not normalized:
                manifest.setdefault("combined_tables", {})[cname] = {
                    "source_tables": list(tkeys), "rows": len(concat_df),
                    "grouping_evidence": "period_or_part_fragment_with_matching_populated_source_columns",
                }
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
    columns_directory = _build_columns_directory(tables, combined_tables, combined_sources)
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
