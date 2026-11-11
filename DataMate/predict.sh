#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${DATA_DIR:-/data}"
RESULT_DIR="${RESULT_DIR:-/result}"
export DATAMATE_CACHE_DIR="${DATAMATE_CACHE_DIR:-/tmp/datamate_cache}"
VLLM_URL="${DATAMATE_VLLM_URL:-http://127.0.0.1:8000/v1}"
VLLM_MODEL="${DATAMATE_VLLM_MODEL:-Qwen/Qwen2.5-14B-Instruct-AWQ}"
MODEL_PATH="${DATAMATE_MODEL_PATH:-${SCRIPT_DIR}/models/Qwen2.5-14B-Instruct-AWQ}"

mkdir -p "${RESULT_DIR}/logs"

if [[ ! -f "${MODEL_PATH}/config.json" ]]; then
  echo "Missing packaged model at ${MODEL_PATH}" >&2
  exit 1
fi

python3 -m vllm.entrypoints.openai.api_server \
  --model "${MODEL_PATH}" \
  --served-model-name "${VLLM_MODEL}" \
  --host 127.0.0.1 --port 8000 \
  --tensor-parallel-size 2 \
  --max-model-len 16384 \
  --max-num-seqs 4 \
  --gpu-memory-utilization 0.85 \
  --seed 42 \
  --disable-log-requests \
  > "${RESULT_DIR}/logs/model_server.log" 2>&1 &
VLLM_PID=$!
trap 'kill "${VLLM_PID}" 2>/dev/null || true' EXIT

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
                print("Local vLLM model is ready", flush=True)
                break
    except (OSError, urllib.error.URLError):
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        raise SystemExit("vLLM exited before becoming ready; see /result/logs/model_server.log")
    time.sleep(2)
else:
    raise SystemExit("vLLM startup exceeded 600 seconds; see /result/logs/model_server.log")
PY

python3 "${SCRIPT_DIR}/run.py" predict \
  --data-dir "${DATA_DIR}" \
  --backend local_vllm \
  --agent-mode tools \
  --vllm-url "${VLLM_URL}" \
  --vllm-model "${VLLM_MODEL}" \
  --workers 4 \
  --output "${RESULT_DIR}/submission.jsonl" \
  --logs-dir "${RESULT_DIR}/logs" \
  --no-resume \
  --fill-abstain

