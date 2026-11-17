"""Write a local-file manifest for the packaged inference and training assets (LifeMate ZAC 2026)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def describe(root: Path, base: Path) -> list[dict[str, object]]:
    files = []
    if not root.exists():
        return files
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
    if not path.is_file():
        return 0
    with path.open("rb") as stream:
        return sum(1 for _ in stream)


def main() -> None:
    code = Path(__file__).resolve().parents[1]
    train = code / "training_code" / "data" / "train"
    models_dir = code / "models"
    
    manifest = {
        "challenge": "Zalo AI Challenge 2026 - LifeMate",
        "training_source": "Zalo AI Challenge 2026 LifeMate train split + SFT E1P2 trajectories",
        "asr_model": {
            "name": "Gipformer 68M RNN-T ONNX",
            "source": "https://huggingface.co/hugebenevolence/lifemate-final",
            "parameters": "68M",
            "runtime": "sherpa-onnx (CPU 4-threads, 0% GPU VRAM)",
        },
        "llm_model": {
            "name": "Qwen/Qwen3.5-4B",
            "parameters": "4.0B (< 5.0B rule limit)",
            "context_length": 16384,
            "lora_adapters": ["llm-lora-p1", "llm-lora-e1", "llm-lora-synth"],
        },
        "total_parameters": "~4.1B (< 6.0B system limit)",
        "training_files": describe(train, code),
        "model_files": describe(models_dir, code),
    }
    output = code / "training_code" / "data_manifest.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {output}: {len(manifest['training_files'])} training files, {len(manifest['model_files'])} model files")


if __name__ == "__main__":
    main()
