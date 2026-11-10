"""Export the refactored public test databases and their combined SQLite copy."""

from __future__ import annotations

import argparse
import shutil
import time
from contextlib import suppress
from pathlib import Path
from uuid import uuid4

from src.data.profiler import compile_business_bundle
from src.data.schema_normalizer import SUPPORTED
from src.data.sqlite_export import write_combined_sqlite


def _publish(temporary: Path, target: Path, attempts: int = 10) -> None:
    for attempt in range(attempts):
        try:
            temporary.replace(target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.5)


def _export_combined(output: Path, individual: Path) -> None:
    target = output / "public_test_all.sqlite"
    temporary = output / f".public_test_all.{uuid4().hex}.sqlite"
    sources = {business: individual / f"{business}.sqlite" for business in sorted(SUPPORTED)}
    try:
        total = write_combined_sqlite(temporary, sources)
    except BaseException:
        with suppress(OSError):
            temporary.unlink(missing_ok=True)
        raise
    _publish(temporary, target, attempts=60)
    print(f"{target.name}: {total} tables from {len(sources)} businesses", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[2]
    parser.add_argument("--split", type=Path, default=root / "datasets" / "public_test")
    parser.add_argument("--output", type=Path, default=root / "databases" / "refactored")
    parser.add_argument("--cache", type=Path, default=root / ".cache" / "schema_refactor")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--business", choices=sorted(SUPPORTED), nargs="+")
    mode.add_argument("--combined-only", action="store_true", help="Merge existing refactored files without rebuilding them")
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    if args.combined_only and args.rebuild:
        parser.error("--combined-only cannot be used with --rebuild")
    args.output.mkdir(parents=True, exist_ok=True)
    individual = args.output / "public_test"
    if not individual.is_dir():
        individual = args.output
    if args.combined_only:
        _export_combined(args.output, individual)
        return
    for business in args.business or sorted(SUPPORTED):
        meta = compile_business_bundle(
            args.split, business, args.cache, args.rebuild,
            normalization_mode="legacy_public_export",
        )
        target = individual / f"{business}.sqlite"
        temporary = individual / f".{business}.{uuid4().hex}.sqlite"
        try:
            shutil.copyfile(meta["normalized_sqlite"], temporary)
            _publish(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"{business}: {len(meta['table_keys'])} tables", flush=True)
    if not args.business:
        _export_combined(args.output, individual)


if __name__ == "__main__":
    main()
