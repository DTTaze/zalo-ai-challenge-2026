"""Count number of questions per business in public test dataset."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]

questions_path = ROOT_DIR / "datasets" / "public_test" / "questions.jsonl"
if not questions_path.exists():
    print(f"Error: {questions_path} does not exist.")
    sys.exit(1)

with questions_path.open(encoding="utf-8") as f:
    qs = [json.loads(line) for line in f if line.strip()]

counts = Counter(q.get("business_id", "unknown") for q in qs)
for biz, count in sorted(counts.items()):
    print(f"{biz}: {count}")
print(f"Total: {len(qs)}")

