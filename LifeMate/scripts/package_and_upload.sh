#!/usr/bin/env bash
set -euo pipefail

TEAM_NAME="${1:-makeptitgreatagain}"
IMAGE_TAG="zaic2026_lifemate_${TEAM_NAME}:final"
ARCHIVE_NAME="zaic2026_lifemate_${TEAM_NAME}.tar.gz"
GDRIVE_PARENT_ID="1saebUEghxTH2tOsZGLlkH34jU2ECibWO"

echo "=========================================================="
echo "  LifeMate Final Solution Packaging & Submission Script   "
echo "  Target Image: ${IMAGE_TAG}"
echo "=========================================================="

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

# 1. Sync src/lifemate into packaging root
mkdir -p src models/gipformer models/adapters training_code/data/train
cp -r ../src/lifemate src/

# 2. Check essential models
echo "[1/5] Checking model assets in models/..."
if [[ ! -f "models/gipformer/encoder.onnx" ]]; then
  echo "Downloading Gipformer ONNX from HuggingFace..."
  python3 -c "
from huggingface_hub import snapshot_download
snapshot_download('hugebenevolence/lifemate-final', allow_patterns='asr-gipformer/*', local_dir='models/hf_tmp')
import shutil, os
for f in os.listdir('models/hf_tmp/asr-gipformer'):
    shutil.copy(os.path.join('models/hf_tmp/asr-gipformer', f), 'models/gipformer/')
shutil.rmtree('models/hf_tmp', ignore_errors=True)
"
fi

# 3. Build Docker Image
echo "[2/5] Building Docker Image: ${IMAGE_TAG}..."
docker build --platform linux/amd64 -t "${IMAGE_TAG}" .

# 4. Save and Compress Image
echo "[3/5] Saving and compressing image to ${ARCHIVE_NAME}..."
set -o pipefail
docker save "${IMAGE_TAG}" | gzip > "${ARCHIVE_NAME}"

# 5. Calculate Metrics
echo "[4/5] Computing uncompressed size and MD5 checksum..."
UNCOMPRESSED_BYTES=$(gzip -dc "${ARCHIVE_NAME}" | wc -c)
md5sum "${ARCHIVE_NAME}" > "${ARCHIVE_NAME}.md5"
MD5_HASH=$(awk '{print $1}' "${ARCHIVE_NAME}.md5")

echo "----------------------------------------------------------"
echo "  Uncompressed TAR Size (Bytes) : ${UNCOMPRESSED_BYTES}"
echo "  MD5 Checksum                 : ${MD5_HASH}"
echo "----------------------------------------------------------"

# 6. Upload directly to Google Drive via gdrive CLI
echo "[5/5] Uploading ${ARCHIVE_NAME} to Google Drive folder (ID: ${GDRIVE_PARENT_ID})..."
gdrive mutate upload "${ARCHIVE_NAME}" --parent "${GDRIVE_PARENT_ID}"
gdrive mutate upload "${ARCHIVE_NAME}.md5" --parent "${GDRIVE_PARENT_ID}"

echo "=========================================================="
echo "SUCCESS! Submission package is uploaded to Google Drive."
echo "Folder Link: https://drive.google.com/drive/folders/${GDRIVE_PARENT_ID}"
echo "Use the above MD5 and Uncompressed Bytes to fill the portal form."
echo "=========================================================="
