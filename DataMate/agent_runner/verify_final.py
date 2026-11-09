import json
import os

with open("DataMate/datasets/public_test/questions.jsonl", "r", encoding="utf-8") as f:
    target_ids = [json.loads(line)["id"] for line in f if json.loads(line).get("business_id") == "dev_002"]

print(f"Target dev_002 questions count: {len(target_ids)}")

for sub_path in ["DataMate/submissions/submission_dev002.jsonl", "DataMate/submissions/submission_dev_002.jsonl"]:
    with open(sub_path, "r", encoding="utf-8") as f:
        lines = [json.loads(l) for l in f]
    assert len(lines) == len(target_ids), f"Length mismatch in {sub_path}"
    sub_ids = [l["id"] for l in lines]
    assert sub_ids == target_ids, f"ID order mismatch in {sub_path}"
    print(f"Verified {sub_path}: {len(lines)} lines perfectly match target IDs.")

missing_logs = []
for qid in target_ids:
    log_p = f"DataMate/logs/agent_inferences/{qid}.json"
    if not os.path.exists(log_p):
        missing_logs.append(qid)
    else:
        with open(log_p, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert data["id"] == qid
            assert data["business_id"] == "dev_002"
            assert "final_answer" in data

print(f"Inference logs check: {len(target_ids) - len(missing_logs)} / {len(target_ids)} present and valid.")
