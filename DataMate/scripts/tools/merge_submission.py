"""Merge fixed business predictions into main submission file and validate final format."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Add DataMate root to sys.path
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def merge_and_validate(main_path: Path, patch_path: Path, output_path: Path, expected_total: int = 1000):
    # Load patch predictions
    patch_preds = {}
    with patch_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                item = json.loads(line)
                patch_preds[item["id"]] = item
    print(f"Loaded {len(patch_preds)} patch predictions from {patch_path}")

    # Load main predictions and replace with patch
    merged = {}
    with main_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                item = json.loads(line)
                merged[item["id"]] = item
    print(f"Loaded {len(merged)} predictions from main file {main_path}")

    replaced_cnt = 0
    for qid, p in patch_preds.items():
        if qid in merged:
            replaced_cnt += 1
        merged[qid] = p
    print(f"Replaced {replaced_cnt} predictions with patch values")

    # Load original questions to preserve exact order
    questions_file = ROOT_DIR / "datasets" / "public_test" / "questions.jsonl"
    ordered_ids = []
    if questions_file.exists():
        with questions_file.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    ordered_ids.append(json.loads(line)["id"])
    else:
        ordered_ids = list(merged.keys())

    # Write merged predictions in original question order
    written_cnt = 0
    with output_path.open("w", encoding="utf-8") as f:
        for qid in ordered_ids:
            if qid in merged:
                pred = merged[qid]
                record = {
                    "id": pred["id"],
                    "type": pred["type"],
                    "answer": pred["answer"],
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                written_cnt += 1

    print(f"Wrote {written_cnt} predictions to {output_path}")
    if written_cnt == expected_total:
        print(f"SUCCESS: Exact match with expected total {expected_total} questions!")
    else:
        print(f"WARNING: Output has {written_cnt} rows, expected {expected_total}")


def main():
    parser = argparse.ArgumentParser(description="Merge patch predictions into main submission.")
    parser.add_argument("--main", type=Path, default=ROOT_DIR / "submissions" / "submission_public_test_vllm.jsonl")
    parser.add_argument("--patch", type=Path, default=ROOT_DIR / "submissions" / "submission_dev012_rerun.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT_DIR / "submissions" / "submission.jsonl")
    parser.add_argument("--expected", type=int, default=1000)
    args = parser.parse_args()

    merge_and_validate(args.main, args.patch, args.output, args.expected)


if __name__ == "__main__":
    main()

