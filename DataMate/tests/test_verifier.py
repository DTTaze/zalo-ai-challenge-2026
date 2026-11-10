import pytest
from src.domain.verifier import verify_decision


def test_verifier_suspicious_zero_gate():
    # 1. Suspicious zero on an active sales question where evidence had 0 rows
    qid = "q_test_1"
    raw_pred = {"id": qid, "type": "number", "answer": 0}
    q = "hôm nay cửa hàng có bao nhiêu đơn"
    norm_q = "hôm nay cửa hàng có bao nhiêu đơn"
    last_res = {"value": 0, "evidence": {"days_with_valid_sales": 0}}
    attempts = []

    res = verify_decision(qid, raw_pred, q, norm_q, last_res, attempts)
    assert not res.is_safe
    assert res.final_pred["type"] == "abstain"


def test_verifier_extreme_percent_gate():
    qid = "q_test_2"
    raw_pred = {"id": qid, "type": "percent", "answer": 284901600.0}
    q = "tăng bao nhiêu %"
    res = verify_decision(qid, raw_pred, q, q, None, [])
    assert not res.is_safe
    assert res.final_pred["type"] == "abstain"


def test_verifier_best_seller_revenue_gate():
    qid = "q_test_3"
    raw_pred = {"id": qid, "type": "string", "answer": "Dầu ăn"}
    q = "món nào bán chạy nhất tháng 6/2026"
    attempts = [
        {
            "decision": {
                "mode": "tool",
                "tool": "rank",
                "args": {"metric": {"op": "sum", "column": "Thành tiền", "number_kind": "money"}}
            }
        }
    ]
    res = verify_decision(qid, raw_pred, q, q, None, attempts)
    assert not res.is_safe
    assert res.final_pred["type"] == "abstain"


def test_verifier_safe_valid_prediction():
    qid = "q_test_4"
    raw_pred = {"id": qid, "type": "number", "answer": 424548600}
    q = "quý 2 năm 2026 cửa hàng bán được tổng cộng bao nhiêu tiền"
    last_res = {"value": 424548600, "evidence": {"days_with_valid_sales": 90}}
    res = verify_decision(qid, raw_pred, q, q, last_res, [])
    assert res.is_safe
    assert res.final_pred["answer"] == 424548600

