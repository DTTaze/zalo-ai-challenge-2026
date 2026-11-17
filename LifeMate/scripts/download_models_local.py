"""Download necessary models for local Docker packaging (LifeMate ZAC 2026)."""
import os
import shutil
from pathlib import Path
from huggingface_hub import snapshot_download

BASE_DIR = Path(__file__).resolve().parents[1]
MODELS_DIR = BASE_DIR / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

print("=== [1/3] Downloading Gipformer 68M ONNX (ASR) ===")
gip_dir = MODELS_DIR / "gipformer"
gip_dir.mkdir(exist_ok=True)
hf_tmp = BASE_DIR / "hf_asr_tmp"
snapshot_download("hugebenevolence/lifemate-final", allow_patterns="asr-gipformer/*", local_dir=str(hf_tmp))
for f in os.listdir(hf_tmp / "asr-gipformer"):
    shutil.copy(hf_tmp / "asr-gipformer" / f, gip_dir / f)
shutil.rmtree(hf_tmp, ignore_errors=True)
print("✓ Gipformer ONNX downloaded successfully!")

print("\n=== [2/3] Setting up LoRA Adapter ===")
adapter_dir = MODELS_DIR / "adapters" / "llm-lora-p1"
adapter_dir.mkdir(parents=True, exist_ok=True)
# If local checkpoint_best exists or download from HuggingFace
hf_lora_tmp = BASE_DIR / "hf_lora_tmp"
snapshot_download("hugebenevolence/lifemate-final", allow_patterns="llm-lora-p1/*", local_dir=str(hf_lora_tmp))
for f in os.listdir(hf_lora_tmp / "llm-lora-p1"):
    shutil.copy(hf_lora_tmp / "llm-lora-p1" / f, adapter_dir / f)
shutil.rmtree(hf_lora_tmp, ignore_errors=True)
print("✓ LoRA Adapter llm-lora-p1 downloaded successfully!")

print("\n=== [3/3] Downloading Qwen/Qwen3.5-4B Base Model ===")
qwen_dir = MODELS_DIR / "Qwen3.5-4B"
qwen_dir.mkdir(exist_ok=True)
print("Downloading Qwen/Qwen3.5-4B (safetensors only)...")
snapshot_download("Qwen/Qwen3.5-4B", local_dir=str(qwen_dir), ignore_patterns=["*.pt", "*.bin", "*.pth", "*.gguf"])
print("✓ Qwen3.5-4B downloaded successfully!")

print("\n=== All models are ready under LifeMate/models/! ===")
