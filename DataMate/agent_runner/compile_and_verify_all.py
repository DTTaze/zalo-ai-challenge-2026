import json
import os
import re

print("=================================================================")
print("Compiling and Verifying Full Submission (1000 Questions)...")
print("=================================================================")

questions_path = "DataMate/datasets/public_test/questions.jsonl"
logs_dir = "DataMate/logs/agent_inferences"
submissions_dir = "DataMate/submissions"

with open(questions_path, "r", encoding="utf-8") as f:
    questions = [json.loads(line) for line in f if line.strip()]

print(f"Total questions loaded: {len(questions)}")

# Load answers from each business submission file
biz_submissions = {}
for q in questions:
    biz = q["business_id"]
    if biz not in biz_submissions:
        sub_p1 = os.path.join(submissions_dir, f"submission_{biz}.jsonl")
        sub_p2 = os.path.join(submissions_dir, f"submission_{biz.replace('_', '')}.jsonl")
        target_p = sub_p1 if os.path.exists(sub_p1) else sub_p2
        
        with open(target_p, "r", encoding="utf-8") as sf:
            biz_submissions[biz] = {item["id"]: item for item in [json.loads(l) for l in sf if l.strip()]}
        print(f"Loaded {len(biz_submissions[biz])} answers for {biz} from {os.path.basename(target_p)}")

final_submission = []
missing_logs = []
schema_errors = []

valid_types = {"number", "percent", "date", "boolean", "string", "list", "table", "unanswerable"}

for idx, q in enumerate(questions):
    qid = q["id"]
    biz = q["business_id"]
    
    # 1. Check log
    log_file = os.path.join(logs_dir, f"{qid}.json")
    if not os.path.exists(log_file):
        missing_logs.append(qid)
    else:
        try:
            with open(log_file, "r", encoding="utf-8") as lf:
                log_data = json.load(lf)
                assert log_data["id"] == qid
                assert log_data["business_id"] == biz
                assert "final_answer" in log_data
                assert "reasoning" in log_data and len(log_data["reasoning"]) > 0
        except Exception as e:
            schema_errors.append(f"Log error for {qid}: {e}")

    # 2. Get answer from business submission
    ans_item = biz_submissions[biz].get(qid)
    if not ans_item:
        schema_errors.append(f"Missing answer for {qid} in {biz}")
        continue
        
    ans_type = ans_item.get("type")
    if ans_type not in valid_types:
        schema_errors.append(f"Invalid answer type '{ans_type}' for {qid}")
        
    if ans_type == "unanswerable":
        if "reason" not in ans_item or not isinstance(ans_item["reason"], str):
            schema_errors.append(f"Unanswerable question {qid} missing string 'reason'")
    else:
        if "answer" not in ans_item:
            schema_errors.append(f"Question {qid} missing 'answer'")
            
    final_submission.append(ans_item)

print("\n--- Verification Results ---")
print(f"Missing logs: {len(missing_logs)}")
print(f"Schema errors: {len(schema_errors)}")
if schema_errors:
    for err in schema_errors[:10]:
        print(" ", err)

assert len(final_submission) == 1000, f"Expected 1000 answers, got {len(final_submission)}"
assert len(missing_logs) == 0, f"Expected 0 missing logs, got {len(missing_logs)}"
assert len(schema_errors) == 0, f"Expected 0 schema errors, got {len(schema_errors)}"

# Write final submission files
out_final_1 = os.path.join(submissions_dir, "submission.jsonl")
out_final_2 = os.path.join(submissions_dir, "submission_final.jsonl")

for out_p in [out_final_1, out_final_2]:
    with open(out_p, "w", encoding="utf-8") as out_f:
        for item in final_submission:
            out_f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"Successfully saved {len(final_submission)} answers to {out_p}")

# Type distribution
type_counts = {}
for item in final_submission:
    t = item.get("type")
    type_counts[t] = type_counts.get(t, 0) + 1

print("\n--- Final Submission Answer Type Distribution ---")
for t, count in sorted(type_counts.items(), key=lambda x: -x[1]):
    print(f"  {t:<15}: {count} ({count/10:.1f}%)")

print("\nALL CHECKS PASSED PERFECTLY!")

