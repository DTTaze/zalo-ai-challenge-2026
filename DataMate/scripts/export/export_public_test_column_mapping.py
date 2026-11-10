"""Write the exact source headings into the public-test SQLite database."""

from __future__ import annotations

import argparse
import csv
import pickle
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd

from src.data.profiler import _build_clean_columns, compile_business_bundle, detect_excel_header_row
from src.data.schema_normalizer import SALES, SUPPORTED
from src.data.sqlite_columns import sqlite_column_map

_TRACE_COLUMNS = {"Mã dòng chuẩn", "Nguồn file", "Nguồn sheet", "Dòng nguồn", "Năm nguồn"}
_CUSTOMER_CATALOG_NAMES = {
    "dev_003": ("KhachHang", "Khách hàng mua"),
    "dev_006": ("khach_hang", "TenGoi"),
    "dev_010": ("khach_hang", "Khách lẻ/sỉ"),
}
_ORDER_REFERENCES = {
    ("dev_003", "PhieuThu"): "Ma don",
    ("dev_004", "SoGiaoHang"): "Số đơn",
    ("dev_004", "SoHanNo"): "Mã đơn hàng",
    ("dev_005", "DonHang_Lo"): "Mã đơn hàng",
    ("dev_006", "BanHang_ChiTiet"): "MaHoaDon",
    ("dev_006", "chi_tiet_don_lo"): "MaHoaDon",
    ("dev_006", "thanh_toan"): "MaHoaDon",
    ("dev_010", "chi_tiet_don"): "Mã bill",
    ("dev_010", "thanh_toan"): "Mã đơn",
    ("dev_014", "SoGop"): "STT",
    ("dev_014", "TraGop"): "STT",
    ("dev_014", "ThuMayCu"): "Trừ vào (STT sổ bán)",
}


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _readonly(path: Path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True))


def _header_entries(
    header: tuple[Any, ...], previous: tuple[Any, ...] | None, row_number: int,
) -> dict[str, dict[str, Any]]:
    clean = _build_clean_columns(header, previous, len(header))
    headings = {}
    for i, (name, value) in enumerate(zip(clean, header), 1):
        row = row_number
        if (value is None or not str(value).strip()) and previous and i <= len(previous):
            parent = previous[i - 1]
            if isinstance(parent, str) and parent.strip():
                value = parent
                row -= 1
        if value is not None and str(value).strip():
            headings[name] = {"name": str(value), "row": row, "column": i}
    return headings


def collect_source_headers(business_dir: Path) -> dict[tuple[str, str], dict[str, Any]]:
    sources = {}
    for path in sorted(business_dir.iterdir()):
        if not path.is_file() or path.name.startswith("~$"):
            continue
        extension = path.suffix.lower()
        if extension in {".xlsx", ".xlsm"}:
            with closing(openpyxl.load_workbook(path, read_only=True, data_only=True)) as workbook:
                for sheet in workbook:
                    preview = list(sheet.iter_rows(max_row=12, values_only=True))
                    if not preview:
                        continue
                    index = detect_excel_header_row(preview)
                    sources[path.name, sheet.title] = {
                        "file": path.name, "sheet": sheet.title, "format": "excel",
                        "headers": _header_entries(preview[index], preview[index - 1] if index else None, index + 1),
                    }
        elif extension == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as stream:
                header = tuple(next(csv.reader(stream), ()))
            sources[path.name, "csv"] = {
                "file": path.name, "format": "csv", "headers": _header_entries(header, None, 1),
            }
        elif extension == ".sqlite":
            with _readonly(path) as con:
                for (table,) in con.execute("SELECT name FROM sqlite_schema WHERE type='table' AND substr(name,1,7)<>'sqlite_'"):
                    sources[path.name, table] = {
                        "file": path.name, "table": table, "format": "sqlite",
                        "headers": {
                            row[1]: {"name": row[1], "column": row[0] + 1}
                            for row in con.execute(f"PRAGMA table_info({_quote(table)})")
                        },
                    }
    return sources


def _row_sources(frame: pd.DataFrame) -> set[tuple[str, str]]:
    columns = ["Nguồn file", "Nguồn sheet"]
    if not set(columns).issubset(frame):
        return set()
    return set(frame[columns].dropna().drop_duplicates().itertuples(index=False, name=None))


def build_business_mapping(
    business_dir: Path, db_path: Path, tables: dict[str, pd.DataFrame], table_manifest: dict[str, Any],
) -> dict[str, Any]:
    business = business_dir.name
    sources = collect_source_headers(business_dir)
    source_ids = {key: f"s{i:03}" for i, key in enumerate(sources, 1)}
    sales = SALES.get(business.removeprefix("dev_"))
    orders_table, order_header = (sales[1], sales[2]) if sales else ("don_hang", "MaHoaDon" if business == "dev_006" else "Số CT")
    customer_catalog_refs = []
    if business in _CUSTOMER_CATALOG_NAMES:
        catalog, heading = _CUSTOMER_CATALOG_NAMES[business]
        customer_catalog_refs = [
            {"source": source_ids[key], **sources[key]["headers"][heading]}
            for key in sorted(_row_sources(tables[catalog]))
            if heading in sources[key]["headers"]
        ]
    out = {
        "database": db_path.name,
        "sources": {source_ids[key]: {k: v for k, v in value.items() if k != "headers"} for key, value in sources.items()},
        "tables": {},
    }
    with _readonly(db_path) as con:
        prefix = business + "_"
        db_tables = {
            name.removeprefix(prefix)
            for name, in con.execute("SELECT name FROM sqlite_schema WHERE type='table'")
            if name.startswith(prefix)
        }
        if db_tables != tables.keys():
            raise ValueError(f"{business}: SQLite tables differ from the normalized bundle")
        for table in sorted(tables):
            frame = tables[table]
            names = sqlite_column_map(business, table, frame.columns, primary_key=table_manifest[table]["primary_key"])
            physical = [row[1] for row in con.execute(f"PRAGMA table_info({_quote(prefix + table)})")]
            if physical != list(names.values()):
                raise ValueError(f"{business}/{table}: SQLite columns differ from the normalized bundle")
            aliases = defaultdict(list)
            lineage = {item["column"]: item for item in table_manifest[table].get("column_mapping", [])}
            for original, logical in table_manifest[table].get("column_aliases", {}).items():
                if not original.startswith("__"):
                    aliases[logical].append(original)
            source_table = orders_table if table == "DonHang_Chuan" and orders_table in tables else table
            if source_table != table:
                aliases["Định danh khách"].extend(
                    original for original, logical in table_manifest[source_table].get("column_aliases", {}).items()
                    if logical == "Định danh khách" and not original.startswith("__")
                )
            if "Tên khách chuẩn" in names:
                aliases["Tên khách chuẩn"].extend(
                    column for column in tables[source_table]
                    if sqlite_column_map(business, source_table, [column]).get(column) == "ten_khach_hang"
                )
            if table in {orders_table, "DonHang_Chuan"}:
                aliases["Khóa đơn"].append(order_header)
            if (business, table) in _ORDER_REFERENCES:
                aliases["Khóa đơn"].append(_ORDER_REFERENCES[business, table])
            row_sources = _row_sources(tables[source_table])
            unknown = row_sources - sources.keys()
            if unknown:
                raise ValueError(f"{business}/{table}: unknown source sheets {unknown!r}")
            columns = {}
            for logical, sql in names.items():
                refs = []
                for key in sorted(row_sources):
                    source = sources[key]
                    matched = {
                        header for header in (logical, *aliases[logical]) if header in source["headers"]
                    }
                    refs.extend({"source": source_ids[key], **source["headers"][header]} for header in sorted(matched))
                if logical == "Tên khách chuẩn":
                    refs.extend(ref for ref in customer_catalog_refs if ref not in refs)
                columns[sql] = {
                    "logical_name": logical,
                    "origin": "source" if refs else "generated" if logical in _TRACE_COLUMNS else "derived",
                    "transform": lineage.get(logical, {}).get("transform", "unknown"),
                    "headers": refs,
                }
            out["tables"][table] = {
                "combined_table": f"{business}_{table}",
                "row_sources": [source_ids[key] for key in sorted(row_sources)],
                "columns": columns,
            }
    return out


def write_mapping(path: Path, businesses: dict[str, Any]) -> int:
    """Replace the lookup table in one transaction after validating the SQL names."""
    rows = []
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)) as con, con:
        con.execute("BEGIN IMMEDIATE")
        for business, info in businesses.items():
            for table in info["tables"].values():
                name = table["combined_table"]
                physical = [row[1] for row in con.execute(f"PRAGMA table_info({_quote(name)})")]
                if physical != list(table["columns"]):
                    raise ValueError(f"SQLite schema changed while mapping {name}")
                for sql_column, entry in table["columns"].items():
                    common = (business, name, sql_column, entry["logical_name"], entry["origin"])
                    if not entry["headers"]:
                        rows.append((*common, None, None, None, None, None, None, None, entry["transform"]))
                    for ref in entry["headers"]:
                        source = info["sources"][ref["source"]]
                        rows.append((
                            *common, source["format"], f"{business}/{source['file']}", source.get("sheet"),
                            source.get("table"), ref["name"], ref.get("row"), ref["column"], entry["transform"],
                        ))
        con.execute("DROP TABLE IF EXISTS column_mapping")
        con.execute(
            """CREATE TABLE column_mapping (
                business_id TEXT NOT NULL,
                table_name TEXT NOT NULL,
                sql_column TEXT NOT NULL,
                logical_name TEXT NOT NULL,
                origin TEXT NOT NULL,
                source_format TEXT,
                source_file TEXT,
                source_sheet TEXT,
                source_table TEXT,
                source_header TEXT,
                header_row INTEGER,
                header_column INTEGER,
                transform TEXT NOT NULL
            )"""
        )
        con.executemany("INSERT INTO column_mapping VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
        con.execute("CREATE INDEX idx_column_mapping_lookup ON column_mapping (table_name, sql_column)")
    return len(rows)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", type=Path, default=root / "datasets" / "public_test")
    parser.add_argument("--databases", type=Path, default=root / "databases" / "refactored")
    parser.add_argument("--cache", type=Path, default=root / ".cache" / "schema_refactor")
    args = parser.parse_args()
    database = args.databases / "public_test_all.sqlite"
    mappings = {}
    for business in sorted(SUPPORTED):
        meta = compile_business_bundle(
            args.split, business, args.cache,
            normalization_mode="legacy_public_export",
        )
        with Path(meta["bundle_pkl"]).open("rb") as stream:
            bundle = pickle.load(stream)
        mappings[business] = build_business_mapping(
            args.split / "data" / business, database,
            bundle["tables"], bundle["schema_manifest"]["tables"],
        )
    print(f"{database}: {write_mapping(database, mappings)} rows in column_mapping")


if __name__ == "__main__":
    main()
