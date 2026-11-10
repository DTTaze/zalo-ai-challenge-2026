# DataMate Agent — Implementation Notes

> Historical implementation notes. The current architecture and validation status are in [pipeline_architecture.md](pipeline_architecture.md) and [datamate-code-refactor-plan.md](datamate-code-refactor-plan.md). `--backend groq --agent-mode code` selects the original Python agent; `--agent-mode tools` selects the tool-first agent. The default local workflow uses ChatGPT Web through a visible Playwright Chromium session (`DATAMATE_LLM_BACKEND=chatgpt_web`). A Plus web session is not usable from a headless competition container; that deployment needs an allowed offline backend.

## Overview
Build a high-accuracy **DataMate Tabular QA Agent** for **Zalo AI Challenge 2026**. The default local workflow uses ChatGPT Web via a signed-in browser session; Groq API multi-key routing remains an optional backend. The system reads messy Vietnamese business spreadsheets/databases (`.csv`, `.xlsx`, `.sqlite`), `<split>/rulebook.md`, and `<split>/calendar.csv`, executes multi-step Python verification in a UTF-8 sandbox, optimizes directly for **Penalized Accuracy ($\text{PA}$: $+1$ correct, $0$ abstain, $-1$ wrong)**, writes per-question execution traces (`logs/<id>.json`), and produces `submission.jsonl`.

## Project Type
**BACKEND** (AI Code-Execution Agent, Data Profiling Engine & Async Batch Pipeline — Python 3.13)

## Success Criteria
1. **Zero Format Errors:** 100% of generated answers strictly conform to Rulebook §9 (`number`, `percent`, `date`, `boolean`, `string`, `list`, `table`, `unanswerable`, `abstain`).
2. **Groq Multi-Key Resilience:** Automatically rotates across all keys in `GROQ_API_KEY`, respects each key's `8,000 TPM` / `1,000 RPD` headers & HTTP `429` `Retry-After` / reset timers, and keeps per-turn prompt size compact (`~2,500–4,200` tokens) so no turn ever hits hard TPM ceiling.
3. **High Penalized Accuracy ($\text{PA}$) on Train Benchmark:** Verified on stratified multi-business/multi-type sample from `datasets/train` (`3,000` questions, `30` businesses) using an exact local PA scorer (`evaluator.py`) before full `public_test` inference.
4. **Crash-Safe Checkpoint & Logs:** Incremental atomic append to `submission.jsonl` with resume capability + per-question trace logs (`id`, `final_answer`, `elapsed_time`, `execution_trace`) compatible with competition requirements.

## Tech Stack
| Component | Choice | Rationale |
|-----------|--------|-----------|
| **LLM Inference** | Groq OpenAI-compatible REST (`httpx.AsyncClient`) + `openai/gpt-oss-120b` | Zero SDK overhead, direct access to `x-ratelimit-*` headers & `reasoning_effort` |
| **Tabular Engine** | `pandas`, `openpyxl`, `xlrd`, `sqlite3`, `duckdb`, `pyarrow`/pickle cache | Handles messy multi-sheet `.xlsx`, `.csv`, and `.sqlite`; pre-caches slow Excel files per business (`100x` faster sandbox) |
| **Text / Alias Matching** | `unicodedata` + `rapidfuzz` | Handles Vietnamese diacritics, informal abbreviations, and item/customer codes |
| **Testing** | `pytest` | Unit tests for PA evaluator, lunar/relative calendar math, key rotation, and answer sanitizer |

## File Structure
```text
DataMate/
├── .env                          # Comma-separated GROQ_API_KEY pool (gitignored)
├── requirements.txt              # Runtime & test dependencies
├── predict.sh                    # Competition entrypoint (/data -> /result/submission.jsonl)
├── run.py                        # CLI: profile | eval-train | predict | score
├── src/
│   ├── __init__.py
│   ├── config.py                 # Env & runtime configuration
│   ├── groq_pool.py              # Async multi-key pool with per-key TPM/RPD tracking & 429 cooldown
│   ├── rulebook.py               # Dynamic <split>/rulebook.md parser + calendar.csv Lunar/Tet & as_of_date resolver
│   ├── profiler.py               # Business data pre-compiler (Excel/CSV/SQLite -> fast cache + rich schema digest)
│   ├── sandbox.py                # Isolated UTF-8 Python code runner with preloaded DataMate helper utilities
│   ├── sanitizer.py              # Strict Rulebook §9 type/format normalizer & validation guard
│   ├── agent.py                  # ReAct + Self-Verification loop + PA-optimal abstain/unanswerable gate
│   ├── evaluator.py              # Official Penalized Accuracy (PA) local scorer (exact Rulebook §9 semantics)
│   └── pipeline.py               # Business-grouped async worker pool, checkpoint resume & trace logger
└── tests/
    ├── test_evaluator.py
    ├── test_rulebook_calendar.py
    └── test_groq_pool.py
```

## Task Breakdown

| ID | Task | Agent | Skills | Priority | Deps | INPUT → OUTPUT → VERIFY |
|----|------|-------|--------|----------|------|-------------------------|
| **T1** | Deep-inspect messy Excel/CSV/SQLite patterns across `train` & `public_test` | `explorer-agent` | `python-patterns` | P0 | - | Raw `datasets/{train,public_test}` → Catalog of header offsets, blank group rows (§8), status-in-notes, multi-file monthly splits → Verified against 44 businesses |
| **T2** | Implement `config.py` & `groq_pool.py` (Multi-key rotation + TPM/429 smart pacing) | `backend-specialist` | `clean-code`, `python-patterns` | P0 | T1 | `.env` `GROQ_API_KEY` → Async key router reading `x-ratelimit-remaining-tokens` / `x-ratelimit-reset-tokens` & HTTP 429 retry → `pytest tests/test_groq_pool.py` + live 3-key ping |
| **T3** | Implement `rulebook.py` (Dynamic `<split>/rulebook.md` parser + `calendar.csv` date/Tet engine) | `backend-specialist` | `clean-code`, `python-patterns` | P0 | T1 | `rulebook.md` + `calendar.csv` + `as_of_date` → Compact dynamic rule prompt + exact solar windows (`this_week`, `last_week`, `this_month`, `prev_month_same_days`, `Tet`) → `pytest tests/test_rulebook_calendar.py` |
| **T4** | Implement `profiler.py` & `sandbox.py` (Fast Excel→Pickle cache, schema/date-range digest, UTF-8 Python sandbox) | `backend-specialist` | `clean-code`, `python-patterns` | P0 | T1 | `data/<business_id>/*` → Cached DataFrames + `<1,200`-token schema digest + safe subprocess executor (`PYTHONIOENCODING=utf-8`) → Profile all 14 `public_test` businesses in `<20s` |
| **T5** | Implement `sanitizer.py` & `evaluator.py` (Rulebook §9 strict formatter + official PA scorer) | `backend-specialist` | `clean-code`, `testing-patterns` | P0 | T3 | Reference `train/answers.jsonl` → Exact PA evaluator (`+1`/`0`/`-1`, aliases, rounding, table columns/order-insensitive rows) → `pytest tests/test_evaluator.py` + self-consistency check on `train/answers.jsonl` (`PA = 1.000`) |
| **T6** | Implement `agent.py` & `pipeline.py` + `run.py` + `predict.sh` | `backend-specialist` | `clean-code`, `python-patterns` | P1 | T2,T3,T4,T5 | Question + Business Cache → 2–3 turn Code-Exec + Self-Verification Agent, checkpoint `submission.jsonl`, `logs/<id>.json` → End-to-end CLI run |
| **T7** | Unit Tests, Train Stratified Benchmark, Iterative Prompt/Sandbox Refinement & Public Test Run | `test-engineer` + `security-auditor` | `testing-patterns`, `vulnerability-scanner` | P1 | T6 | Stratified sample of `train` questions across all 8 types → Measure PA, fix failure modes, verify zero leaked secrets → Run `public_test` generation |

## Current Checkpoint Status (Paused cleanly — Ready to Resume)
- [x] **T1 — Dataset Download, UTF-8 Filename Fix & Messy Spreadsheet EDA:** Downloaded & flattened `train` (`3,000` questions, `30` businesses) and `public_test` (`1,000` questions, `14` businesses); fixed 9 non-UTF8 zip filenames; discovered & handled banner rows, 2-level merged headers, 554 daily subtotal rows (`Cộng ngày...`), Excel serial dates (`45778`), and Vietnamese currency notations (`5tr520`, `11,067tr`, `8,000.0000`, `16.000đ`).
- [x] **T2 — Multi-key Groq Pool (`src/config.py`, `src/groq_pool.py`):** Verified all 3 independent Groq keys on `openai/gpt-oss-120b` (`8,000 TPM` / `1,000 RPD` per key), implemented live `x-ratelimit-*` header pacing, HTTP `429` cooldown rotation, and token-overflow fallback.
- [x] **T3 — Dynamic Rulebook & Lunar Calendar Engine (`src/rulebook.py`):** Dynamic `<split>/rulebook.md` industry-aware slicer + exact `calendar.csv` Lunar Tết & `as_of_date` relative date resolver.
- [x] **T4 — Business Pre-Profiler, Helpers & UTF-8 Sandbox (`src/dm_helpers.py`, `src/profiler.py`, `src/sandbox.py`):** Pre-compiled all 14 `public_test` businesses into `DataMate/.cache/public_test/` + isolated UTF-8 Python subprocess sandbox.
- [x] **T5 — Sanitizer & Official PA Evaluator (`src/sanitizer.py`, `src/evaluator.py`):** Verified `PA = 1.0000` (`3000/3000`) self-consistency across `train/answers.jsonl` + `14/14` unit tests passing (`pytest`).
- [x] **T6 — ReAct + Self-Verification Agent & Resumable Pipeline (`src/agent.py`, `src/pipeline.py`, `run.py`, `predict.sh`):** Full CLI & checkpoint-resumable batch runner implemented.
- [ ] **T7 — Next Step (Tomorrow):** Run stratified live benchmark on `datasets/train` (`--limit 20 --stratified`), inspect any `-1` failure modes to tune prompts/helpers if needed, then launch resumable batch inference on `datasets/public_test` to produce `submission.jsonl`.

## Phase X: Verification Checklist
- [x] All unit tests pass (`14/14` in `DataMate/tests`)
- [x] Self-score of `train/answers.jsonl` via `evaluator.py` yields exact `PA = 1.0000` across all 3,000 items
- [x] Security check: `.env` never committed or logged; sandbox strips `GROQ_API_KEY` and never mutates `/data`
- [ ] Stratified `train` benchmark run achieves strong positive PA with detailed error breakdown & per-question logs verified
- [ ] `public_test` pipeline executed with resumable checkpointing & validated `submission.jsonl` format
