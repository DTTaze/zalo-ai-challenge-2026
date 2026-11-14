"""Main CLI entrypoint for DataMate."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from src.app import commands
from src.app.config import PROJECT_DIR, DataMateConfig
from src.data.dataset import load_question_ids


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="DataMate Tabular QA Agent (ChatGPT Web or Groq)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # 1. predict / benchmark
    p_run = sub.add_parser("predict", help="Run agent on a dataset split and write submission.jsonl + logs/")
    p_run.add_argument("--data-dir", type=Path, required=True, help="Path to split dir (e.g. datasets/public_test or /data)")
    p_run.add_argument("--output", type=Path, default=PROJECT_DIR / "submissions" / "submission.jsonl")
    p_run.add_argument("--logs-dir", type=Path, default=PROJECT_DIR / "logs")
    p_run.add_argument("--model", type=str, default=None, help="Override model ID for API backends")
    p_run.add_argument("--backend", choices=("chatgpt_web", "groq", "local_vllm", "vllm"), default=None, help="LLM backend (default: DATAMATE_LLM_BACKEND or chatgpt_web)")
    p_run.add_argument("--vllm-url", type=str, default=None, help="Base URL for local_vllm (e.g. https://zalo-aic.ptquanh.com/v1)")
    p_run.add_argument("--vllm-model", type=str, default=None, help="Model ID for local_vllm (e.g. Qwen/Qwen2.5-14B-Instruct-AWQ)")
    p_run.add_argument("--vllm-api-key", type=str, default=None, help="Optional auth key for vLLM / Cloudflare Tunnel")
    p_run.add_argument("--agent-mode", choices=("tools", "code"), default=None, help="Use validated DB tools first or the original Python-code agent")
    p_run.add_argument("--limit", type=int, default=None, help="Process at most N questions")
    p_run.add_argument("--stratified", action="store_true", help="Sample N questions stratified across answer types (when answers.jsonl exists)")
    p_run.add_argument("--business", type=str, default=None, help="Filter to a single business_id")
    p_run.add_argument("--ids", type=str, default=None, help="Comma-separated question IDs")
    p_run.add_argument("--ids-file", type=Path, default=None, help="Path to file containing question IDs (txt/json/jsonl)")
    p_run.add_argument("--workers", type=int, default=None, help="Concurrent workers (default: 1 for ChatGPT Web)")
    p_run.add_argument("--worker-cooldown", type=float, default=None, help="Seconds each ChatGPT Web worker rests after a question (default: 90, plus jitter)")
    p_run.add_argument("--guest", action="store_true", help="Use ChatGPT Web without signing in (one worker; no High or Temporary Chat)")
    p_run.add_argument("--browser-profile", type=Path, default=None, help="Browser profile directory for ChatGPT Web")
    p_run.add_argument("--browser-channel", choices=("chrome", "msedge"), default=None, help="Browser for ChatGPT Web")
    p_run.add_argument("--max-turns", type=int, default=None, help="Max code-execution turns per question (default: configuration)")
    p_run.add_argument("--max-question-steps", type=int, default=None, help="Shared tool and Python steps per question")
    p_run.add_argument("--max-model-calls", type=int, default=None, help="Model calls per question, including retries")
    p_run.add_argument("--question-timeout", type=float, default=None, help="Total seconds per question, including fallback and transient retries")
    p_run.add_argument("--no-resume", action="store_true", help="Start fresh instead of resuming existing output file")
    p_run.add_argument("--retry-abstain", action="store_true", help="Re-run questions previously marked as abstain")
    p_run.add_argument("--retry-provider-errors", action="store_true", help="Retry only abstentions caused by an unavailable model endpoint")
    p_run.add_argument("--fill-abstain", action="store_true", help="Write explicit abstain records for any unprocessed questions")

    # Manual sign-in uses a normal browser process. No Playwright flags are present.
    p_login = sub.add_parser("login", help="Open a normal browser for manual ChatGPT sign-in and MFA")
    p_login.add_argument("--browser-profile", type=Path, default=None, help="Dedicated browser profile, also used for predict")
    p_login.add_argument("--browser-channel", choices=("chrome", "msedge"), default=None)

    # 2. score
    p_score = sub.add_parser("score", help="Score a submission.jsonl against ground-truth answers.jsonl")
    p_score.add_argument("--pred", type=Path, required=True)
    p_score.add_argument("--ref", type=Path, required=True)
    p_score.add_argument("--show-errors", type=int, default=10)

    # 3. profile
    p_prof = sub.add_parser("profile", help="Pre-compile business Excel/CSV/SQLite bundles into fast pickle cache")
    p_prof.add_argument("--data-dir", type=Path, required=True)
    p_prof.add_argument("--rebuild", action="store_true")

    p_query = sub.add_parser("query", help="Run a validated JSON tool plan against a local business DB")
    p_query.add_argument("--data-dir", type=Path, required=True)
    p_query.add_argument("--business", type=str, required=True)
    p_query.add_argument("--plan-file", type=Path, required=True)

    p_build_db = sub.add_parser("build-db", help="Materialize cleaned tables into a local DuckDB file per business")
    p_build_db.add_argument("--data-dir", type=Path, required=True)
    p_build_db.add_argument("--business", type=str, default=None, help="Build one business (default: all in split)")

    return parser


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = build_parser().parse_args()
    cfg = DataMateConfig.from_env()

    if args.cmd == "login":
        commands.login(cfg, args.browser_profile, args.browser_channel)
        return

    if args.cmd == "profile":
        commands.profile_dataset(args.data_dir, cfg, rebuild=args.rebuild)
        return

    if args.cmd == "query":
        commands.run_query(args.data_dir, args.business, args.plan_file, cfg)
        return

    if args.cmd == "build-db":
        commands.build_databases(args.data_dir, cfg, args.business)
        return

    if args.cmd == "score":
        commands.score(args.pred, args.ref, show_errors=args.show_errors)
        return

    if args.cmd == "predict":
        cfg = commands.with_predict_overrides(
            cfg,
            llm_backend=args.backend,
            agent_mode=args.agent_mode,
            model=args.model,
            vllm_base_url=args.vllm_url,
            vllm_model=args.vllm_model or args.model,
            vllm_api_key=args.vllm_api_key,
            max_turns=args.max_turns,
            max_question_steps=args.max_question_steps,
            max_model_calls=args.max_model_calls,
            question_timeout_sec=args.question_timeout,
            guest_mode=True if args.guest else None,
            browser_profile_dir=args.browser_profile,
            browser_channel=args.browser_channel,
            worker_cooldown_sec=args.worker_cooldown,
        )
        qids: set[str] | None = None
        if args.ids_file and args.ids_file.exists():
            qids = load_question_ids(args.ids_file)
        elif args.ids:
            qids = {x.strip() for x in args.ids.split(",") if x.strip()}
        commands.predict(
            args.data_dir, args.output, args.logs_dir, cfg,
            limit=args.limit,
            stratified=args.stratified,
            business_filter=args.business,
            question_ids=qids,
            concurrency=args.workers,
            resume=not args.no_resume,
            retry_abstain=args.retry_abstain,
            retry_provider_errors=args.retry_provider_errors,
            fill_missing_abstain=args.fill_abstain,
        )


