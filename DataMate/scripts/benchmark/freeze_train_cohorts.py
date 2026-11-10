"""Freeze a 120-question train pilot and shop/schema holdouts before tuning."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from src.domain.benchmark_cohorts import cohort_for_shop, select_pilot, shop_families


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-dir", type=Path, default=PROJECT_ROOT / "datasets" / "train")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "benchmarks" / "train")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--per-shop", type=int, default=4)
    parser.add_argument("--force", action="store_true", help="Replace an existing frozen cohort")
    args = parser.parse_args()

    questions_path = args.train_dir / "questions.jsonl"
    answers_path = args.train_dir / "answers.jsonl"
    questions = read_jsonl(questions_path)
    answers = read_jsonl(answers_path)
    answer_ids = [answer["id"] for answer in answers]
    if len(answer_ids) != len(set(answer_ids)):
        raise ValueError("Duplicate answer IDs")
    references = {answer["id"]: answer for answer in answers}
    selected = select_pilot(questions, references, per_shop=args.per_shop, seed=args.seed)
    families = shop_families()
    cohorts = {shop: cohort_for_shop(shop) for shop in sorted(families)}
    metadata = {
        "version": 1,
        "seed": args.seed,
        "per_shop": args.per_shop,
        "question_sha256": sha256(questions_path),
        "answer_sha256": sha256(answers_path),
        "question_count": len(questions),
        "pilot_count": len(selected),
        "pilot_file": f"pilot_{len(selected)}.jsonl",
        "pilot_by_type": dict(sorted(Counter(references[q["id"]]["type"] for q in selected).items())),
        "pilot_by_shop": dict(sorted(Counter(q["business_id"] for q in selected).items())),
        "families": families,
        "cohorts": cohorts,
        "cohort_shop_counts": dict(sorted(Counter(cohorts.values()).items())),
    }
    ids = "".join(question["id"] + "\n" for question in selected)
    pilot = "".join(json.dumps(question, ensure_ascii=False) + "\n" for question in selected)
    metadata["pilot_ids_sha256"] = hashlib.sha256(ids.encode("utf-8")).hexdigest()
    outputs = {
        args.output_dir / f"pilot_{len(selected)}.ids": ids,
        args.output_dir / metadata["pilot_file"]: pilot,
        args.output_dir / "cohorts.json": json.dumps(metadata, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
    }
    conflicts = [path for path, content in outputs.items() if path.exists() and path.read_text(encoding="utf-8") != content]
    if conflicts and not args.force:
        raise FileExistsError(f"Frozen cohort differs; pass --force to replace: {conflicts}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8", newline="\n")
    print(f"Pilot {len(selected)} questions / {len(families)} shops; cohorts: {metadata['cohort_shop_counts']}")
    print(f"Answer types: {metadata['pilot_by_type']}")


if __name__ == "__main__":
    main()
