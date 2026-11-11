from collections import Counter

import pytest

import json

from scripts.benchmark.score_train_run import score_run, summarize_runtime
from scripts.benchmark.run_train_benchmark import require_model_endpoint, select_pilot_questions
from src.domain.benchmark_cohorts import cohort_for_shop, select_pilot, shop_families


def test_frozen_pilot_covers_every_shop_and_answer_type_deterministically() -> None:
    shops = sorted(shop_families())
    types = ["table", "boolean", "unanswerable", "string", "date", "list", "percent", "number"]
    questions = [
        {"id": f"{shop}_{index}", "business_id": shop, "question": "sample"}
        for shop in shops for index in range(5)
    ]
    references = {
        question["id"]: {"id": question["id"], "type": "number", "answer": index}
        for index, question in enumerate(questions)
    }
    for index, kind in enumerate(types):
        references[questions[index * 5]["id"]]["type"] = kind

    selected = select_pilot(questions, references)

    assert len(selected) == 120
    assert Counter(question["business_id"] for question in selected) == {shop: 4 for shop in shops}
    assert {references[question["id"]]["type"] for question in selected} == set(types)
    assert selected == select_pilot(list(reversed(questions)), references)
    assert cohort_for_shop("biz_123") == "heldout_family"
    assert cohort_for_shop("biz_114") == "heldout_shop"


def test_small_validation_selection_spreads_across_heldout_shops() -> None:
    cohorts = {"biz_101": "development", "biz_106": "heldout_family",
               "biz_114": "heldout_shop", "biz_123": "heldout_family"}
    questions = [
        {"id": f"{shop}_{index}", "business_id": shop}
        for shop in cohorts for index in range(2)
    ]
    selected = select_pilot_questions(questions, cohorts, "heldout", 3)
    assert [question["id"] for question in selected] == [
        "biz_106_0", "biz_114_0", "biz_123_0",
    ]
    assert len(select_pilot_questions(questions, cohorts, "heldout_shop", None)) == 2
    assert len(select_pilot_questions(questions, cohorts, "all", None)) == 8


def test_score_run_groups_results_and_rejects_extra_predictions() -> None:
    questions = [
        {"id": "q1", "business_id": "biz_101", "question": "one"},
        {"id": "q2", "business_id": "biz_101", "question": "two"},
        {"id": "q3", "business_id": "biz_123", "question": "three"},
    ]
    answers = [
        {"id": "q1", "type": "number", "answer": 10},
        {"id": "q2", "type": "number", "answer": 20},
        {"id": "q3", "type": "unanswerable", "answer": None},
    ]
    predictions = [
        {"id": "q1", "type": "number", "answer": 10},
        {"id": "q2", "type": "number", "answer": 30},
    ]
    manifest = {
        "families": {"biz_101": "flat_lines", "biz_123": "pos"},
        "cohorts": {"biz_101": "development", "biz_123": "heldout_family"},
    }

    result = score_run(questions, answers, predictions, manifest)

    assert result["overall"] == {
        "total": 3, "correct": 1, "wrong": 1, "abstain": 1, "missing": 1, "points": 0, "pa": 0.0
    }
    assert result["groups"]["cohort"]["heldout_family"]["missing"] == 1
    assert {item["id"] for item in result["errors"]} == {"q2", "q3"}
    with pytest.raises(ValueError, match="outside selected"):
        score_run(questions, answers, predictions + [{"id": "other", "type": "number", "answer": 0}], manifest)


def test_runtime_summary_uses_per_question_trace_counts(tmp_path) -> None:
    questions = [{"id": "q1", "business_id": "biz_101"}, {"id": "q2", "business_id": "biz_123"}]
    answers = [{"id": "q1", "type": "number"}, {"id": "q2", "type": "table"}]
    manifest = {
        "families": {"biz_101": "flat_lines", "biz_123": "pos"},
        "cohorts": {"biz_101": "development", "biz_123": "heldout_family"},
    }
    (tmp_path / "q1.json").write_text(json.dumps({"model_calls": 3, "elapsed_time": 2.25}), encoding="utf-8")

    result = summarize_runtime(questions, answers, manifest, tmp_path)

    assert result["overall"] == {"traces": 1, "model_calls": 3, "solver_elapsed_sec": 2.25}
    assert result["groups"]["cohort"]["development"]["model_calls"] == 3


def test_benchmark_requires_requested_offline_model(monkeypatch) -> None:
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": [{"id": "available-model"}]}

    monkeypatch.setattr("scripts.benchmark.run_train_benchmark.httpx.get", lambda *args, **kwargs: Response())
    require_model_endpoint("http://localhost:8000/v1", "available-model", "EMPTY")
    with pytest.raises(ValueError, match="not listed"):
        require_model_endpoint("http://localhost:8000/v1", "other-model", "EMPTY")
