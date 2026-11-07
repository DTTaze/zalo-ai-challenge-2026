"""Unit tests for DataMate sanitizer and official Penalized Accuracy (PA) evaluator."""

from __future__ import annotations

import unicodedata

from src.domain.evaluator import evaluate_predictions, score_single_prediction
from src.domain.sanitizer import round_half_up, sanitize_submission_record


def test_round_half_up_vietnamese_accounting():
    # Rulebook §3/§9: 0.5 rounds UP (not Python banker's rounding)
    assert round_half_up(2.5, 0) == 3
    assert round_half_up(4.5, 0) == 5
    assert round_half_up(12.345, 2) == 12.35


def test_sanitizer_degrades_corrupt_values_to_abstain():
    assert sanitize_submission_record("q1", {"type": "number", "answer": float("nan")}) == {
        "id": "q1",
        "type": "abstain",
    }
    assert sanitize_submission_record("q2", {"type": "number", "answer": "4.820.000đ"}) == {
        "id": "q2",
        "type": "abstain",
    }
    assert sanitize_submission_record("q3", {"type": "date", "answer": "15/08/2026"}) == {
        "id": "q3",
        "type": "date",
        "answer": "2026-08-15",
    }
    assert sanitize_submission_record("q4", {"type": "percent", "answer": -12.456}) == {
        "id": "q4",
        "type": "percent",
        "answer": -12.46,
    }


def test_string_matching_with_aliases_and_unicode_nfc():
    nfd_name = unicodedata.normalize("NFD", "Xi măng Hà Tiên PCB40 bao 50kg")
    ref = {"id": "q_s", "type": "string", "answer": "Xi măng Hà Tiên PCB40 bao 50kg", "alias": ["SP0001"]}
    assert score_single_prediction({"id": "q_s", "type": "string", "answer": nfd_name}, ref) == (1, "correct")
    assert score_single_prediction({"id": "q_s", "type": "string", "answer": "sp-0001"}, ref) == (1, "correct")
    assert score_single_prediction({"id": "q_s", "type": "string", "answer": "Xi mang Ha Tien PCB40 bao 50kg"}, ref) == (
        -1,
        "wrong_value",
    )


def test_table_row_order_insensitivity_and_aliases():
    ref = {
        "id": "q_t",
        "type": "table",
        "answer": {
            "columns": ["khach_hang", "so_tien_no"],
            "rows": [["Chị Lan", 3200000], ["Anh Tú", 1500000]],
        },
        "alias": [["KH001"], ["KH002"]],
    }
    pred = {
        "id": "q_t",
        "type": "table",
        "answer": {
            "columns": ["ten_khach", "no"],
            "rows": [["KH002", 1500000], ["chị lan.", 3200000]],
        },
    }
    assert score_single_prediction(pred, ref) == (1, "correct")


def test_penalized_accuracy_formula():
    refs = [
        {"id": "q1", "type": "number", "answer": 100, "alias": []},
        {"id": "q2", "type": "unanswerable", "answer": None, "alias": []},
        {"id": "q3", "type": "boolean", "answer": True, "alias": []},
        {"id": "q4", "type": "number", "answer": 50, "alias": []},
    ]
    preds = {
        "q1": {"id": "q1", "type": "number", "answer": 100},        # +1
        "q2": {"id": "q2", "type": "number", "answer": 0},          # -1 (answered unanswerable!)
        "q3": {"id": "q3", "type": "abstain"},                      #  0
        # q4 missing -> abstain                                     #  0
    }
    report = evaluate_predictions(preds, refs)
    assert report["correct"] == 1
    assert report["wrong"] == 1
    assert report["abstain"] == 2
    assert report["penalized_accuracy"] == 0.0
