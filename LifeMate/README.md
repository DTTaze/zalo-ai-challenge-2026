# LifeMate Docker Submission — Zalo AI Challenge 2026

## 1. Overview & Architecture (Approach)
This Docker package implements an end-to-end autonomous voice-driven agent for the **LifeMate Challenge (Zalo AI Challenge 2026)**.

The solution pipeline executes 100% offline with zero network connectivity:
1. **ASR Module (CPU Multi-threaded):**
   - Model: **Gipformer 68M RNN-T ONNX** executed via `sherpa-onnx` across 4 CPU threads.
   - Zero GPU VRAM footprint, leaving 100% GPU memory for the LLM.
   - Monotonic alignment eliminates positional drift and hallucination. Contextual hotword biasing injects user profile and calendar entities.
2. **LLM & Local Serving (GPU):**
   - Base Model: **`Qwen/Qwen3.5-4B`** (< 5B parameters, max context 16,384 tokens).
   - Serving: Local OpenAI-compatible **vLLM API Server** on `http://127.0.0.1:8000/v1` with `--enable-lora`.
   - LoRA Adapters: Fine-tuned `llm-lora-p1` / `llm-lora-p2` for Vietnamese Multi-Turn Tool Use with E1P2 ReAct orchestration.
3. **Deterministic Guardrails & Environment Execution:**
   - Single `ToolEnv` instance per sample created via `zaic_tools.ToolEnv`.
   - `RuntimeStateTracker` verifies constraints (balances, stock, ticket availability) and prevents failure actions.
   - Dedicated retry cap (`retry_cap=2`) and deduplication to avoid repetitive loops.
   - Produces `/result/submission.jsonl` and detailed execution trace in `/result/logs/trace.jsonl`.

---

## 2. Model Declarations (Strict Rule Compliance)

| Module | Model Name | Source / Repo | Params | License | Release Date |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **ASR** | Gipformer 68M RNN-T ONNX | `hugebenevolence/lifemate-final/asr-gipformer` | 68M | Apache 2.0 | Prior to 26/10/2026 |
| **Base LLM** | Qwen/Qwen3.5-4B | HuggingFace `Qwen/Qwen3.5-4B` | 4.0B | Apache 2.0 | Prior to 26/10/2026 |
| **LoRA Adapter**| llm-lora-p1 / p2 | `hugebenevolence/lifemate-final/` | ~30M | Apache 2.0 | Team Trained |
| **Total Pipeline**| **Full System** | - | **~4.1B** | - | **< 6.0B (PASS)** |

- **Context Window:** Pinned to **16,384 tokens** (compliant with $\le 16\text{K}$).
- **LLM Parameter Count:** **4.0B** (compliant with $< 5.0\text{B}$).
- **Total Parameters:** **~4.1B** (compliant with $< 6.0\text{B}$).

---

## 3. Data & Training Pipeline

- **Official Data:** Provided `train` split (1,545 samples) from ZAC 2026 LifeMate.
- **SFT Trajectories:** 2,777 trajectories formatted for Native Tool-Calling:
  - 1,345 Gold Train E1P2 trajectories.
  - 600 Error-recovery trajectories (empty search recovery, balance fallback).
  - 832 Synthetic trajectories covering 11 unseen tool categories.
- **Manifest:** See `/code/training_code/data_manifest.json` for file paths and SHA-256 checksums.

---

## 4. Run Instructions

### Evaluation / Inference Command (Offline Mode):
```bash
docker run --rm --gpus all --network none --shm-size=16g \
  --entrypoint bash \
  -v /path/to/test_data:/data:ro \
  -v /path/to/output:/result \
  zaic2026_lifemate_<team_name>:final /code/predict.sh
```

### Reproducibility Settings:
- Fixed random seed: `42` across Python `random`, `numpy`, and PyTorch.
- Deterministic decoding: Greedy decoding with `temperature = 0`.
- Runtime per sample: Average $\sim 6.5\text{s}$ per sample ($\le 30\text{s}$ limit).
