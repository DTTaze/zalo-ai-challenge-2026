"""Dataset loading and deterministic run selection.

This module has no provider or persistence dependencies, so it can be reused by
CLI runs, offline model benchmarks, and analysis scripts.
"""

from __future__ import annotations

import json
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from src.domain.evaluator import load_jsonl_map

Question = dict[str, Any]
Prediction = dict[str, Any]


@dataclass(frozen=True)
class DatasetSplit:
    root: Path
    questions: list[Question]
    references: dict[str, Prediction]

    @classmethod
    def load(cls, root: Path, *, load_references: bool = True) -> "DatasetSplit":
        questions_path = root / "questions.jsonl"
        questions = [
            json.loads(line)
            for line in questions_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        references_path = root / "answers.jsonl"
        references = load_jsonl_map(references_path) if load_references and references_path.exists() else {}
        return cls(root=root, questions=questions, references=references)

    def load_reference_map(self) -> dict[str, Prediction]:
        path = self.root / "answers.jsonl"
        return load_jsonl_map(path) if path.exists() else {}

    @property
    def rulebook_path(self) -> Path:
        return self.root / "rulebook.md"

    @property
    def calendar_path(self) -> Path:
        return self.root / "calendar.csv"

    def select(self, selection: "RunSelection") -> list[Question]:
        questions = self.questions
        if selection.question_ids:
            unknown = selection.question_ids - {question["id"] for question in questions}
            if unknown:
                raise ValueError(f"Unknown question IDs: {sorted(unknown)[:5]}")
        if selection.business_id:
            questions = [q for q in questions if q["business_id"] == selection.business_id]
        if selection.question_ids:
            questions = [q for q in questions if q["id"] in selection.question_ids]
        if selection.limit is None:
            return questions
        if selection.stratified and self.references:
            return select_stratified_questions(questions, self.references, selection.limit, selection.seed)
        return questions[: selection.limit]


@dataclass(frozen=True)
class RunSelection:
    limit: int | None = None
    stratified: bool = False
    business_id: str | None = None
    question_ids: set[str] | None = None
    seed: int = 42


def select_stratified_questions(
    questions: list[Question],
    references: Mapping[str, Prediction],
    sample_size: int,
    seed: int = 42,
) -> list[Question]:
    """Select a stable sample that includes rare answer types first."""
    if sample_size >= len(questions):
        return questions
    rng = random.Random(seed)
    by_type: dict[str, list[Question]] = defaultdict(list)
    for question in questions:
        answer_type = references.get(question["id"], {}).get("type", "unknown")
        by_type[answer_type].append(question)
    for bucket in by_type.values():
        rng.shuffle(bucket)

    preferred = ["table", "boolean", "unanswerable", "string", "date", "list", "percent", "number"]
    types = [kind for kind in preferred if kind in by_type]
    types.extend(kind for kind in by_type if kind not in preferred)
    selected: list[Question] = []
    for index in range(2):
        for answer_type in types:
            if len(selected) >= sample_size:
                return selected
            if index < len(by_type[answer_type]):
                selected.append(by_type[answer_type][index])

    selected_ids = {question["id"] for question in selected}
    remaining = [question for question in questions if question["id"] not in selected_ids]
    rng.shuffle(remaining)
    selected.extend(remaining[: sample_size - len(selected)])
    return selected


def pending_questions(
    questions: list[Question],
    predictions: Mapping[str, Prediction],
    *,
    retry_abstain: bool = False,
    retry_ids: set[str] | None = None,
) -> list[Question]:
    pending = [
        question
        for question in questions
        if question["id"] not in predictions
        or (retry_abstain and predictions[question["id"]].get("type") == "abstain")
        or (retry_ids is not None and question["id"] in retry_ids)
    ]
    return sorted(pending, key=lambda question: (question["business_id"], question["id"]))


def load_question_ids(path: Path) -> set[str]:
    """Read exact question IDs from txt, JSON, or JSONL without guessing rows."""
    content = path.read_text(encoding="utf-8").strip()
    if not content:
        return set()
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        parsed = []
        for line in content.splitlines():
            if not line.strip():
                continue
            try:
                parsed.append(json.loads(line))
            except json.JSONDecodeError:
                parsed.append(line.strip())
    if not isinstance(parsed, list):
        parsed = [parsed]
    ids: list[str] = []
    for item in parsed:
        raw = item.get("id") if isinstance(item, dict) else item
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError(f"Invalid question ID in {path}: {item!r}")
        ids.append(raw.strip())
    if len(ids) != len(set(ids)):
        raise ValueError(f"Duplicate question IDs in {path}")
    return set(ids)
