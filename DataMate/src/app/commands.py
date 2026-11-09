"""Application command handlers reusable outside argparse."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
from pathlib import Path
from typing import Any

from src.app.config import DataMateConfig, resolve_browser_profile
from src.domain.evaluator import evaluate_predictions, load_jsonl_map


def login(config: DataMateConfig, profile: Path | None = None, channel: str | None = None) -> None:
    from src.app.browser_profile import BrowserProfile

    profile_path = resolve_browser_profile(profile or config.browser_profile_dir)
    browser_channel = channel or config.browser_channel
    BrowserProfile(profile_path, browser_channel).open_login(config.chatgpt_url)
    print(f"Opened {browser_channel} with profile: {profile_path}")
    print("Complete sign-in and MFA, then close every window using this profile before predict.")


def profile_dataset(data_dir: Path, config: DataMateConfig, *, rebuild: bool = False) -> None:
    from src.data.profiler import compile_business_bundle

    businesses = sorted(path.name for path in (data_dir / "data").iterdir() if path.is_dir())
    for index, business in enumerate(businesses, 1):
        meta = compile_business_bundle(data_dir, business, config.cache_dir, force_rebuild=rebuild)
        print(
            f"[{index}/{len(businesses)}] Cached {business}: {len(meta['table_keys'])} tables, "
            f"{len(meta['combined_keys'])} combined groups",
            flush=True,
        )


def run_query(data_dir: Path, business: str, plan_file: Path, config: DataMateConfig) -> dict[str, Any]:
    from src.data.data_store import BusinessStore
    from src.data.profiler import compile_business_bundle
    from src.data.query_tools import execute_tool

    meta = compile_business_bundle(data_dir, business, config.cache_dir)
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    result = execute_tool(BusinessStore(meta), plan)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return result


def build_databases(data_dir: Path, config: DataMateConfig, business: str | None = None) -> None:
    from src.data.data_store import BusinessStore
    from src.data.profiler import compile_business_bundle

    data_root = data_dir / "data"
    businesses = [business] if business else sorted(path.name for path in data_root.iterdir() if path.is_dir())
    for index, business_id in enumerate(businesses, 1):
        meta = compile_business_bundle(data_dir, business_id, config.cache_dir)
        store = BusinessStore(meta)
        store.ensure_ready()
        catalog = store.catalog()
        rows = sum(table["rows"] for table in catalog.values())
        print(f"[{index}/{len(businesses)}] {business_id}: {len(catalog)} tables, {rows} rows -> {store.path}")


def score(predictions_path: Path, references_path: Path, *, show_errors: int = 10) -> dict[str, Any]:
    predictions = load_jsonl_map(predictions_path)
    references = [
        json.loads(line)
        for line in references_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    report = evaluate_predictions(predictions, references)
    summary = {key: value for key, value in report.items() if key != "details"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    wrong = [detail for detail in report["details"] if detail["score"] == -1]
    if wrong and show_errors > 0:
        print(f"\n--- Top {min(show_errors, len(wrong))} Wrong Predictions (-1 pt) ---")
        for detail in wrong[:show_errors]:
            print(json.dumps(detail, ensure_ascii=False))
    return report


def with_predict_overrides(config: DataMateConfig, **values: Any) -> DataMateConfig:
    """Apply only explicit CLI/API overrides to an immutable configuration."""
    overrides = {key: value for key, value in values.items() if value is not None}
    if overrides.get("browser_profile_dir") is not None:
        overrides["browser_profile_dir"] = resolve_browser_profile(overrides["browser_profile_dir"])
    if overrides.get("llm_backend") in {"local_vllm", "vllm"} and overrides.get("worker_cooldown_sec") is None:
        overrides["worker_cooldown_sec"] = 2.0
    return dataclasses.replace(config, **overrides) if overrides else config


def predict(
    data_dir: Path,
    output: Path,
    logs_dir: Path,
    config: DataMateConfig,
    **options: Any,
) -> dict[str, Any]:
    from src.providers.chatgpt_web import ChatGPTWebBlockedError, ChatGPTWebUnavailableError
    from src.app.pipeline import run_batch_pipeline

    try:
        return asyncio.run(run_batch_pipeline(data_dir, output, logs_dir, config, **options))
    except ChatGPTWebBlockedError as exc:
        logging.getLogger("datamate").error("ChatGPT Web circuit breaker: %s", exc)
        raise SystemExit(75) from exc
    except ChatGPTWebUnavailableError as exc:
        logging.getLogger("datamate").error("ChatGPT Web unavailable: %s", exc)
        if "signed out" in str(exc).lower() or "browser verification" in str(exc).lower():
            raise SystemExit(76) from exc
        raise
