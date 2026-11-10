"""Scan public test questions for date format patterns like 10/26, 3/25."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]

questions_path = ROOT_DIR / "datasets" / "public_test" / "questions.jsonl"
if not questions_path.exists():
    print(f"Error: {questions_path} does not exist.")
    sys.exit(1)

with questions_path.open(encoding="utf-8") as f:
    qs = [json.loads(line) for line in f if line.strip()]

matches = []
for q in qs:
    text = q["question"]
    if re.search(r"\b\d{1,2}/2[56]\b", text):
        matches.append((q["id"], q.get("business_id", ""), text))

print(f"Total questions matching \\b\\d{{1,2}}/2[56]\\b: {len(matches)}")
for qid, biz, text in matches[:15]:
    print(f"[{biz}] {text}")

