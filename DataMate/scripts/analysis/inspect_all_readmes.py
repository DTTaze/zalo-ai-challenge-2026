"""Inspect the first lines of README files across all businesses."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
biz_dir = ROOT_DIR / "datasets" / "public_test" / "data"

if not biz_dir.exists():
    print(f"Error: {biz_dir} does not exist.")
    sys.exit(1)

for b in sorted(biz_dir.iterdir()):
    if b.is_dir():
        readme = b / "README.md"
        if readme.exists():
            text = readme.read_text(encoding="utf-8")
            lines = [line for line in text.splitlines() if line.strip()]
            print(f"=== {b.name} ===")
            print("First 3 lines:\n" + "\n".join(lines[:3]))

