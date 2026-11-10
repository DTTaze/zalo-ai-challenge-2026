import json
from pathlib import Path

train_path = Path("LifeMate/datasets/train+public_test/train/train.jsonl")
total_samples = 0
total_steps = 0
empty_samples = 0
call_result_mismatch = 0

with open(train_path, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip(): continue
        total_samples += 1
        data = json.loads(line)
        lbl = data.get("label", {})
        calls = lbl.get("tool_calls", [])
        results = lbl.get("tool_results", [])
        if len(calls) != len(results):
            call_result_mismatch += 1
        if len(calls) == 0:
            empty_samples += 1
            total_steps += 1 # 1 step: finish
        else:
            total_steps += len(calls) + 1 # each call + 1 finish step

print(f"Total train samples: {total_samples}")
print(f"Empty samples: {empty_samples}")
print(f"Call-Result length mismatch count: {call_result_mismatch}")
print(f"Total multi-turn ReAct training steps: {total_steps}")
