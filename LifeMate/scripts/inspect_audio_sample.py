import json
from pathlib import Path

train_path = Path("LifeMate/datasets/train+public_test/train/train.jsonl")
with open(train_path, "r", encoding="utf-8") as f:
    d = json.loads(f.readline())
    print("id:", d["id"])
    print("audio:", d.get("audio"))
    print("audio_text:", d.get("audio_text"))
    print("history len:", len(d.get("history", [])))
    for h in d.get("history", []):
        print("  h role:", h.get("role"), "audio:", h.get("audio"), "text:", h.get("text", "")[:30])
