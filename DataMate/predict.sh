#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${DATA_DIR:-/data}"
RESULT_DIR="${RESULT_DIR:-/result}"
export DATAMATE_CACHE_DIR="${DATAMATE_CACHE_DIR:-/tmp/datamate_cache}"

mkdir -p "${RESULT_DIR}/logs"

python3 "${SCRIPT_DIR}/run.py" predict \
  --data-dir "${DATA_DIR}" \
  --output "${RESULT_DIR}/submission.jsonl" \
  --logs-dir "${RESULT_DIR}/logs" \
  --fill-abstain

