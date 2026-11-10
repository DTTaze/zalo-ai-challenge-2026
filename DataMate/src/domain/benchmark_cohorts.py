"""Frozen train cohorts for reproducible offline evaluation."""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from typing import Any, Mapping


SCHEMA_FAMILIES: dict[str, tuple[str, ...]] = {
    "flat_lines": ("101", "114", "125"),
    "detail_workbook": ("102", "103", "104", "121", "122"),
    "monthly_ledger": ("105", "117"),
    "no_order_id": ("107", "113", "126"),
    "invoice_only": ("110",),
    "linked_tables": ("108", "119", "120", "128"),
    "multi_table": ("111", "127", "129"),
    "order_lines": ("112", "118", "130"),
    "name_catalog": ("115", "116"),
    "pos": ("106", "109", "123"),
    "mixed_sources": ("124",),
}
FAMILY_HOLDOUTS = frozenset({"pos", "no_order_id"})
SHOP_HOLDOUTS = frozenset({"biz_114", "biz_121", "biz_128"})
TYPE_PRIORITY = ("table", "boolean", "unanswerable", "string", "date", "list", "percent", "number")


def shop_families() -> dict[str, str]:
    return {f"biz_{suffix}": family for family, suffixes in SCHEMA_FAMILIES.items() for suffix in suffixes}


def cohort_for_shop(shop: str) -> str:
    family = shop_families()[shop]
    if family in FAMILY_HOLDOUTS:
        return "heldout_family"
    if shop in SHOP_HOLDOUTS:
        return "heldout_shop"
    return "development"


def select_pilot(
    questions: list[dict[str, Any]],
    references: Mapping[str, dict[str, Any]],
    *,
    per_shop: int = 4,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Select rare answer types first, then fill each shop without using answer values."""
    if per_shop < 1:
        raise ValueError("per_shop must be positive")
    qids = [question["id"] for question in questions]
    if len(qids) != len(set(qids)):
        raise ValueError("Duplicate question IDs")
    if set(qids) != set(references):
        raise ValueError("Question/reference ID mismatch")
    families = shop_families()
    shops = {question["business_id"] for question in questions}
    if shops != set(families):
        raise ValueError(f"Train shop set differs from frozen families: {sorted(shops ^ set(families))}")

    def rank(question: dict[str, Any]) -> str:
        return hashlib.sha256(f"{seed}:{question['id']}".encode()).hexdigest()

    by_shop: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for question in questions:
        by_shop[question["business_id"]].append(question)
        by_type[references[question["id"]]["type"]].append(question)
    if any(len(by_shop[shop]) < per_shop for shop in shops):
        raise ValueError("A shop has fewer questions than per_shop")

    selected: dict[str, dict[str, Any]] = {}
    counts: Counter[str] = Counter()
    ordered_types = [kind for kind in TYPE_PRIORITY if kind in by_type]
    ordered_types += sorted(set(by_type) - set(ordered_types))
    for _ in range(3):
        for kind in ordered_types:
            if sum(references[qid]["type"] == kind for qid in selected) >= min(3, len(by_type[kind])):
                continue
            candidates = sorted(by_type[kind], key=lambda q: (counts[q["business_id"]], rank(q)))
            chosen = next(
                (q for q in candidates if q["id"] not in selected and counts[q["business_id"]] < per_shop),
                None,
            )
            if chosen is None:
                raise ValueError(f"Cannot cover answer type {kind} at requested pilot size")
            selected[chosen["id"]] = chosen
            counts[chosen["business_id"]] += 1

    for shop in sorted(shops):
        for question in sorted(by_shop[shop], key=rank):
            if counts[shop] >= per_shop:
                break
            if question["id"] not in selected:
                selected[question["id"]] = question
                counts[shop] += 1
    return sorted(selected.values(), key=lambda question: (question["business_id"], question["id"]))
