"""Run and record a reproducible train benchmark against a local vLLM model."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import psutil
import httpx

from src.app.config import DataMateConfig
from scripts.benchmark.freeze_train_cohorts import PROJECT_ROOT, sha256


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def tree_digest(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.relative_to(PROJECT_ROOT).as_posix().encode("utf-8"))
        with path.open("rb") as stream:
            digest.update(hashlib.file_digest(stream, "sha256").digest())
    return digest.hexdigest()


def record(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def run_with_memory(command: list[str], env: dict[str, str]) -> tuple[int, int]:
    process = subprocess.Popen(command, cwd=PROJECT_ROOT, env=env)
    peak_rss = 0
    while process.poll() is None:
        try:
            parent = psutil.Process(process.pid)
            members = [parent, *parent.children(recursive=True)]
            rss = sum(member.memory_info().rss for member in members if member.is_running())
            peak_rss = max(peak_rss, rss)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
        time.sleep(0.25)
    return process.wait(), peak_rss


def require_model_endpoint(url: str, model: str, api_key: str) -> None:
    try:
        response = httpx.get(
            url.rstrip("/") + "/models",
            headers={"Authorization": f"Bearer {api_key}"}, timeout=10.0,
        )
        response.raise_for_status()
        models = {item.get("id") for item in response.json().get("data", [])}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise RuntimeError(f"Offline model endpoint is not ready: {url}") from error
    if model not in models:
        raise ValueError(f"Model {model!r} is not listed by {url}/models")


def select_pilot_questions(
    questions: list[dict], cohorts: dict[str, str], cohort: str, limit: int | None,
) -> list[dict]:
    """Select a frozen pilot subset, spreading small runs across shops."""
    eligible = [q for q in questions if (
        cohort == "all" or cohorts[q["business_id"]] == cohort
        or cohort == "heldout" and cohorts[q["business_id"]].startswith("heldout_")
    )]
    if not eligible:
        raise ValueError(f"No pilot questions for cohort {cohort!r}")
    if limit is None or limit >= len(eligible):
        return eligible
    by_shop: dict[str, list[dict]] = defaultdict(list)
    for question in eligible:
        by_shop[question["business_id"]].append(question)
    selected: list[dict] = []
    for index in range(max(len(rows) for rows in by_shop.values())):
        for shop in sorted(by_shop):
            if index < len(by_shop[shop]):
                selected.append(by_shop[shop][index])
                if len(selected) == limit:
                    return selected
    raise AssertionError("Pilot subset selection ended before its limit")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="Unique run name using letters, digits, hyphens or underscores")
    parser.add_argument("--model", required=True, help="Model ID served by the offline vLLM endpoint")
    parser.add_argument("--vllm-url", default="http://localhost:8000/v1")
    parser.add_argument("--full", action="store_true", help="Run all 3,000 train questions instead of the pilot")
    parser.add_argument("--cohort", choices=("all", "development", "heldout_shop", "heldout_family", "heldout"),
                        default="all", help="Select a frozen pilot cohort; heldout combines both holdout groups")
    parser.add_argument("--limit", type=int, help="Maximum pilot questions, spread across selected shops")
    parser.add_argument("--agent-mode", choices=("tools", "code"), default="tools")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--max-turns", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--temperature", type=float, default=0.0)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.name):
        parser.error("--name must use letters, digits, hyphens or underscores")
    if args.workers < 1 or args.max_turns < 1:
        parser.error("--workers and --max-turns must be positive")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if args.full and (args.cohort != "all" or args.limit is not None):
        parser.error("--cohort and --limit apply only to the frozen pilot")

    train_dir = PROJECT_ROOT / "datasets" / "train"
    frozen_dir = PROJECT_ROOT / "benchmarks" / "train"
    manifest_path = frozen_dir / "cohorts.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    questions_path = train_dir / "questions.jsonl" if args.full else frozen_dir / manifest["pilot_file"]
    ids_path = frozen_dir / manifest["pilot_file"].replace(".jsonl", ".ids")
    if sha256(train_dir / "questions.jsonl") != manifest["question_sha256"]:
        raise ValueError("Train questions changed after pilot freeze")
    if sha256(train_dir / "answers.jsonl") != manifest["answer_sha256"]:
        raise ValueError("Train answers changed after pilot freeze")
    if not args.full and hashlib.sha256(ids_path.read_bytes()).hexdigest() != manifest["pilot_ids_sha256"]:
        raise ValueError("Pilot ID file changed after freeze")

    selected_questions = None if args.full else select_pilot_questions(
        [json.loads(line) for line in questions_path.read_text(encoding="utf-8").splitlines() if line],
        manifest["cohorts"], args.cohort, args.limit,
    )

    effective = DataMateConfig.from_env()
    require_model_endpoint(args.vllm_url, args.model, effective.vllm_api_key)
    run_dir = frozen_dir / "runs" / args.name
    if run_dir.exists():
        raise FileExistsError(f"Run directory already exists: {run_dir}")
    run_dir.mkdir(parents=True)
    if selected_questions is not None:
        questions_path = run_dir / "questions.jsonl"
        ids_path = run_dir / "questions.ids"
        questions_path.write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in selected_questions),
                                  encoding="utf-8", newline="\n")
        ids_path.write_text("".join(q["id"] + "\n" for q in selected_questions),
                            encoding="utf-8", newline="\n")
    predictions = run_dir / "predictions.jsonl"
    logs = run_dir / "logs"
    report = run_dir / "report.json"
    metadata_path = run_dir / "metadata.json"
    code_files = [PROJECT_ROOT / "run.py", *sorted((PROJECT_ROOT / "src").rglob("*.py")),
                  *sorted((PROJECT_ROOT / "scripts" / "benchmark").glob("*.py"))]
    data_files = [*sorted((train_dir / "data").rglob("*")), train_dir / "rulebook.md", train_dir / "calendar.csv"]
    metadata = {
        "status": "running", "started_utc": utc_now(),
        "scope": "full" if args.full else "pilot_subset" if args.cohort != "all" or args.limit else "pilot",
        "cohort": args.cohort, "limit": args.limit,
        "question_count": manifest["question_count"] if args.full else len(selected_questions),
        "backend": "local_vllm", "model": args.model, "vllm_url": args.vllm_url,
        "agent_mode": args.agent_mode, "workers": args.workers, "max_turns": args.max_turns,
        "seed": args.seed, "temperature": args.temperature,
        "questions_sha256": sha256(questions_path), "cohorts_sha256": sha256(manifest_path),
        "code_sha256": tree_digest(code_files),
        "data_sha256": tree_digest([path for path in data_files if path.is_file()]),
    }
    metadata["runtime_config"] = {
        "cache_dir": str(effective.cache_dir),
        "request_timeout_sec": effective.request_timeout_sec,
        "sandbox_timeout_sec": effective.sandbox_timeout_sec,
        "default_tpm_limit": effective.default_tpm_limit,
    }
    record(metadata_path, metadata)
    command = [
        sys.executable, str(PROJECT_ROOT / "run.py"), "predict",
        "--data-dir", str(train_dir), "--backend", "local_vllm",
        "--vllm-url", args.vllm_url, "--vllm-model", args.model,
        "--agent-mode", args.agent_mode, "--workers", str(args.workers),
        "--max-turns", str(args.max_turns), "--output", str(predictions),
        "--logs-dir", str(logs), "--no-resume",
    ]
    if not args.full:
        command.extend(["--ids-file", str(ids_path)])
    env = os.environ.copy()
    env.update({"DATAMATE_SEED": str(args.seed), "DATAMATE_TEMPERATURE": str(args.temperature)})
    started = time.perf_counter()
    try:
        exit_code, peak_rss = run_with_memory(command, env)
        metadata.update({"elapsed_sec": round(time.perf_counter() - started, 3),
                         "peak_agent_rss_bytes": peak_rss, "predict_exit_code": exit_code})
        if exit_code:
            raise RuntimeError(f"predict exited with code {exit_code}")
        score_command = [
            sys.executable, "-m", "scripts.benchmark.score_train_run",
            "--pred", str(predictions), "--questions", str(questions_path),
            "--output", str(report), "--logs-dir", str(logs),
        ]
        subprocess.run(score_command, cwd=PROJECT_ROOT, check=True)
        scored = json.loads(report.read_text(encoding="utf-8"))
        if scored["overall"]["missing"]:
            raise RuntimeError(f"Benchmark missing {scored['overall']['missing']} predictions")
        metadata["status"] = "complete"
        metadata["pa"] = scored["overall"]["pa"]
        metadata["model_calls"] = scored["runtime"]["overall"]["model_calls"]
        metadata["predictions_sha256"] = sha256(predictions)
    except Exception as error:
        metadata["status"] = "failed"
        metadata["error"] = str(error)
        raise
    finally:
        metadata["finished_utc"] = utc_now()
        record(metadata_path, metadata)


if __name__ == "__main__":
    main()
