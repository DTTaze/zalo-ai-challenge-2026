"""Resume and verify the pinned Qwen checkpoint before building the image."""

from __future__ import annotations

import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

REVISION = "539535859b135b0244c91f3e59816150c8056698"
MODEL_DIR = Path(__file__).resolve().parents[2] / "models" / "Qwen2.5-14B-Instruct-AWQ"
BASE_URL = f"https://huggingface.co/Qwen/Qwen2.5-14B-Instruct-AWQ/resolve/{REVISION}/"
SHARDS = {
    "model-00001-of-00003.safetensors": (3988804408, "4e874dc3b1febb5b22fe74a8793066ae430d90cdbc51765d0a4eb44a82a1fbbd"),
    "model-00002-of-00003.safetensors": (3968309440, "b3b25da74cc854cdc726956f8152f1dda8519c7bb7d4724ac12c1312463e61c8"),
    "model-00003-of-00003.safetensors": (2023056736, "25b97bf28033ed4560387293ce76bd3dc55a22882fea005a10c137b6478dae85"),
}
SMALL_FILES = (
    "LICENSE", "README.md", "config.json", "generation_config.json",
    "merges.txt", "model.safetensors.index.json", "tokenizer.json",
    "tokenizer_config.json", "vocab.json",
)
BLOCK = 64 * 1024 * 1024


def download_small(name: str) -> None:
    response = requests.get(BASE_URL + name, timeout=60)
    response.raise_for_status()
    (MODEL_DIR / name).write_bytes(response.content)


def download(name: str, expected: tuple[int, str]) -> None:
    size, checksum = expected
    path = MODEL_DIR / name
    if path.exists() and path.stat().st_size > size:
        raise RuntimeError(f"Oversized file: {path}")
    while not path.exists() or path.stat().st_size < size:
        offset = path.stat().st_size if path.exists() else 0
        end = min(offset + BLOCK, size) - 1
        for attempt in range(1, 7):
            try:
                response = requests.get(
                    BASE_URL + name,
                    headers={"Range": f"bytes={offset}-{end}"},
                    stream=True,
                    timeout=(15, 60),
                )
                response.raise_for_status()
                wanted = f"bytes {offset}-{end}/{size}"
                if response.status_code != 206 or response.headers.get("Content-Range") != wanted:
                    raise RuntimeError(f"Unexpected range response for {name}: {response.status_code}")
                with path.open("ab") as output:
                    for chunk in response.iter_content(1024 * 1024):
                        output.write(chunk)
                response.close()
                if path.stat().st_size != end + 1:
                    raise RuntimeError(f"Short range response for {name}")
                print(f"{name}: {path.stat().st_size}/{size} bytes", flush=True)
                break
            except (requests.RequestException, OSError, RuntimeError):
                if attempt == 6:
                    raise
                time.sleep(attempt * 2)
                offset = path.stat().st_size if path.exists() else 0
                end = min(offset + BLOCK, size) - 1
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != checksum:
        raise RuntimeError(f"SHA-256 mismatch: {path}")
    print(f"Verified {name}", flush=True)


if __name__ == "__main__":
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for filename in SMALL_FILES:
        download_small(filename)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda item: download(*item), SHARDS.items()))
