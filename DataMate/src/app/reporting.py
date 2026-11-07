"""Reusable progress formatting and evaluation summary construction."""

from __future__ import annotations

from typing import Any, Mapping

from src.domain.evaluator import evaluate_predictions, score_single_prediction


def format_prediction_progress(
    completed: int,
    total: int,
    question: Mapping[str, Any],
    prediction: Mapping[str, Any],
    trace: Mapping[str, Any],
    reference: Mapping[str, Any] | None = None,
) -> str:
    verdict = ""
    if reference is not None:
        points, label = score_single_prediction(dict(prediction), dict(reference))
        icon = "✅+1" if points == 1 else ("⚪0" if points == 0 else "❌-1")
        verdict = f" | {icon} ({label}, ref={reference.get('answer')!r})"
    preview = repr(prediction.get("answer", prediction.get("reason", "")))
    if len(preview) > 65:
        preview = preview[:62] + "..."
    return (
        f"[{completed}/{total}] {question['id']} ({question['business_id']}) -> "
        f"{prediction['type']}: {preview} ({trace.get('turns_used', 0)}t, "
        f"{trace.get('elapsed_time', 0):.1f}s){verdict}"
    )


def evaluation_summary(
    predictions: dict[str, dict[str, Any]],
    references: list[dict[str, Any]],
) -> dict[str, Any]:
    report = evaluate_predictions(predictions, references)
    return {key: value for key, value in report.items() if key != "details"}
