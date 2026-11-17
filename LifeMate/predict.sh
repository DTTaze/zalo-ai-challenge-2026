#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${DATA_DIR:-/data}"
RESULT_DIR="${RESULT_DIR:-/result}"
VLLM_URL="${LIFEMATE_VLLM_URL:-http://127.0.0.1:8000/v1}"
VLLM_MODEL="${LIFEMATE_SERVED_MODEL:-lifemate}"
BASE_MODEL_PATH="${LIFEMATE_BASE_MODEL_PATH:-${SCRIPT_DIR}/models/Qwen3.5-4B}"
ASR_DIR="${LIFEMATE_ASR_DIR:-${SCRIPT_DIR}/models/gipformer}"
LORA_DIR="${SCRIPT_DIR}/models/adapters"

mkdir -p "${RESULT_DIR}/logs"

echo "=== LifeMate Offline Inference Starting ==="
echo "DATA_DIR: ${DATA_DIR}"
echo "RESULT_DIR: ${RESULT_DIR}"
echo "BASE_MODEL_PATH: ${BASE_MODEL_PATH}"
echo "ASR_DIR: ${ASR_DIR}"

# 1. Build vLLM command
VLLM_ARGS=(
  --model "${BASE_MODEL_PATH}"
  --served-model-name "Qwen/Qwen3.5-4B"
  --host 127.0.0.1
  --port 8000
  --max-model-len 16384
  --gpu-memory-utilization 0.88
  --seed 42
  --disable-log-requests
)

# Attach LoRA adapters if present
if [[ -d "${LORA_DIR}/llm-lora-p1" ]]; then
  VLLM_ARGS+=(
    --enable-lora
    --max-loras 4
    --max-lora-rank 64
    --lora-modules "lifemate=${LORA_DIR}/llm-lora-p1"
  )
  if [[ -d "${LORA_DIR}/llm-lora-e1" ]]; then
    VLLM_ARGS+=(--lora-modules "lifemate_e1=${LORA_DIR}/llm-lora-e1")
  fi
  if [[ -d "${LORA_DIR}/llm-lora-synth" ]]; then
    VLLM_ARGS+=(--lora-modules "lifemate_synth=${LORA_DIR}/llm-lora-synth")
  fi
elif [[ -d "${LORA_DIR}/checkpoint_best" ]]; then
  VLLM_ARGS+=(
    --enable-lora
    --max-loras 2
    --max-lora-rank 64
    --lora-modules "lifemate=${LORA_DIR}/checkpoint_best"
  )
fi

echo "Starting vLLM server..."
python3 -m vllm.entrypoints.openai.api_server "${VLLM_ARGS[@]}" > "${RESULT_DIR}/logs/model_server.log" 2>&1 &
VLLM_PID=$!
trap 'kill "${VLLM_PID}" 2>/dev/null || true' EXIT

# 2. Wait for vLLM Server to be ready
python3 - "${VLLM_URL}/models" "${VLLM_PID}" <<'PY'
import os
import sys
import time
import urllib.error
import urllib.request

url, pid = sys.argv[1], int(sys.argv[2])
deadline = time.monotonic() + 600
while time.monotonic() < deadline:
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            if response.status == 200:
                print("Local vLLM server is ready!", flush=True)
                break
    except (OSError, urllib.error.URLError):
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        raise SystemExit("vLLM exited before becoming ready; check /result/logs/model_server.log")
    time.sleep(2)
else:
    raise SystemExit("vLLM startup timed out after 600s; check /result/logs/model_server.log")
PY

# 3. Run Agent Inference
export PYTHONPATH="${SCRIPT_DIR}/src:${PYTHONPATH:-}"
export LIFEMATE_LLM_URL="http://127.0.0.1:8000/v1/chat/completions"
export LIFEMATE_SERVED_MODEL="${VLLM_MODEL}"
export LIFEMATE_ASR_DIR="${ASR_DIR}"
export LIFEMATE_ASR_THREADS="4"
export LIFEMATE_DEADLINE="27.0"
export LIFEMATE_ORCHESTRATION="E1P2"
export LIFEMATE_RETRY_CAP="2"
export LIFEMATE_MAX_TURNS="10"

echo "Starting LifeMate Agent prediction loop..."
python3 -m lifemate.docker_predict \
  --data "${DATA_DIR}" \
  --out "${RESULT_DIR}" \
  --asr-dir "${ASR_DIR}" \
  --model "${VLLM_MODEL}" \
  --deadline 27.0 \
  --max-turns 10

echo "=== LifeMate Offline Inference Finished Successfully ==="
