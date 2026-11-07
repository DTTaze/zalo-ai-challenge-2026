from src.app.reporting import evaluation_summary, format_prediction_progress


def test_progress_format_and_evaluation_summary():
    question = {"id": "q1", "business_id": "shop"}
    prediction = {"id": "q1", "type": "number", "answer": 5}
    reference = {"id": "q1", "type": "number", "answer": 5}
    line = format_prediction_progress(
        1, 2, question, prediction, {"turns_used": 1, "elapsed_time": 2.5}, reference
    )
    assert "[1/2] q1 (shop)" in line
    assert "✅+1" in line
    summary = evaluation_summary({"q1": prediction}, [reference])
    assert summary["penalized_accuracy"] == 1.0
    assert "details" not in summary
