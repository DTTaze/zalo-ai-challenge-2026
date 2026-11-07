import json

from src.data.dataset import DatasetSplit, RunSelection, pending_questions, select_stratified_questions


def test_dataset_load_filter_and_pending(tmp_path):
    questions = [
        {"id": "q1", "business_id": "a", "question": "one"},
        {"id": "q2", "business_id": "b", "question": "two"},
        {"id": "q3", "business_id": "a", "question": "three"},
    ]
    answers = [
        {"id": "q1", "type": "number", "answer": 1},
        {"id": "q2", "type": "string", "answer": "two"},
        {"id": "q3", "type": "number", "answer": 3},
    ]
    (tmp_path / "questions.jsonl").write_text(
        "\n".join(json.dumps(item) for item in questions), encoding="utf-8"
    )
    (tmp_path / "answers.jsonl").write_text(
        "\n".join(json.dumps(item) for item in answers), encoding="utf-8"
    )

    dataset = DatasetSplit.load(tmp_path)
    selected = dataset.select(RunSelection(business_id="a", question_ids={"q1", "q3"}))
    assert [question["id"] for question in selected] == ["q1", "q3"]
    pending = pending_questions(
        selected,
        {"q1": {"id": "q1", "type": "number"}, "q3": {"id": "q3", "type": "abstain"}},
        retry_abstain=True,
    )
    assert [question["id"] for question in pending] == ["q3"]


def test_stratified_selection_is_stable_and_covers_types():
    questions = [
        {"id": f"q{i}", "business_id": "shop", "question": str(i)} for i in range(8)
    ]
    references = {
        f"q{i}": {"id": f"q{i}", "type": "table" if i < 2 else "number"} for i in range(8)
    }
    first = select_stratified_questions(questions, references, 4, seed=17)
    second = select_stratified_questions(questions, references, 4, seed=17)
    assert first == second
    assert {references[item["id"]]["type"] for item in first} == {"table", "number"}
