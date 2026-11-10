"""Audit source-row accounting and queryability across train and public shops.

Run: python -m scripts.benchmark.audit_ingestion --output benchmarks/ingestion_audit.json
"""

from __future__ import annotations

import argparse
import json
import tempfile
import time
from pathlib import Path
from typing import Any

from src.data.data_store import BusinessStore
from src.data.profiler import compile_business_bundle


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def audit_shop(split_dir: Path, shop: str, cache_root: Path) -> dict[str, Any]:
    cold_start = time.perf_counter()
    meta = compile_business_bundle(split_dir, shop, cache_root, force_rebuild=True)
    cold_sec = time.perf_counter() - cold_start
    warm_start = time.perf_counter()
    cached = compile_business_bundle(split_dir, shop, cache_root)
    warm_sec = time.perf_counter() - warm_start

    manifest = meta["schema_manifest"]
    sources = manifest.get("source") if manifest.get("pipeline") != "common" else manifest.get("tables")
    sources = sources or {}
    audits = {table: details.get("source_row_audit", {}) for table, details in sources.items()}
    missing_audits = sorted(table for table, audit in audits.items() if not audit)
    unaccounted = sum(int(audit.get("unaccounted", 0)) for audit in audits.values())
    normalized = manifest.get("normalization_row_audit", {})
    unresolved = sum(int(audit.get("unresolved_rows", 0)) for audit in normalized.values())

    catalog_start = time.perf_counter()
    catalog = BusinessStore(meta).catalog()
    catalog_sec = time.perf_counter() - catalog_start
    problems = []
    if not sources:
        problems.append("no_source_tables")
    if missing_audits:
        problems.append("missing_source_row_audit")
    if unaccounted:
        problems.append("unaccounted_source_rows")
    if unresolved:
        problems.append("unresolved_normalization_rows")
    if not catalog:
        problems.append("empty_query_catalog")
    if meta["bundle_pkl"] != cached["bundle_pkl"]:
        problems.append("warm_cache_miss")
    return {
        "split": split_dir.name, "shop": shop,
        "normalization": manifest.get("pipeline", "public_legacy"),
        "source_tables": len(sources), "catalog_tables": len(catalog),
        "source_rows": sum(int(audit.get("records_total", 0)) for audit in audits.values()),
        "source_unaccounted": unaccounted,
        "normalization_unresolved": unresolved,
        "missing_audit_tables": missing_audits,
        "cold_compile_sec": round(cold_sec, 3),
        "warm_lookup_sec": round(warm_sec, 3),
        "catalog_build_sec": round(catalog_sec, 3),
        "problems": problems,
    }


def run_audit(splits: list[Path], output: Path) -> dict[str, Any]:
    shops: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="datamate_ingestion_audit_") as tmp:
        cache = Path(tmp)
        for split in splits:
            for shop_dir in sorted((split / "data").iterdir()):
                if not shop_dir.is_dir():
                    continue
                try:
                    report = audit_shop(split, shop_dir.name, cache)
                except Exception as exc:
                    report = {"split": split.name, "shop": shop_dir.name,
                              "problems": ["compile_or_query_failed"],
                              "error": f"{type(exc).__name__}: {exc}"}
                shops.append(report)
                print(json.dumps({"split": report["split"], "shop": report["shop"],
                                  "problems": report["problems"]}, ensure_ascii=False), flush=True)
    summary = {
        "shops": len(shops),
        "failed_shops": sum(bool(item["problems"]) for item in shops),
        "source_unaccounted": sum(item.get("source_unaccounted", 0) for item in shops),
        "normalization_unresolved": sum(item.get("normalization_unresolved", 0) for item in shops),
        "cold_compile_sec": round(sum(item.get("cold_compile_sec", 0.0) for item in shops), 3),
        "warm_lookup_sec": round(sum(item.get("warm_lookup_sec", 0.0) for item in shops), 3),
    }
    result = {"summary": summary, "shops": shops}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-dir", type=Path, default=PROJECT_ROOT / "datasets" / "train")
    parser.add_argument("--public-dir", type=Path, default=PROJECT_ROOT / "datasets" / "public_test")
    parser.add_argument("--output", type=Path, default=PROJECT_ROOT / "benchmarks" / "ingestion_audit.json")
    args = parser.parse_args()
    result = run_audit([args.train_dir, args.public_dir], args.output)
    print(json.dumps(result["summary"], ensure_ascii=False))
    return 1 if result["summary"]["failed_shops"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
