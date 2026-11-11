"""Conservative type normalization and source profiles for unknown schemas."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.data.money_columns import is_money_column, normalize_money_columns
from src.data.order_status import profile_order_status
from src.data.payment_method import profile_payment_method
from src.data.quantity_columns import normalize_quantity_column
from src.data.semantic_columns import semantic_aliases
from src.data.relationship_profile import profile_key_relationships
from src.data.table_profile import profile_table

COMMON_VERSION = 25


def normalize_common_tables(
    tables: dict[str, pd.DataFrame],
) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    """Parse identified money fields without changing source headers or row counts.

    Columns that are empty or contain an unparseable money value remain described
    in the manifest. Failed values retain their source address for inspection.
    """
    normalized: dict[str, pd.DataFrame] = {}
    manifest: dict[str, Any] = {"pipeline": "common", "tables": {}}
    for table, frame in tables.items():
        money = [col for col in frame if not col.startswith("__") and is_money_column("", table, col)]
        failed_rows: dict[str, list[dict[str, Any]]] = {}
        result, monetary, invalid = normalize_money_columns("", table, frame)
        for col in money:
            failed = frame[col].notna() & result[col].isna()
            failed &= ~frame[col].astype("string").str.strip().str.casefold().isin(
                {"", "-", "—", "–", "nan", "none", "null"}
            ).fillna(False)
            if failed.any():
                failed_rows[col] = [
                    {
                        "file": row.get("__source_file__"),
                        "sheet": row.get("__sheet__"),
                        "row": row.get("__source_row__"),
                        "value": str(row[col]),
                    }
                    for _, row in frame.loc[failed].iterrows()
                ]
        aliases, conflicts, semantic_review = semantic_aliases(result, monetary, table_name=table)
        status_column = aliases.get("trang_thai_don_hang")
        status_profile = profile_order_status(result, status_column) if status_column else {}
        payment_method_column = aliases.get("phuong_thuc_thanh_toan")
        payment_method_profile = profile_payment_method(result, payment_method_column) if payment_method_column else {}
        quantity = aliases.get("so_luong")
        quantity_report: dict[str, Any] = {}
        if quantity and quantity not in monetary:
            result, quantity_report = normalize_quantity_column(result, quantity)
        normalized[table] = result
        source_columns = frame.attrs.get("source_columns", [])
        source_by_clean_name = {item["column"]: item for item in source_columns}
        column_mapping = []
        for col in result:
            source_column = source_by_clean_name.get(col)
            empty = not col.startswith("__") and frame[col].isna().all()
            column_mapping.append({
                "column": col,
                "source": frame.attrs.get("source", {}),
                "source_position": source_column["position"] if source_column else None,
                "source_header_row": source_column["header_row"] if source_column else None,
                "source_header": source_column["raw_header"] if source_column else None,
                "transform": "parse_money" if col in monetary else "parse_quantity" if col == quantity and quantity_report.get("status", "").startswith("parsed") else "source_locator" if col.startswith("__") else "identity",
                "status": "empty_source" if empty else "parsed_with_errors" if col in invalid or (col == quantity and quantity_report.get("status") == "parsed_with_errors") else "ambiguous_parse" if col in result.attrs.get("ambiguous_money", {}) or (col == quantity and quantity_report.get("ambiguous_tokens")) else "available",
            })
        manifest["tables"][table] = {
            "rows": len(frame),
            "profile": profile_table(table, result),
            "source": frame.attrs.get("source", {}),
            "source_columns": source_columns,
            "semantic_aliases": aliases,
            "semantic_conflicts": conflicts,
            "semantic_review": semantic_review,
            "status_profile": status_profile,
            "payment_method_profile": payment_method_profile,
            "column_mapping": column_mapping,
            "removed_rows": frame.attrs.get("removed_rows", []),
            "source_row_audit": frame.attrs.get("source_row_audit", {}),
            "columns": {
                col: {"dtype": str(result[col].dtype), "null_count": int(result[col].isna().sum())}
                for col in result if not col.startswith("__")
            },
            "empty_columns": [col for col in frame if not col.startswith("__") and frame[col].isna().all()],
            "money_columns": monetary,
            "invalid_money": invalid,
            "money_role_review": result.attrs.get("money_role_review", {}),
            "ambiguous_money": result.attrs.get("ambiguous_money", {}),
            "quantity_review": {quantity: quantity_report} if quantity else {},
            "invalid_money_rows": failed_rows,
        }
    manifest["relationships"] = profile_key_relationships(normalized, manifest["tables"])
    return normalized, manifest
