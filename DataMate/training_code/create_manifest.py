"""Write a local-file manifest for the packaged inference and training assets."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def describe(root: Path, base: Path) -> list[dict[str, object]]:
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or ".cache" in path.parts:
            continue
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
                digest.update(chunk)
        files.append({
            "path": str(path.relative_to(base)).replace("\\", "/"),
            "size_bytes": path.stat().st_size,
            "sha256": digest.hexdigest(),
        })
    return files


def line_count(path: Path) -> int:
    with path.open("rb") as stream:
        return sum(1 for _ in stream)


def main() -> None:
    code = Path(__file__).resolve().parents[1]
    train = code / "training_code" / "data" / "train"
    model = code / "models" / "Qwen2.5-14B-Instruct-AWQ"
    if not train.is_dir() or not model.is_dir():
        raise SystemExit("Training split or inference model is missing")
    manifest = {
        "training_source": "Zalo AI Challenge 2026 DataMate provided train split",
        "model_source": "https://huggingface.co/Qwen/Qwen2.5-14B-Instruct-AWQ",
        "model_revision": "539535859b135b0244c91f3e59816150c8056698",
        "training_question_count": line_count(train / "questions.jsonl"),
        "training_answer_count": line_count(train / "answers.jsonl"),
        "training_files": describe(train, code),
        "model_files": describe(model, code),
    }
    output = code / "training_code" / "data_manifest.json"
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}: {len(manifest['training_files'])} training files, {len(manifest['model_files'])} model files")


if __name__ == "__main__":
    main()
