"""Resolve item quantities against verified table or README conversion rules."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from src.data.data_store import BusinessStore
from src.data.unit_rules import is_base_quantity_header, parse_unit_factor, unit_key
from src.domain.tools.errors import ToolDataError, ToolPlanError
from src.domain.tools.query_engine import _numeric, _require_column
from src.domain.tools.serialization import plain


_LARGE_UNITS_ONLY = re.compile(r"chỉ\s+có\s+mặt\s+hàng\s+có\s+đơn\s+vị\s+lớn", re.IGNORECASE)


def _example(row: pd.Series, product_col: str, unit_col: str, quantity_col: str) -> dict[str, Any]:
    return {
        "file": plain(row.get("__source_file__")),
        "sheet": plain(row.get("__sheet__")),
        "row": plain(row.get("__source_row__")),
        "product": plain(row[product_col]),
        "unit": plain(row[unit_col]),
        "quantity": plain(row[quantity_col]),
    }


def base_quantities(
    store: BusinessStore, frame: pd.DataFrame, quantity_col: str, spec: dict[str, Any],
) -> tuple[pd.Series, dict[str, Any]]:
    """Convert each selected row; never guess a missing factor without README evidence."""
    from_readme = isinstance(spec, dict) and spec.get("source") == "readme"
    required = ("product_column", "unit_column") if from_readme else (
        "rules_table", "product_column", "unit_column", "rule_product_column",
        "rule_unit_column", "factor_column", "base_unit_column",
    )
    if not isinstance(spec, dict) or not all(isinstance(spec.get(name), str) and spec[name] for name in required):
        raise ToolPlanError(f"unit_conversion requires {', '.join(required)}")
    if is_base_quantity_header(quantity_col):
        raise ToolPlanError("Quantity column is already converted; omit unit_conversion")
    product_col = _require_column(frame, spec["product_column"])
    unit_col = _require_column(frame, spec["unit_column"])
    if from_readme:
        report = store.schema_manifest.get("unit_rules", {})
        rules = pd.DataFrame(report.get("rules", []),
                             columns=["product", "unit", "factor", "base_unit"])
        blocked_products = {
            unit_key(item["product"])
            for section in ("rejected", "conflicts") for item in report.get(section, [])
            if item.get("product")
        }
        rule_product, rule_unit, factor_col, base_col = "product", "unit", "factor", "base_unit"
        rule_source = "README.md"
    else:
        blocked_products = set()
        rules = store.read_table(spec["rules_table"])
        rule_product = _require_column(rules, spec["rule_product_column"])
        rule_unit = _require_column(rules, spec["rule_unit_column"])
        factor_col = _require_column(rules, spec["factor_column"])
        base_col = _require_column(rules, spec["base_unit_column"])
        rule_source = spec["rules_table"]

    parsed = _numeric(frame[quantity_col], "qty")
    bad_qty = parsed.isna()
    if bad_qty.any():
        raise ToolDataError("invalid_quantity_values", {
            "invalid_quantity_rows": int(bad_qty.sum()),
            "invalid_quantity_examples": [
                _example(row, product_col, unit_col, quantity_col)
                for _, row in frame.loc[bad_qty].head(5).iterrows()
            ],
        })

    rule_by_pair: dict[tuple[str, str], tuple[Any, str | None]] = {}
    base_by_product: dict[str, set[str]] = {}
    products_with_rule: set[str] = set()
    selected_products = {unit_key(value) for value in frame[product_col].dropna()}
    for _, row in rules.iterrows():
        if pd.isna(row[rule_product]) or pd.isna(row[rule_unit]):
            continue
        product = unit_key(row[rule_product])
        unit = unit_key(row[rule_unit])
        if not product or not unit or product not in selected_products:
            continue
        products_with_rule.add(product)
        base = None if pd.isna(row[base_col]) else unit_key(row[base_col])
        if base:
            base_by_product.setdefault(product, set()).add(base)
        factor = None if pd.isna(row[factor_col]) else parse_unit_factor(str(row[factor_col]))
        candidate = (factor, base)
        previous = rule_by_pair.get((product, unit))
        if previous is not None and previous != candidate:
            raise ToolDataError("conflicting_unit_rules", {
                "product": plain(row[rule_product]), "unit": plain(row[rule_unit]),
            })
        rule_by_pair[product, unit] = candidate

    unlisted_is_base = bool(_LARGE_UNITS_ONLY.search(getattr(store, "readme_text", "")))
    factors: list[float] = []
    selected_base_units: set[str] = set()
    counts = {"matched_rule_rows": 0, "known_base_unit_rows": 0, "unlisted_base_unit_rows": 0}
    unresolved: list[dict[str, Any]] = []
    unresolved_count = 0
    def record_unresolved(row: pd.Series) -> None:
        nonlocal unresolved_count
        unresolved_count += 1
        if len(unresolved) < 5:
            unresolved.append(_example(row, product_col, unit_col, quantity_col))

    for _, row in frame.iterrows():
        if pd.isna(row[product_col]) or pd.isna(row[unit_col]):
            record_unresolved(row)
            factors.append(float("nan"))
            continue
        product = unit_key(row[product_col])
        unit = unit_key(row[unit_col])
        rule = rule_by_pair.get((product, unit))
        if rule is not None:
            factor, base = rule
            if factor is None or base is None or len(base_by_product.get(product, set())) != 1:
                record_unresolved(row)
                factors.append(float("nan"))
                continue
            factors.append(float(factor))
            selected_base_units.add(base)
            counts["matched_rule_rows"] += 1
        elif product in products_with_rule:
            bases = base_by_product.get(product, set())
            if len(bases) == 1 and unit in bases:
                factors.append(1.0)
                selected_base_units.add(unit)
                counts["known_base_unit_rows"] += 1
            else:
                record_unresolved(row)
                factors.append(float("nan"))
        elif unlisted_is_base and product not in blocked_products:
            factors.append(1.0)
            selected_base_units.add(unit)
            counts["unlisted_base_unit_rows"] += 1
        else:
            record_unresolved(row)
            factors.append(float("nan"))
    if unresolved_count:
        raise ToolDataError("missing_or_conflicting_unit_rule", {
            "unresolved_unit_rows": unresolved_count,
            "unresolved_unit_examples": unresolved,
            "unlisted_base_evidence": unlisted_is_base,
        })

    converted = parsed * pd.Series(factors, index=frame.index, dtype="float64")
    return converted, {"unit_rule_table": rule_source, **counts,
                       "base_units": sorted(selected_base_units),
                       "unlisted_base_evidence": unlisted_is_base}
