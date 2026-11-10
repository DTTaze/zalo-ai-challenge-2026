import json
from pathlib import Path

train_path = Path("LifeMate/datasets/train+public_test/train/train.jsonl")
with open(train_path, "r", encoding="utf-8") as f:
    for i in range(5):
        line = f.readline()
        if not line:
            break
        data = json.loads(line)
        print(f"Sample {data.get('id')}:")
        print("  audio_text:", repr(data.get("audio_text", "")))
        lbl = data.get("label", {})
        calls = lbl.get("tool_calls", [])
        print(f"  label tool_calls count: {len(calls)}")
        for tc in calls:
            print("    call:", tc.get("name"), tc.get("arguments"))
        res = lbl.get("tool_results", [])
        print(f"  label tool_results count: {len(res)}")
        for r in res[:2]:
            print("    res:", str(r)[:80])
