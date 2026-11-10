"""Schema discovery tools used before constructing a data query."""

from __future__ import annotations

from typing import Any

from src.data.data_store import BusinessStore
from src.domain.tools.errors import ToolPlanError


def catalog_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    catalog = store.catalog()
    requested = args.get("tables")
    if requested is not None:
        requested = [requested] if isinstance(requested, str) else requested
        if not isinstance(requested, list) or any(not isinstance(name, str) or name not in catalog for name in requested):
            raise ToolPlanError("catalog.tables must contain exact table names")
    else:
        requested = list(catalog)
    return {"tool": "catalog", "value": {
        key: {
            "columns": catalog[key]["columns"], "rows": catalog[key]["rows"],
            "empty_columns": catalog[key].get("empty_columns", []),
            "semantic_aliases": catalog[key].get("semantic_aliases", {}),
            "semantic_conflicts": catalog[key].get("semantic_conflicts", {}),
            "semantic_review": catalog[key].get("semantic_review", {}),
            "status_profile": {name: value for name, value in catalog[key].get("status_profile", {}).items()
                               if name != "unknown_examples"},
            "payment_method_profile": {
                name: value for name, value in catalog[key].get("payment_method_profile", {}).items()
                if name != "unknown_examples"
            },
            "money_columns": catalog[key].get("money_columns", []),
            "money_role_review": catalog[key].get("money_role_review", {}),
            "ambiguous_money": {
                column: {"total": report["total"], "reason": report["reason"]}
                for column, report in catalog[key].get("ambiguous_money", {}).items()
            },
            "quantity_review": {
                column: {
                    "status": report.get("status"),
                    "parse_rate": report.get("parse_rate"),
                    "invalid_rows": len(report.get("invalid_rows", [])),
                    "ambiguous_rows": sum(report.get("ambiguous_tokens", {}).values()),
                }
                for column, report in catalog[key].get("quantity_review", {}).items()
            },
            "profile": catalog[key].get("profile", {}),
            "relationship_candidates": catalog[key].get("relationship_candidates", []),
            "source_tables": catalog[key].get("source_tables", []),
        }
        for key in requested
    }}


def column_mapping_tool(store: BusinessStore, args: dict[str, Any]) -> dict[str, Any]:
    catalog = store.catalog()
    table = args.get("table")
    if not isinstance(table, str) or table not in catalog:
        raise ToolPlanError("column_mapping.table must be an exact table name")
    manifest = getattr(store, "schema_manifest", {})
    members = manifest.get("combined_tables", {}).get(table, {}).get("source_tables", [table])
    profiles = manifest.get("tables", {})
    result = {}
    for member in members:
        details = profiles.get(member, {})
        invalid = details.get("invalid_money", {})
        result[member] = {
            "source": details.get("source", {}),
            "columns": details.get("column_mapping", []),
            "status_profile": details.get("status_profile", {}),
            "payment_method_profile": details.get("payment_method_profile", {}),
            "money_role_review": details.get("money_role_review", {}),
            "ambiguous_money": {
                column: {
                    "reason": report["reason"], "total": report["total"],
                    "examples": dict(sorted(
                        report["tokens"].items(), key=lambda item: (-item[1], item[0]),
                    )[:5]),
                }
                for column, report in details.get("ambiguous_money", {}).items()
            },
            "invalid_money": {
                column: {
                    "total": sum(counts.values()),
                    "examples": dict(sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:5]),
                }
                for column, counts in invalid.items()
            },
            "quantity_review": {
                column: {
                    "status": report.get("status"),
                    "parse_rate": report.get("parse_rate"),
                    "invalid_rows": len(report.get("invalid_rows", [])),
                    "invalid_examples": report.get("invalid_rows", [])[:5],
                    "ambiguous_rows": sum(report.get("ambiguous_tokens", {}).values()),
                    "ambiguous_examples": dict(sorted(
                        report.get("ambiguous_tokens", {}).items(),
                        key=lambda item: (-item[1], item[0]),
                    )[:5]),
                }
                for column, report in details.get("quantity_review", {}).items()
            },
        }
    return {"tool": "column_mapping", "value": result}
