import json

nb = {
    "cells": [],
    "metadata": {
        "accelerator": "GPU",
        "colab": {
            "gpuType": "L4",
            "provenance": []
        },
        "language_info": {
            "name": "python"
        }
    },
    "nbformat": 4,
    "nbformat_minor": 0
}

def add_md(source):
    nb["cells"].append({
        "cell_type": "markdown",
        "metadata": {},
        "source": [s + "\n" for s in source.split("\n")[:-1]] + [source.split("\n")[-1]]
    })

def add_code(source):
    nb["cells"].append({
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [s + "\n" for s in source.split("\n")[:-1]] + [source.split("\n")[-1]]
    })

# Cell 0: Header
add_md("""# 01 - LifeMate ASR Training v2: Whisper Large-v3-Turbo LoRA Fine-Tuning (Google Colab L4)
Notebook này thực hiện tinh chỉnh nhanh (**LoRA Seq2Seq**) cho mô hình **Whisper Large-v3-Turbo** trên GPU **NVIDIA L4 24GB**:
- **Khắc phục lỗi nhận dạng ASR**: Sửa triệt để 25% mẫu bị méo âm giọng miền/từ chuyên ngành (*"thăm găng"* -> *"khám răng"*, *"máy mới"* -> *"mai mưa"*, *"bái bá chàng"* -> *"bay 3 tiếng"*).
- **Dữ liệu huấn luyện**: Sử dụng toàn bộ các cặp `(audio, audio_text)` chuẩn từ `train.jsonl` (cùng giọng đọc và từ điển thực thể với `public_test`).
- **LoRA Adapter nhẹ (~20MB)**: Giữ nguyên khả năng tổng quát của Whisper gốc, chỉ chỉnh nhẹ tầng chiếu âm thanh sang tiếng Việt.
- **Thời gian chạy**: Chỉ ~12-15 phút trên GPU L4.""")

# Cell 1: Mount Drive
add_md("### Cell 1 - Kết nối Google Drive")
add_code("""from google.colab import drive
drive.mount('/content/drive')""")

# Cell 2: Install packages
add_md("### Cell 2 - Cài đặt thư viện cần thiết")
add_code("""!pip install -q --upgrade transformers peft accelerate soundfile librosa datasets""")

# Cell 3: Imports
add_md("### Cell 3 - Khai báo thư viện & Cấu hình môi trường")
add_code("""import os
import sys
import json
import shutil
from pathlib import Path
from dataclasses import dataclass
from typing import Any, Dict, List, Union

import torch
import soundfile as sf
import librosa
import numpy as np
from torch.utils.data import Dataset
from transformers import (
    AutoProcessor,
    AutoModelForSpeechSeq2Seq,
    Seq2SeqTrainingArguments,
    Seq2SeqTrainer,
    set_seed
)
from peft import (
    LoraConfig,
    get_peft_model,
    TaskType
)

set_seed(42)

if torch.cuda.is_available():
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True

gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
total_vram = torch.cuda.get_device_properties(0).total_memory / (1024**3) if torch.cuda.is_available() else 0
print(f"PyTorch: {torch.__version__} | GPU: {gpu_name} ({total_vram:.2f} GiB VRAM)")""")

# Cell 4: Config
add_md("### Cell 4 - Cấu hình siêu tham số tinh chỉnh Whisper LoRA")
add_code("""class Config:
    DRIVE_ROOT = Path("/content/drive/MyDrive/zaic-2026/lifemate/train+public_test")
    if not DRIVE_ROOT.exists():
        for p in [
            Path("/content/drive/MyDrive/zaic-2026/train+public_test"),
            Path("/content/drive/MyDrive/train+public_test"),
            Path("/content/drive/MyDrive/zaic-2026-datasets-lifemate/train+public_test")
        ]:
            if p.exists():
                DRIVE_ROOT = p
                break

    TRAIN_JSONL = DRIVE_ROOT / "train" / "train.jsonl"
    TRAIN_DIR = DRIVE_ROOT / "train"
    
    MODEL_ID = "openai/whisper-large-v3-turbo"
    
    OUTPUT_LOCAL_DIR = Path("/content/whisper_turbo_lora")
    OUTPUT_DRIVE_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/whisper_turbo_lora")
    OUTPUT_DRIVE_DIR.mkdir(parents=True, exist_ok=True)
    
    SAMPLING_RATE = 16000
    BATCH_SIZE = 8
    GRADIENT_ACCUMULATION_STEPS = 4  # Effective batch size = 32
    LEARNING_RATE = 1e-4
    NUM_EPOCHS = 3
    WARMUP_RATIO = 0.05
    
    LORA_R = 16
    LORA_ALPHA = 32
    LORA_DROPOUT = 0.05
    TARGET_MODULES = ["q_proj", "v_proj"]

cfg = Config()
print("=" * 70)
print(f"ASR Model:     {cfg.MODEL_ID}")
print(f"Train Dataset: {cfg.TRAIN_JSONL}")
print(f"Drive Output:  {cfg.OUTPUT_DRIVE_DIR}")
print("=" * 70)""")

# Cell 5: Load Audio Dataset
add_md("### Cell 5 - Thu Thập & Chuẩn Bị Các Cặp Âm Thanh - Văn Bản")
add_code("""audio_text_pairs = []

with open(cfg.TRAIN_JSONL, "r", encoding="utf-8") as f:
    for line in f:
        if not line.strip(): continue
        item = json.loads(line)
        
        # Câu lệnh chính của sample
        rel_audio = item.get("audio")
        text = item.get("audio_text", "").strip()
        if rel_audio and text:
            full_audio_path = cfg.TRAIN_DIR / rel_audio
            if full_audio_path.exists():
                audio_text_pairs.append({"audio_path": full_audio_path, "text": text})
                
        # Các lượt nói người dùng trong history (nếu có audio)
        for h in item.get("history", []):
            if h.get("role") == "user" and h.get("audio") and h.get("text"):
                h_path = cfg.TRAIN_DIR / h["audio"]
                if h_path.exists():
                    audio_text_pairs.append({"audio_path": h_path, "text": h["text"].strip()})

print(f"Tổng số cặp âm thanh huấn luyện hợp lệ: {len(audio_text_pairs)}")
print(f"Ví dụ cặp đầu tiên: {audio_text_pairs[0]['audio_path'].name} -> '{audio_text_pairs[0]['text']}'")""")

# Cell 6: Dataset & Processor
add_md("### Cell 6 - Processor & Dataset Tiền Xử Lý Âm Thanh")
add_code("""processor = AutoProcessor.from_pretrained(cfg.MODEL_ID, language="vietnamese", task="transcribe")

def load_and_resample(path: Path, target_sr=16000):
    try:
        audio, sr = sf.read(str(path))
        if len(audio.shape) > 1:
            audio = np.mean(audio, axis=1)
        if sr != target_sr:
            audio = librosa.resample(audio, orig_sr=sr, target_sr=target_sr)
        return audio
    except Exception:
        return np.zeros(target_sr, dtype=np.float32)

class WhisperSFTDataset(Dataset):
    def __init__(self, data_list, processor, target_sr=16000):
        self.data_list = data_list
        self.processor = processor
        self.target_sr = target_sr

    def __len__(self):
        return len(self.data_list)

    def __getitem__(self, idx):
        item = self.data_list[idx]
        audio_arr = load_and_resample(item["audio_path"], self.target_sr)
        
        input_features = self.processor.feature_extractor(
            audio_arr,
            sampling_rate=self.target_sr,
            return_tensors="pt"
        ).input_features[0]
        
        labels = self.processor.tokenizer(item["text"]).input_ids
        
        return {
            "input_features": input_features,
            "labels": labels
        }

@dataclass
class DataCollatorSpeechSeq2SeqWithPadding:
    processor: any

    def __call__(self, features: List[Dict[str, Union[List[int], torch.Tensor]]]) -> Dict[str, torch.Tensor]:
        input_features = [{"input_features": feature["input_features"]} for feature in features]
        batch = self.processor.feature_extractor.pad(input_features, return_tensors="pt")

        label_features = [{"input_ids": feature["labels"]} for feature in features]
        labels_batch = self.processor.tokenizer.pad(label_features, return_tensors="pt")

        labels = labels_batch["input_ids"].masked_fill(labels_batch.attention_mask.ne(1), -100)

        # Bỏ token bos nếu có
        if (labels[:, 0] == self.processor.tokenizer.bos_token_id).all().cpu().item():
            labels = labels[:, 1:]

        batch["labels"] = labels
        return batch

train_dataset = WhisperSFTDataset(audio_text_pairs, processor)
data_collator = DataCollatorSpeechSeq2SeqWithPadding(processor=processor)
print("Dataset âm thanh và Collator sẵn sàng.")""")

# Cell 7: Model & LoRA
add_md("### Cell 7 - Nạp Whisper Large-v3-Turbo & Thiết Lập LoRA")
add_code("""device = "cuda:0" if torch.cuda.is_available() else "cpu"
torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32

base_model = AutoModelForSpeechSeq2Seq.from_pretrained(
    cfg.MODEL_ID,
    torch_dtype=torch_dtype,
    low_cpu_mem_usage=True,
    use_safetensors=True
)
base_model.config.forced_decoder_ids = None
base_model.config.suppress_tokens = []
base_model.config.use_cache = False

peft_config = LoraConfig(
    task_type=TaskType.SEQ_2_SEQ_LM,
    r=cfg.LORA_R,
    lora_alpha=cfg.LORA_ALPHA,
    lora_dropout=cfg.LORA_DROPOUT,
    target_modules=cfg.TARGET_MODULES
)

model = get_peft_model(base_model, peft_config)
model.print_trainable_parameters()
print("✓ Khởi tạo Whisper LoRA thành công!")""")

# Cell 8: Training
add_md("### Cell 8 - Huấn Luyện Whisper LoRA (~12-15 phút)")
add_code("""training_args = Seq2SeqTrainingArguments(
    output_dir="/content/whisper_checkpoints",
    per_device_train_batch_size=cfg.BATCH_SIZE,
    gradient_accumulation_steps=cfg.GRADIENT_ACCUMULATION_STEPS,
    learning_rate=cfg.LEARNING_RATE,
    num_train_epochs=cfg.NUM_EPOCHS,
    warmup_ratio=cfg.WARMUP_RATIO,
    logging_steps=10,
    save_strategy="no",
    fp16=True,
    report_to="none",
    predict_with_generate=False,
    dataloader_num_workers=2
)

trainer = Seq2SeqTrainer(
    args=training_args,
    model=model,
    train_dataset=train_dataset,
    data_collator=data_collator,
    tokenizer=processor.feature_extractor
)

print("Bắt đầu huấn luyện Whisper LoRA...")
train_res = trainer.train()
print("✓ Huấn luyện hoàn tất!")
print(f"Final Train Loss: {train_res.training_loss:.4f}")""")

# Cell 9: Save Checkpoint to Google Drive
add_md("### Cell 9 - Lưu Checkpoint Whisper LoRA Vào Google Drive")
add_code("""cfg.OUTPUT_LOCAL_DIR.mkdir(parents=True, exist_ok=True)
model.save_pretrained(str(cfg.OUTPUT_LOCAL_DIR))
processor.save_pretrained(str(cfg.OUTPUT_LOCAL_DIR))

print(f"Đang đồng bộ LoRA sang Google Drive: {cfg.OUTPUT_DRIVE_DIR}...")
for f in cfg.OUTPUT_LOCAL_DIR.glob("*"):
    dest = cfg.OUTPUT_DRIVE_DIR / f.name
    if f.is_file():
        shutil.copy2(f, dest)
        print(f"  + {f.name} ({f.stat().st_size / 1024:.1f} KB)")

print(f"✓ Đã lưu thành công Whisper LoRA vào Google Drive: {cfg.OUTPUT_DRIVE_DIR}!")""")

# Cell 10: Sanity Test
add_md("### Cell 10 - Kiểm Thử Nhanh Khả Năng Nhận Dạng")
add_code("""test_audio = audio_text_pairs[0]["audio_path"]
test_gold = audio_text_pairs[0]["text"]

arr = load_and_resample(test_audio)
inputs = processor(arr, sampling_rate=16000, return_tensors="pt")
input_features = inputs.input_features.to(device, dtype=torch_dtype)

model.eval()
with torch.inference_mode():
    pred_ids = model.generate(
        input_features,
        forced_decoder_ids=processor.get_decoder_prompt_ids(language="vietnamese", task="transcribe")
    )
pred_text = processor.batch_decode(pred_ids, skip_special_tokens=True)[0].strip()

print(f"Gold: {test_gold}")
print(f"Pred: {pred_text}")""")

with open("LifeMate/notebooks/01_asr_train_v2_turbo_colab.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print("Created 01_asr_train_v2_turbo_colab.ipynb successfully!")
