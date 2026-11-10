"""Score a frozen train run by shop, schema family, cohort, and answer type."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from src.domain.evaluator import score_single_prediction

from scripts.benchmark.freeze_train_cohorts import PROJECT_ROOT, read_jsonl, sha256


def _bucket() -> dict[str, int]:
    return {"total": 0, "correct": 0, "wrong": 0, "abstain": 0, "missing": 0, "points": 0}


def _add(bucket: dict[str, int], points: int, missing: bool) -> None:
    bucket["total"] += 1
    bucket["points"] += points
    bucket["missing"] += int(missing)
    bucket["correct" if points == 1 else "wrong" if points == -1 else "abstain"] += 1


def score_run(
    questions: list[dict[str, Any]],
    answers: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    cohort_manifest: dict[str, Any],
) -> dict[str, Any]:
    question_ids = [question["id"] for question in questions]
    answer_ids = [answer["id"] for answer in answers]
    prediction_ids = [prediction["id"] for prediction in predictions]
    for name, ids in (("question", question_ids), ("answer", answer_ids), ("prediction", prediction_ids)):
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate {name} IDs")
    if not set(question_ids).issubset(answer_ids):
        raise ValueError("Questions missing reference answers")
    extra = set(prediction_ids) - set(question_ids)
    if extra:
        raise ValueError(f"Predictions outside selected questions: {sorted(extra)[:5]}")
    if {q["business_id"] for q in questions} - set(cohort_manifest["cohorts"]):
        raise ValueError("Unknown shop in selected questions")

    refs = {answer["id"]: answer for answer in answers}
    preds = {prediction["id"]: prediction for prediction in predictions}
    buckets: dict[str, dict[str, dict[str, int]]] = {
        key: defaultdict(_bucket) for key in ("shop", "family", "cohort", "answer_type")
    }
    total = _bucket()
    errors: list[dict[str, Any]] = []
    for question in questions:
        qid = question["id"]
        ref = refs[qid]
        pred = preds.get(qid)
        points, verdict = score_single_prediction(pred, ref)
        missing = pred is None
        shop = question["business_id"]
        labels = {
            "shop": shop,
            "family": cohort_manifest["families"][shop],
            "cohort": cohort_manifest["cohorts"][shop],
            "answer_type": ref["type"],
        }
        _add(total, points, missing)
        for group, label in labels.items():
            _add(buckets[group][label], points, missing)
        if points != 1:
            errors.append({
                "id": qid, "shop": shop, "cohort": labels["cohort"],
                "answer_type": ref["type"], "verdict": verdict,
                "category": "untriaged", "question": question["question"],
                "prediction": pred, "reference": ref,
            })

    def complete(bucket: dict[str, int]) -> dict[str, Any]:
        return {**bucket, "pa": round(bucket["points"] / bucket["total"], 6) if bucket["total"] else 0.0}

    return {
        "overall": complete(total),
        "groups": {
            group: {label: complete(bucket) for label, bucket in sorted(values.items())}
            for group, values in buckets.items()
        },
        "errors": errors,
    }


def summarize_runtime(
    questions: list[dict[str, Any]],
    answers: list[dict[str, Any]],
    manifest: dict[str, Any],
    logs_dir: Path,
) -> dict[str, Any]:
    refs = {answer["id"]: answer for answer in answers}

    def empty() -> dict[str, Any]:
        return {"traces": 0, "model_calls": 0, "solver_elapsed_sec": 0.0}

    total = empty()
    groups: dict[str, dict[str, dict[str, Any]]] = {
        group: defaultdict(empty) for group in ("shop", "family", "cohort", "answer_type")
    }
    for question in questions:
        path = logs_dir / f"{question['id']}.json"
        if not path.is_file():
            continue
        trace = json.loads(path.read_text(encoding="utf-8"))
        calls = int(trace.get("model_calls") or 0)
        elapsed = float(trace.get("elapsed_time") or 0.0)
        shop = question["business_id"]
        labels = {
            "shop": shop, "family": manifest["families"][shop],
            "cohort": manifest["cohorts"][shop], "answer_type": refs[question["id"]]["type"],
        }
        for bucket in [total, *(groups[group][label] for group, label in labels.items())]:
            bucket["traces"] += 1
            bucket["model_calls"] += calls
            bucket["solver_elapsed_sec"] += elapsed
    def rounded(bucket: dict[str, Any]) -> dict[str, Any]:
        return {**bucket, "solver_elapsed_sec": round(bucket["solver_elapsed_sec"], 3)}
    return {
        "overall": rounded(total),
        "groups": {group: {label: rounded(bucket) for label, bucket in sorted(values.items())}
                   for group, values in groups.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pred", type=Path, required=True)
    parser.add_argument("--questions", type=Path, default=PROJECT_ROOT / "benchmarks" / "train" / "pilot_120.jsonl")
    parser.add_argument("--train-dir", type=Path, default=PROJECT_ROOT / "datasets" / "train")
    parser.add_argument("--cohorts", type=Path, default=PROJECT_ROOT / "benchmarks" / "train" / "cohorts.json")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--logs-dir", type=Path, help="Per-question trace directory for time and model-call totals")
    args = parser.parse_args()

    manifest = json.loads(args.cohorts.read_text(encoding="utf-8"))
    train_questions = args.train_dir / "questions.jsonl"
    train_answers = args.train_dir / "answers.jsonl"
    if sha256(train_questions) != manifest["question_sha256"] or sha256(train_answers) != manifest["answer_sha256"]:
        raise ValueError("Train source changed after cohort freeze")
    questions = read_jsonl(args.questions)
    all_questions = {question["id"]: question for question in read_jsonl(train_questions)}
    if any(all_questions.get(question["id"]) != question for question in questions):
        raise ValueError("Selected questions differ from frozen train source")
    if args.questions.name == manifest["pilot_file"]:
        ids = "".join(question["id"] + "\n" for question in questions)
        if hashlib.sha256(ids.encode()).hexdigest() != manifest["pilot_ids_sha256"]:
            raise ValueError("Pilot IDs differ from frozen cohort")
    answers = read_jsonl(train_answers)
    result = score_run(questions, answers, read_jsonl(args.pred), manifest)
    if args.logs_dir:
        result["runtime"] = summarize_runtime(questions, answers, manifest, args.logs_dir)
    result["inputs"] = {
        "pred": str(args.pred.resolve()), "pred_sha256": sha256(args.pred),
        "questions": str(args.questions.resolve()), "questions_sha256": sha256(args.questions),
        "cohorts_sha256": sha256(args.cohorts),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["overall"], ensure_ascii=False))
    print(f"Report: {args.output}")


if __name__ == "__main__":
    main()
