import pytest
from P1.evaluation.official_metric import compute_token_f1, args_match, evaluate_sample_official

def test_token_f1():
    assert compute_token_f1("phòng khách", "phòng khách") == 1.0
    assert compute_token_f1("mua sữa tươi vinamilk", "mua sữa vinamilk") > 0.6
    assert compute_token_f1("báo thức", "hoàn toàn khác") == 0.0

def test_args_match():
    # Fuzzy match
    assert args_match({"title": "mua sữa tươi vinamilk"}, {"title": "mua sữa vinamilk"}) is True
    # Non-fuzzy exact
    assert args_match({"speed": 3}, {"speed": 3}) is True
    assert args_match({"speed": 3}, {"speed": 2}) is False
    assert args_match({"power": "on"}, {"power": "on"}) is True
    assert args_match({"power": "on"}, {"power": "off"}) is False

def test_evaluate_sample_official_empty_gold():
    # Gold empty, pred empty -> 1.0
    s, m, u, g = evaluate_sample_official([], [], "hash1", "hash1")
    assert s == 1.0
    # Gold empty, pred not empty -> 0.0
    s, m, u, g = evaluate_sample_official([{"name": "foo", "arguments": {}}], [], "hash1", "hash1")
    assert s == 0.0

def test_evaluate_sample_official_hash_mismatch():
    calls = [{"name": "foo", "arguments": {"x": 1}}]
    s, m, u, g = evaluate_sample_official(calls, calls, "hash1", "hash2")
    assert s == 0.0

def test_evaluate_sample_official_matched():
    gold = [{"name": "alarm.create", "arguments": {"time": "06:00", "label": "thức dậy"}}]
    pred = [{"name": "alarm.create", "arguments": {"time": "06:00", "label": "thức dậy sáng"}}]
    s, m, u, g = evaluate_sample_official(pred, gold, "hash1", "hash1")
    assert s == 1.0
    assert m == 1
    assert u == 0
    assert g == 1

