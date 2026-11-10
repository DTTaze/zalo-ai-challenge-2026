"""Export all public test business data (dev_001 to dev_014) into structured SQLite databases."""

from __future__ import annotations

import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

# Add DataMate root to sys.path
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import openpyxl
import pandas as pd

from src.data.dm_helpers import to_datetime, to_money, to_date_str
from src.data.profiler import _apply_business_specific_cleanups, load_csv_clean, load_excel_sheet_clean


def sanitize_table_name(name: str) -> str:
    # Normalize unicode to NFC
    name = unicodedata.normalize("NFC", name)
    # Replace spaces, hyphens, dots with underscores
    name = re.sub(r"[^\w]+", "_", name)
    return name.strip("_")


def sanitize_col_name(col: str) -> str:
    col = unicodedata.normalize("NFC", str(col).strip())
    # Keep characters valid for SQLite column names
    col = re.sub(r'[\s/\\.\-()\[\]%]+', "_", col).strip("_")
    return col or "col"


def export_all(data_dir: Path | None = None, out_dir: Path | None = None):
    data_dir = data_dir or (ROOT_DIR / "datasets" / "public_test" / "data")
    out_dir = out_dir or (ROOT_DIR / "databases" / "public_test")
    out_dir.mkdir(parents=True, exist_ok=True)

    master_db_path = out_dir.parent / "public_test_all.sqlite"
    if master_db_path.exists():
        master_db_path.unlink()
    master_conn = sqlite3.connect(master_db_path)

    biz_folders = sorted([b for b in data_dir.iterdir() if b.is_dir()])
    print(f"Found {len(biz_folders)} businesses in {data_dir}")

    total_tables_exported = 0

    for biz_folder in biz_folders:
        biz_id = biz_folder.name
        biz_db_path = out_dir / f"{biz_id}.sqlite"
        if biz_db_path.exists():
            biz_db_path.unlink()
        biz_conn = sqlite3.connect(biz_db_path)

        tables: dict[str, pd.DataFrame] = {}

        for fpath in sorted(biz_folder.iterdir()):
            if not fpath.is_file() or fpath.name.lower() == "readme.md":
                continue
            ext = fpath.suffix.lower()
            if ext == ".csv":
                df, _ = load_csv_clean(fpath)
                tkey = fpath.stem
                tables[tkey] = df
            elif ext in (".xlsx", ".xlsm"):
                wb = openpyxl.load_workbook(fpath, read_only=True, data_only=True)
                snames = wb.sheetnames
                for sn in snames:
                    ws = wb[sn]
                    df, _ = load_excel_sheet_clean(ws, fpath.name, sn)
                    tkey = fpath.stem if len(snames) == 1 else f"{fpath.stem}__{sn}"
                    tables[tkey] = df
                wb.close()
            elif ext == ".sqlite":
                con = sqlite3.connect(fpath)
                t_names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                for tn in t_names:
                    df = pd.read_sql_query(f'SELECT * FROM "{tn}"', con)
                    tables[tn] = df
                con.close()

        # Apply specific cleanups (like dev_012 mechanic aliases & dates)
        _apply_business_specific_cleanups(biz_id, tables)

        # Export each table
        for tkey, df in tables.items():
            if len(df) == 0:
                continue

            # Standardize date columns across all tables
            clean_df = df.copy()
            for col in clean_df.columns:
                col_lower = str(col).lower()
                if any(k in col_lower for k in ("ngày", "date", "thời gian", "ngay", "hạn")):
                    if clean_df[col].dtype == object or str(clean_df[col].dtype).startswith("int"):
                        try:
                            parsed = to_datetime(clean_df[col])
                            clean_df[col] = [
                                d.strftime("%Y-%m-%d") if pd.notna(d) else orig
                                for d, orig in zip(parsed, clean_df[col])
                            ]
                        except Exception:
                            pass

            clean_tname = sanitize_table_name(tkey)
            master_tname = f"{biz_id}_{clean_tname}"

            # Clean column names for SQLite
            col_map = {c: sanitize_col_name(c) for c in clean_df.columns}
            # Avoid duplicate sanitized column names
            seen: dict[str, int] = {}
            final_col_map = {}
            for orig, clean in col_map.items():
                if clean in seen:
                    seen[clean] += 1
                    final_col_map[orig] = f"{clean}_{seen[clean]}"
                else:
                    seen[clean] = 0
                    final_col_map[orig] = clean
            clean_df = clean_df.rename(columns=final_col_map)

            # Drop internal __ columns if any for clean presentation
            export_cols = [c for c in clean_df.columns if not c.startswith("__")]
            if export_cols:
                clean_df = clean_df[export_cols]

            # Write to biz-specific sqlite
            clean_df.to_sql(clean_tname, biz_conn, if_exists="replace", index=False)
            # Write to master sqlite
            clean_df.to_sql(master_tname, master_conn, if_exists="replace", index=False)
            total_tables_exported += 1

        biz_conn.commit()
        biz_conn.close()
        print(f"[{biz_id}] Exported {len(tables)} table(s) to {biz_db_path.name}")

    master_conn.commit()
    master_conn.close()
    print(f"\nSuccessfully exported {total_tables_exported} tables across all 14 businesses to:")
    print(f"- Master SQLite: {master_db_path.resolve()}")
    print(f"- Individual SQLite folder: {out_dir.resolve()}")


if __name__ == "__main__":
    export_all()

