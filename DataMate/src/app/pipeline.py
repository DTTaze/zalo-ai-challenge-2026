"""Async batch execution pipeline with checkpoint resume, trace logging, and live PA scoring."""

from __future__ import annotations

import asyncio
import json
import logging
import random
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from src.agents.question_budget import BudgetedClient, QuestionBudget, QuestionBudgetExceeded
from src.app.backends import BackendFactory, CountingClient, DefaultBackendFactory
from src.app.checkpoints import JsonlCheckpointStore
from src.app.config import DataMateConfig
from src.providers.chatgpt_web import ChatGPTWebBlockedError, ChatGPTWebUnavailableError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from src.data.dataset import DatasetSplit, RunSelection, pending_questions
from src.providers.groq_pool import GroqAllKeysExhaustedError
from src.providers.local_vllm import LocalVLLMUnavailableError
from src.data.profiler import compile_business_bundle
from src.app.reporting import evaluation_summary, format_prediction_progress
from src.domain.rulebook import CalendarResolver, ParsedRulebook

logger = logging.getLogger("datamate.pipeline")


def _complete_submission_trace(
    prediction: dict[str, Any], trace: dict[str, Any], elapsed_sec: float,
) -> dict[str, Any]:
    """Keep every persisted trace usable even when the solver fails early."""
    trace["id"] = prediction["id"]
    trace["answer"] = {key: value for key, value in prediction.items() if key != "id"}
    if not isinstance(trace.get("elapsed_ms"), int):
        trace["elapsed_ms"] = int(round(elapsed_sec * 1000))
    for key in ("thinking", "code", "output"):
        trace.setdefault(key, None)
    trace.setdefault("final_answer", prediction)
    return trace


class BatchPipeline:
    """Coordinate a batch with replaceable backend and checkpoint dependencies.

    A run owns its queue, locks and counters; instances carry only dependencies.
    Pure sampling and scoring remain functions rather than stateful services.
    """

    def __init__(self, backend_factory: BackendFactory | None = None,
                 checkpoint_factory=JsonlCheckpointStore) -> None:
        self.backend_factory = backend_factory or DefaultBackendFactory()
        self.checkpoint_factory = checkpoint_factory

    async def run(
        self,
        split_dir: Path,
        output_jsonl: Path,
        logs_dir: Path,
        config: DataMateConfig,
        *,
        limit: int | None = None,
        stratified: bool = False,
        business_filter: str | None = None,
        question_ids: set[str] | None = None,
        concurrency: int | None = None,
        resume: bool = True,
        retry_abstain: bool = False,
        retry_provider_errors: bool = False,
        fill_missing_abstain: bool = False,
    ) -> dict[str, Any]:
        """Execute DataMate agent across a split with checkpoint resume and per-question trace logs."""
        if config.max_question_steps < 1 or config.max_model_calls < 1 or config.question_timeout_sec <= 0:
            raise ValueError("Question budget limits must be positive")
        t_start = time.perf_counter()
        dataset = DatasetSplit.load(split_dir, load_references=stratified)
        target_questions = dataset.select(RunSelection(
            limit=limit,
            stratified=stratified,
            business_id=business_filter,
            question_ids=question_ids,
            seed=config.seed,
        ))

        checkpoint = self.checkpoint_factory(output_jsonl, logs_dir)
        existing_preds = checkpoint.load(resume=resume)
        if resume and output_jsonl.exists():
            # The live file is an append-only checkpoint. An interrupted run
            # skips finalize(), so compact its prior retries before resuming.
            with output_jsonl.open(encoding="utf-8") as stream:
                line_count = sum(1 for line in stream if line.strip())
            if line_count > len(existing_preds):
                checkpoint.finalize(dataset.questions, existing_preds, fill_ids=set())
        retry_ids = checkpoint.provider_error_retry_ids(existing_preds) if retry_provider_errors else None
        questions_to_run = pending_questions(
            target_questions, existing_preds, retry_abstain=retry_abstain, retry_ids=retry_ids,
        )

        rulebook = ParsedRulebook.from_file(dataset.rulebook_path)
        calendar = CalendarResolver(dataset.calendar_path)

        needed_biz_ids = sorted({q["business_id"] for q in questions_to_run})
        biz_metas: dict[str, dict[str, Any]] = {}
        if needed_biz_ids:
            print(f"[Profiler] Preparing {len(needed_biz_ids)} business bundle(s) in {config.cache_dir} ...", flush=True)
            for bid in needed_biz_ids:
                biz_metas[bid] = await asyncio.to_thread(
                    compile_business_bundle,
                    split_dir,
                    bid,
                    config.cache_dir,
                    False,
                )

        runtime = self.backend_factory.create(config, concurrency)
        llm_client = runtime.client
        num_workers = runtime.workers
        backend_label = runtime.label

        write_lock = asyncio.Lock()
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        for q in questions_to_run:
            queue.put_nowait(q)

        completed_now = 0
        total_pending = len(questions_to_run)
        stop_event = asyncio.Event()
        canary_ready = asyncio.Event()
        provider_error: Exception | None = None
        transient_retries: dict[str, int] = defaultdict(int)
        question_budgets: dict[str, QuestionBudget] = {}

        print(
            f"[Pipeline] Target={len(target_questions)} | Already cached={len(target_questions) - total_pending} | "
            f"Pending={total_pending} | Workers={num_workers} | Backend={backend_label} | "
            f"Worker cooldown={config.worker_cooldown_sec:g}s + jitter",
            flush=True,
        )
        if config.llm_backend == "chatgpt_web" and config.guest_mode:
            print("[Pipeline] Guest access: High reasoning and Temporary Chat are unavailable; each result is logged locally.", flush=True)

        async def worker(worker_id: int) -> None:
            nonlocal completed_now, provider_error
            if config.llm_backend == "chatgpt_web" and worker_id:
                await canary_ready.wait()
                if stop_event.is_set():
                    return
                # Stagger opening new chats so a larger pool does not burst at once.
                await asyncio.sleep(12 * worker_id)
                if stop_event.is_set():
                    return
            while not stop_event.is_set():
                try:
                    q_item = queue.get_nowait()
                except asyncio.QueueEmpty:
                    return

                try:
                    budget = question_budgets.get(q_item["id"])
                    if budget is None:
                        budget = QuestionBudget(
                            config.max_question_steps, config.max_model_calls, config.question_timeout_sec,
                        )
                        question_budgets[q_item["id"]] = budget
                    counted_client = CountingClient(llm_client)
                    pred, trace_log = await runtime.solver(
                        q_item,
                        biz_meta=biz_metas[q_item["business_id"]],
                        rulebook=rulebook,
                        calendar=calendar,
                        calendar_csv_path=str(dataset.calendar_path.resolve()),
                        llm_client=BudgetedClient(counted_client, budget),
                        config=config,
                        trace_path=logs_dir / f"{q_item['id']}.json",
                    )
                except GroqAllKeysExhaustedError as exc:
                    logger.error("Worker %d stopped: %s", worker_id, exc)
                    stop_event.set()
                    queue.task_done()
                    return
                except LocalVLLMUnavailableError as exc:
                    provider_error = exc
                    stop_event.set()
                    queue.task_done()
                    logger.error("vLLM unavailable at %s; stopped before recording abstain: %s", q_item["id"], exc)
                    return
                except QuestionBudgetExceeded as exc:
                    logger.info("Question %s exhausted its budget: %s", q_item["id"], exc)
                    pred = {"id": q_item["id"], "type": "abstain"}
                    trace_log = {
                        "id": q_item["id"], "final_answer": pred,
                        "elapsed_time": budget.summary()["elapsed_sec"],
                        "status": "abstained_on_budget", "error": str(exc),
                        "execution_trace": [],
                    }
                except Exception as exc:
                    if config.llm_backend == "chatgpt_web":
                        partial = checkpoint.read_trace(q_item["id"])
                        if not isinstance(exc, ChatGPTWebBlockedError) and isinstance(exc, (TimeoutError, PlaywrightTimeoutError)):
                            retry = transient_retries[q_item["id"]]
                            if retry < 2:
                                transient_retries[q_item["id"]] = retry + 1
                                partial.update({"status": "retrying", "error": str(exc), "retry": retry + 1})
                                checkpoint.write_retry_trace(q_item["id"], retry + 1, partial)
                                queue.put_nowait(q_item)
                                queue.task_done()
                                logger.warning("Transient ChatGPT Web timeout for %s; queued retry %d/2: %s", q_item["id"], retry + 1, exc)
                                await worker_cooldown(worker_id)
                                continue
                        partial.update({"status": "error", "error": str(exc)})
                        checkpoint.write_trace(q_item["id"], partial)
                        provider_error = exc
                        stop_event.set()
                        canary_ready.set()
                        queue.task_done()
                        logger.error("ChatGPT Web stopped at %s: %s", q_item["id"], exc)
                        return
                    logger.exception("Unexpected error solving %s: %s", q_item["id"], exc)
                    pred = {"id": q_item["id"], "type": "abstain"}
                    trace_log = {
                        "id": q_item["id"],
                        "final_answer": pred,
                        "elapsed_time": 0.0,
                        "error": str(exc),
                        "execution_trace": [],
                    }

                trace_log["model_calls"] = budget.model_calls
                trace_log["question_budget"] = budget.summary()
                trace_log = _complete_submission_trace(
                    pred, trace_log, budget.summary()["elapsed_sec"],
                )

                async with write_lock:
                    existing_preds[q_item["id"]] = pred
                    completed_now += 1
                    checkpoint.append(pred, trace_log)

                    print(format_prediction_progress(
                        completed_now, total_pending, q_item, pred, trace_log,
                    ), flush=True)
                    if config.llm_backend == "chatgpt_web" and worker_id == 0 and not canary_ready.is_set():
                        print("[Pipeline] Canary dataset question succeeded; releasing remaining workers.", flush=True)
                        canary_ready.set()
                queue.task_done()
                await worker_cooldown(worker_id)

        async def worker_cooldown(worker_id: int) -> None:
            if config.llm_backend != "chatgpt_web" or stop_event.is_set() or queue.empty():
                return
            delay = config.worker_cooldown_sec + random.uniform(0, 30)
            logger.info("Worker %d cooling down for %.1fs", worker_id, delay)
            await asyncio.sleep(delay)

        try:
            if total_pending > 0:
                if config.llm_backend == "chatgpt_web":
                    print("[Pipeline] Checking ChatGPT Web page readiness (no probe message) ...", flush=True)
                    await llm_client.health_check()
                elif config.llm_backend in {"local_vllm", "vllm"}:
                    print(f"[Pipeline] Checking vLLM endpoint readiness at {config.vllm_base_url} ...", flush=True)
                    is_ready = await llm_client.health_check()
                    if not is_ready:
                        raise LocalVLLMUnavailableError(
                            f"vLLM endpoint at {config.vllm_base_url} did not respond to /models health check"
                        )
                workers = [asyncio.create_task(worker(i)) for i in range(num_workers)]
                await asyncio.gather(*workers)
        finally:
            key_stats = llm_client.summary_stats()
            await llm_client.close()

        if provider_error is not None:
            if isinstance(provider_error, LocalVLLMUnavailableError):
                raise provider_error
            if isinstance(provider_error, ChatGPTWebUnavailableError):
                raise provider_error
            raise RuntimeError(f"ChatGPT Web run stopped before writing an answer: {provider_error}") from provider_error

        written_count = checkpoint.finalize(
            dataset.questions, existing_preds,
            fill_ids={q["id"] for q in target_questions} if fill_missing_abstain else set(),
        )

        summary: dict[str, Any] = {
            "split": split_dir.name,
            "target_count": len(target_questions),
            "written_count": written_count,
            "elapsed_sec": round(time.perf_counter() - t_start, 2),
            "output_jsonl": str(output_jsonl),
            "logs_dir": str(logs_dir),
            "key_stats": key_stats,
        }

        refs_by_id = dataset.references or dataset.load_reference_map()
        if refs_by_id:
            target_refs = [refs_by_id[q["id"]] for q in target_questions if q["id"] in refs_by_id]
            eval_summary = evaluation_summary(existing_preds, target_refs)
            summary["evaluation"] = eval_summary
            print("\n=== EVALUATION SUMMARY (Penalized Accuracy) ===", flush=True)
            print(json.dumps(eval_summary, ensure_ascii=False, indent=2), flush=True)

        return summary



async def run_batch_pipeline(
    split_dir: Path, output_jsonl: Path, logs_dir: Path, config: DataMateConfig,
    **options: Any,
) -> dict[str, Any]:
    """Compatibility entrypoint for existing CLI and callers."""
    return await BatchPipeline().run(split_dir, output_jsonl, logs_dir, config, **options)
