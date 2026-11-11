"""Parse product-specific unit conversions stated explicitly in a README."""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation
from typing import Any


_RULE = re.compile(
    r"^\s*(?:[-*]\s+)?([^:\n]+):\s*1\s+(.+?)\s*=\s*([0-9][0-9.,]*)\s+([^;#\n]+?)\s*$"
)
_AMBIGUOUS_FACTOR = re.compile(r"\d{1,3}[.,]\d{3}")


def unit_key(value: Any) -> str:
    """Match labels conservatively without merging distinct accented names."""
    return " ".join(unicodedata.normalize("NFC", str(value)).strip().casefold().split())


def is_base_quantity_header(column: str) -> bool:
    folded = unicodedata.normalize("NFD", column.casefold()).replace("đ", "d")
    token = re.sub(r"[^a-z0-9]", "", "".join(char for char in folded if unicodedata.category(char) != "Mn"))
    return any(part in token for part in ("quydoi", "coban", "basequantity", "baseqty")) or token in {
        "soluongle", "slle",
        "quyradvle", "quyradonvile",
    }


def parse_unit_factor(token: str) -> Decimal | None:
    if _AMBIGUOUS_FACTOR.fullmatch(token) or token.count(",") + token.count(".") > 1:
        return None
    try:
        factor = Decimal(token.replace(",", "."))
    except InvalidOperation:
        return None
    return factor if factor.is_finite() and factor > 0 else None


def parse_readme_unit_rules(readme: str) -> dict[str, list[dict[str, Any]]]:
    """Resolve chains, while retaining conflicting and ambiguous source lines."""
    accepted: dict[tuple[str, str], dict[str, Any]] = {}
    blocked: set[tuple[str, str]] = set()
    rejected: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []
    for line_number, line in enumerate(readme.splitlines(), 1):
        match = _RULE.fullmatch(line)
        if not match:
            continue
        product, unit, token, base = (part.strip().rstrip(".") for part in match.groups())
        key = (unit_key(product), unit_key(unit))
        factor = parse_unit_factor(token)
        if not all(key) or not unit_key(base) or factor is None:
            rejected.append({
                "product": product, "unit": unit, "factor": token,
                "base_unit": base, "source_line": line_number,
                "reason": "ambiguous_or_invalid_factor",
            })
            blocked.add(key)
            accepted.pop(key, None)
            continue
        candidate = {
            "product": product, "unit": unit, "factor": factor,
            "base_unit": base, "source_line": line_number,
        }
        if key in blocked:
            continue
        previous = accepted.get(key)
        if previous and (previous["factor"], unit_key(previous["base_unit"])) != (factor, unit_key(base)):
            conflicts.append({
                "product": product, "unit": unit,
                "source_lines": [previous["source_line"], line_number],
                "reason": "conflicting_rules",
            })
            blocked.add(key)
            del accepted[key]
        elif previous is None:
            accepted[key] = candidate

    def resolve(key: tuple[str, str], visiting: set[tuple[str, str]]) -> tuple[Decimal, str, list[int]]:
        if key in visiting:
            raise ValueError("cyclic_unit_rules")
        rule = accepted[key]
        next_key = (key[0], unit_key(rule["base_unit"]))
        if next_key in blocked:
            raise ValueError("dependent_on_unresolved_rule")
        if next_key == key:
            if rule["factor"] != 1:
                raise ValueError("cyclic_unit_rules")
            return rule["factor"], rule["base_unit"], [rule["source_line"]]
        if next_key in accepted:
            next_factor, final_unit, lines = resolve(next_key, visiting | {key})
            return rule["factor"] * next_factor, final_unit, [rule["source_line"], *lines]
        return rule["factor"], rule["base_unit"], [rule["source_line"]]

    rules: list[dict[str, Any]] = []
    for key, rule in accepted.items():
        try:
            resolved_factor, final_unit, source_lines = resolve(key, set())
        except ValueError as exc:
            rejected.append({
                "product": rule["product"], "unit": rule["unit"],
                "factor": str(rule["factor"]), "base_unit": rule["base_unit"],
                "source_line": rule["source_line"], "reason": str(exc),
            })
            continue
        rules.append({
            "product": rule["product"], "unit": rule["unit"],
            "factor": float(resolved_factor), "base_unit": final_unit,
            "source_line": rule["source_line"], "source_lines": sorted(set(source_lines)),
        })
    bases: dict[str, dict[str, str]] = {}
    for rule in rules:
        product_key = unit_key(rule["product"])
        bases.setdefault(product_key, {})[unit_key(rule["base_unit"])] = rule["base_unit"]
    for product_key, units in bases.items():
        if len(units) != 1:
            continue
        base_key, base_name = next(iter(units.items()))
        if (product_key, base_key) in accepted or (product_key, base_key) in blocked:
            continue
        example = next(rule for rule in rules if unit_key(rule["product"]) == product_key)
        rules.append({
            "product": example["product"], "unit": base_name,
            "factor": 1.0, "base_unit": base_name,
            "source_line": example["source_line"], "source_lines": example["source_lines"],
        })
    return {"rules": rules, "rejected": rejected, "conflicts": conflicts}
