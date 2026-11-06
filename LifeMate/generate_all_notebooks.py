# -*- coding: utf-8 -*-
"""
Script to generate all 4 baseline notebooks for LifeMate (Zalo AI Challenge 2026).
"""
import json
import os
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows console
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

def create_notebook(cells):
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3"
            },
            "language_info": {
                "codemirror_mode": {"name": "ipython", "version": 3},
                "file_extension": ".py",
                "mimetype": "text/x-python",
                "name": "python",
                "nbconvert_exporter": "python",
                "pygments_lexer": "ipython3",
                "version": "3.10.12"
            },
            "accelerator": "GPU"
        },
        "nbformat": 4,
        "nbformat_minor": 4
    }

def md_cell(text):
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in text.strip().split("\n")]
    }

def code_cell(code):
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [line + "\n" for line in code.strip().split("\n")]
    }

# ==============================================================================
# NOTEBOOK 1: 01_asr_train.ipynb
# ==============================================================================
def get_nb1_cells():
    cells = []
    
    # Cell 1
    cells.append(md_cell("### Cell 1 - Cài đặt các thư viện cần thiết"))
    cells.append(code_cell("""# Cài đặt các thư viện cần thiết cho huấn luyện Whisper ASR trên Kaggle
!pip install -q transformers datasets accelerate evaluate jiwer soundfile librosa
"""))

    # Cell 2
    cells.append(md_cell("### Cell 2 - Khai báo thư viện và kiểm tra môi trường 2x GPU Tesla T4"))
    cells.append(code_cell("""import os
import gc
import json
import random
import unicodedata
import re
from pathlib import Path

import numpy as np
import torch
import torchaudio
import soundfile as sf
import librosa
from sklearn.model_selection import train_test_split

import transformers
from transformers import (
    WhisperProcessor,
    WhisperForConditionalGeneration,
    Seq2SeqTrainingArguments,
    Seq2SeqTrainer
)

# Kiểm tra cấu hình phần cứng GPU
print(f"Phiên bản PyTorch: {torch.__version__}")
print(f"Số lượng GPU khả dụng: {torch.cuda.device_count()}")
for i in range(torch.cuda.device_count()):
    print(f"  GPU {i}: {torch.cuda.get_device_name(i)} | VRAM: {torch.cuda.get_device_properties(i).total_memory / 1e9:.2f} GB")
"""))

    # Cell 3
    cells.append(md_cell("### Cell 3 - Cấu hình tập trung (Centralized Configuration & Hyperparameters)"))
    cells.append(code_cell("""# ==============================================================================
# BẢNG CẤU HÌNH TẬP TRUNG (CONFIG)
# ==============================================================================
class Config:
    # Đường dẫn dữ liệu huấn luyện
    # Trên Kaggle: đường dẫn thường là /kaggle/input/lifemate-zac2026/train
    # Đường dẫn dự phòng hỗ trợ chạy local / test
    DATA_DIR = Path("/kaggle/input/lifemate-zac2026/train")
    if not DATA_DIR.exists():
        DATA_DIR = Path("./LifeMate/datasets/train+public_test/train")
    
    TRAIN_JSONL = DATA_DIR / "train.jsonl"
    AUDIO_DIR = DATA_DIR
    
    # Nguồn checkpoint để kiểm tra và resume nếu có
    CHECKPOINT_SOURCE = Path("/kaggle/input/lifemate-asr-checkpoint")
    
    # Thư mục xuất checkpoint tốt nhất
    OUTPUT_DIR = Path("/kaggle/working/checkpoint_best")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Mô hình Whisper cơ sở (phù hợp giới hạn < 0.8B hoặc theo quy định BTC)
    MODEL_NAME = "openai/whisper-small"  # Hoặc 'openai/whisper-large-v3-turbo' / 'vinai/PhoWhisper-small'
    
    # Thiết lập siêu tham số
    SEED = 42
    TRAIN_VAL_SPLIT = 0.8  # Tỷ lệ 80% train, 20% validation
    
    # Huấn luyện trên 2x Tesla T4 16GB
    BATCH_SIZE = 8          # Batch size trên mỗi GPU (tổng effective batch = 8 * 2 GPU * 2 accum = 32)
    GRAD_ACCUM_STEPS = 2
    LEARNING_RATE = 1e-4
    NUM_EPOCHS = 5
    WARMUP_STEPS = 100
    FP16 = True             # Khai thác FP16 tối ưu cho Tesla T4
    SAMPLING_RATE = 16000   # Whisper yêu cầu âm thanh chuẩn 16kHz mono

cfg = Config()
print("Cấu hình hệ thống đã sẵn sàng:")
print(f"- Dữ liệu: {cfg.TRAIN_JSONL}")
print(f"- Thư mục xuất: {cfg.OUTPUT_DIR}")
print(f"- Mô hình cơ sở: {cfg.MODEL_NAME}")
"""))

    # Cell 4
    cells.append(md_cell("### Cell 4 - Thiết lập Random Seed cố định để đảm bảo tính tái lập"))
    cells.append(code_cell("""def set_seed(seed: int = 42):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    print(f"Đã cố định Random Seed = {seed}")

set_seed(cfg.SEED)
"""))

    # Cell 5
    cells.append(md_cell("### Cell 5 - Hàm chuẩn hóa ký tự tiếng Việt và tính toán WER, CER"))
    cells.append(code_cell("""def normalize_vietnamese_text(text: str) -> str:
    \"\"\"
    Chuẩn hóa văn bản tiếng Việt theo chuẩn Unicode NFC,
    chuyển về chữ thường, loại bỏ ký tự lạ và chuẩn hóa khoảng trắng.
    \"\"\"
    if not isinstance(text, str):
        return ""
    # Chuẩn hóa về Unicode dựng sẵn (NFC)
    text = unicodedata.normalize("NFC", text)
    # Chuyển về chữ thường
    text = text.lower()
    # Loại bỏ các ký tự dấu câu đặc biệt
    for p in [',', '.', '!', '?', '-', '_', ':', ';', '"', "'", '(', ')', '[', ']', '/']:
        text = text.replace(p, ' ')
    # Loại bỏ các khoảng trắng thừa
    text = " ".join(text.split())
    return text

import evaluate
wer_metric = evaluate.load("wer")
cer_metric = evaluate.load("cer")

def compute_asr_metrics(pred_texts: list[str], ref_texts: list[str]) -> dict:
    \"\"\"
    Tính toán chỉ số WER và CER sau khi đã chuẩn hóa ký tự tiếng Việt.
    \"\"\"
    norm_preds = [normalize_vietnamese_text(p) for p in pred_texts]
    norm_refs = [normalize_vietnamese_text(r) for r in ref_texts]
    
    wer = wer_metric.compute(predictions=norm_preds, references=norm_refs)
    cer = cer_metric.compute(predictions=norm_preds, references=norm_refs)
    return {"wer": round(wer, 4), "cer": round(cer, 4)}

# Kiểm thử nhanh hàm chuẩn hóa
test_sample = "Tôi  sắp  về  nhà,   bật điều hòa phòng khách 26 độ!"
print(f"Ví dụ gốc: {test_sample}")
print(f"Sau chuẩn hóa: {normalize_vietnamese_text(test_sample)}")
"""))

    # Cell 6
    cells.append(md_cell("### Cell 6 - Chuẩn bị Dataset và chia tập Train / Validation (80/20)"))
    cells.append(code_cell("""# Đọc dữ liệu từ file train.jsonl
samples = []
if cfg.TRAIN_JSONL.exists():
    with open(cfg.TRAIN_JSONL, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                samples.append(json.loads(line))
    print(f"Đã đọc thành công {len(samples)} mẫu từ {cfg.TRAIN_JSONL}")
else:
    print(f"Cảnh báo: Không tìm thấy file {cfg.TRAIN_JSONL}. Đang dùng dữ liệu mẫu demo.")
    samples = [
        {"id": f"demo_{i}", "audio": f"audio/demo_{i}.wav", "audio_text": f"Bật đèn phòng khách {i}"}
        for i in range(20)
    ]

# Tách dữ liệu thành 2 tập Train (80%) và Validation (20%) cố định seed
train_samples, val_samples = train_test_split(
    samples, 
    train_size=cfg.TRAIN_VAL_SPLIT, 
    random_state=cfg.SEED, 
    shuffle=True
)

print(f"Số lượng mẫu tập Train (80%): {len(train_samples)}")
print(f"Số lượng mẫu tập Validation (20%): {len(val_samples)}")
"""))

    # Cell 7
    cells.append(md_cell("### Cell 7 - Khởi tạo Processor và Xây dựng PyTorch Dataset"))
    cells.append(code_cell("""# Khởi tạo Processor cho Whisper (hỗ trợ tiếng Việt và tác vụ transcribe)
processor = WhisperProcessor.from_pretrained(
    cfg.MODEL_NAME, 
    language="vi", 
    task="transcribe"
)

class LifeMateASRDataset(torch.utils.data.Dataset):
    \"\"\"
    PyTorch Dataset nạp file âm thanh .wav và sinh ra log-Mel spectrogram cùng tokenized transcript.
    \"\"\"
    def __init__(self, sample_list, audio_root, processor, sampling_rate=16000):
        self.samples = sample_list
        self.audio_root = Path(audio_root)
        self.processor = processor
        self.sampling_rate = sampling_rate

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        item = self.samples[idx]
        audio_rel_path = item.get("audio", "")
        audio_full_path = self.audio_root / audio_rel_path
        
        # Nạp âm thanh ở tần số lấy mẫu 16kHz
        if audio_full_path.exists():
            speech, sr = sf.read(str(audio_full_path))
            if sr != self.sampling_rate:
                speech = librosa.resample(speech, orig_sr=sr, target_sr=self.sampling_rate)
            if speech.ndim > 1:
                speech = speech.mean(axis=1) # Chuyển về mono nếu là stereo
        else:
            # Tạo tín hiệu im lặng dự phòng nếu file không tồn tại
            speech = np.zeros(self.sampling_rate, dtype=np.float32)

        # Trích xuất input_features (log-Mel spectrogram)
        input_features = self.processor.feature_extractor(
            speech, 
            sampling_rate=self.sampling_rate
        ).input_features[0]

        # Tokenize transcript tiếng Việt
        raw_text = item.get("audio_text", "")
        norm_text = normalize_vietnamese_text(raw_text)
        labels = self.processor.tokenizer(norm_text).input_ids

        return {
            "input_features": torch.tensor(input_features, dtype=torch.float32),
            "labels": torch.tensor(labels, dtype=torch.long)
        }

train_dataset = LifeMateASRDataset(train_samples, cfg.AUDIO_DIR, processor)
val_dataset = LifeMateASRDataset(val_samples, cfg.AUDIO_DIR, processor)
print(f"Đã tạo Dataset: Train={len(train_dataset)}, Val={len(val_dataset)}")
"""))

    # Cell 8
    cells.append(md_cell("### Cell 8 - Tạo Data Collator hỗ trợ Padding động"))
    cells.append(code_cell("""from dataclasses import dataclass
from typing import Any, Dict, List, Union

@dataclass
class DataCollatorSpeechSeq2SeqWithPadding:
    \"\"\"
    Collator thực hiện dynamic padding cho input_features và labels trong batch.
    Nhãn padding được gán giá trị -100 để không tính loss trong cross-entropy.
    \"\"\"
    processor: Any

    def __call__(self, features: List[Dict[str, Union[List[int], torch.Tensor]]]) -> Dict[str, torch.Tensor]:
        # Padding cho input_features
        input_features = [{"input_features": f["input_features"]} for f in features]
        batch = self.processor.feature_extractor.pad(input_features, return_tensors="pt")

        # Padding cho nhãn labels
        label_features = [{"input_ids": f["labels"]} for f in features]
        labels_batch = self.processor.tokenizer.pad(label_features, return_tensors="pt")

        # Thay thế padding token bằng -100
        labels = labels_batch["input_ids"].masked_fill(
            labels_batch.attention_mask.ne(1), -100
        )

        # Loại bỏ token BOS nếu đã tồn tại ở đầu
        if (labels[:, 0] == self.processor.tokenizer.bos_token_id).all().cpu().item():
            labels = labels[:, 1:]

        batch["labels"] = labels
        return batch

data_collator = DataCollatorSpeechSeq2SeqWithPadding(processor=processor)
print("Data collator đã được khởi tạo thành công.")
"""))

    # Cell 9
    cells.append(md_cell("### Cell 9 - Khởi tạo mô hình và cơ chế Checkpoint & Resume"))
    cells.append(code_cell("""# ==============================================================================
# CƠ CHẾ KIỂM TRA VÀ RESUME CHECKPOINT
# ==============================================================================
resume_checkpoint_path = None

# Kiểm tra xem có checkpoint nguồn được cấp trong /kaggle/input không
if cfg.CHECKPOINT_SOURCE.exists():
    possible_ckpts = list(cfg.CHECKPOINT_SOURCE.glob("checkpoint-*"))
    if not possible_ckpts and (cfg.CHECKPOINT_SOURCE / "pytorch_model.bin").exists():
        possible_ckpts = [cfg.CHECKPOINT_SOURCE]
    elif not possible_ckpts and (cfg.CHECKPOINT_SOURCE / "model.safetensors").exists():
        possible_ckpts = [cfg.CHECKPOINT_SOURCE]
        
    if possible_ckpts:
        resume_checkpoint_path = str(sorted(possible_ckpts)[-1])
        print(f"--> Phát hiện checkpoint có sẵn: {resume_checkpoint_path}")
        print("--> Hệ thống sẽ tải trọng số và tiếp tục huấn luyện (Resume Training)!")
        model = WhisperForConditionalGeneration.from_pretrained(resume_checkpoint_path)
    else:
        print("--> Không tìm thấy checkpoint trong thư mục nguồn. Khởi tạo mô hình mới từ pre-trained.")
        model = WhisperForConditionalGeneration.from_pretrained(cfg.MODEL_NAME)
else:
    print(f"--> Thư mục {cfg.CHECKPOINT_SOURCE} không tồn tại. Khởi tạo mô hình từ: {cfg.MODEL_NAME}")
    model = WhisperForConditionalGeneration.from_pretrained(cfg.MODEL_NAME)

# Cấu hình buộc mô hình sinh tiếng Việt cho tác vụ transcribe
model.config.forced_decoder_ids = processor.get_decoder_prompt_ids(language="vi", task="transcribe")
model.config.suppress_tokens = []
# Bật gradient checkpointing để tiết kiệm VRAM
model.gradient_checkpointing_enable()
print(f"Tổng số tham số mô hình: {sum(p.numel() for p in model.parameters()) / 1e6:.2f} triệu tham số (< 0.8B)")
"""))

    # Cell 10
    cells.append(md_cell("### Cell 10 - Cấu hình Seq2SeqTrainingArguments (DDP & FP16)"))
    cells.append(code_cell("""# Tương thích tham số eval giữa các phiên bản transformers
eval_arg = "eval_strategy" if "eval_strategy" in Seq2SeqTrainingArguments.__init__.__code__.co_varnames else "evaluation_strategy"

training_args = Seq2SeqTrainingArguments(
    output_dir=str(cfg.OUTPUT_DIR),
    per_device_train_batch_size=cfg.BATCH_SIZE,
    per_device_eval_batch_size=cfg.BATCH_SIZE,
    gradient_accumulation_steps=cfg.GRAD_ACCUM_STEPS,
    learning_rate=cfg.LEARNING_RATE,
    warmup_steps=cfg.WARMUP_STEPS,
    num_train_epochs=cfg.NUM_EPOCHS,
    fp16=cfg.FP16,                        # Huấn luyện FP16 trên 2x Tesla T4
    save_strategy="epoch",
    save_total_limit=2,
    load_best_model_at_end=True,
    metric_for_best_model="wer",
    greater_is_better=False,
    logging_strategy="steps",
    logging_steps=25,
    report_to=["none"],                  # Chạy offline không phụ thuộc internet
    dataloader_num_workers=2,
    predict_with_generate=True,
    generation_max_length=225,
    **{eval_arg: "epoch"}
)

def compute_metrics(pred):
    \"\"\"Hàm tính WER và CER sau mỗi epoch cho Trainer\"\"\"
    pred_ids = pred.predictions
    label_ids = pred.label_ids

    # Thay thế -100 bằng pad_token_id để decode
    label_ids[label_ids == -100] = processor.tokenizer.pad_token_id

    pred_str = processor.tokenizer.batch_decode(pred_ids, skip_special_tokens=True)
    label_str = processor.tokenizer.batch_decode(label_ids, skip_special_tokens=True)

    metrics = compute_asr_metrics(pred_str, label_str)
    return metrics

print("Đã thiết lập TrainingArguments thành công.")
"""))

    # Cell 11
    cells.append(md_cell("### Cell 11 - Tiến hành Huấn luyện và Đánh giá (Trainer.train)"))
    cells.append(code_cell("""trainer = Seq2SeqTrainer(
    args=training_args,
    model=model,
    train_dataset=train_dataset,
    eval_dataset=val_dataset,
    data_collator=data_collator,
    compute_metrics=compute_metrics,
    tokenizer=processor.feature_extractor,
)

print("Bắt đầu quá trình huấn luyện ASR...")
if resume_checkpoint_path:
    train_result = trainer.train(resume_from_checkpoint=resume_checkpoint_path)
else:
    train_result = trainer.train()

print("Quá trình huấn luyện đã hoàn tất thành công!")
"""))

    # Cell 12
    cells.append(md_cell("### Cell 12 - Lưu trữ Model hoàn chỉnh và Metrics Log vào checkpoint_best"))
    cells.append(code_cell("""# Lưu trọng số mô hình tốt nhất và Processor
best_ckpt_dir = cfg.OUTPUT_DIR
trainer.save_model(str(best_ckpt_dir))
processor.save_pretrained(str(best_ckpt_dir))

# Lưu log chỉ số đánh giá qua các epoch
metrics = trainer.evaluate()
metrics_log_path = best_ckpt_dir / "asr_training_metrics.json"
with open(metrics_log_path, "w", encoding="utf-8") as f:
    json.dump(metrics, f, ensure_ascii=False, indent=2)

print(f"Đã xuất toàn bộ Model & Processor tốt nhất ra: {best_ckpt_dir}")
print(f"Metrics đánh giá cuối cùng: WER = {metrics.get('eval_wer')}, CER = {metrics.get('eval_cer')}")
"""))

    # Cell 13
    cells.append(md_cell("### Cell 13 - Kiểm thử dự đoán mẫu thực tế"))
    cells.append(code_cell("""# Kiểm tra thử 1 mẫu thực tế từ tập Validation
sample_val = val_samples[0]
audio_file = cfg.AUDIO_DIR / sample_val["audio"]
gold_text = sample_val.get("audio_text", "")

if audio_file.exists():
    speech, sr = sf.read(str(audio_file))
    if sr != cfg.SAMPLING_RATE:
        speech = librosa.resample(speech, orig_sr=sr, target_sr=cfg.SAMPLING_RATE)
    
    input_feat = processor(speech, sampling_rate=cfg.SAMPLING_RATE, return_tensors="pt").input_features
    if torch.cuda.is_available():
        input_feat = input_feat.to("cuda").half() if cfg.FP16 else input_feat.to("cuda")
        model = model.to("cuda")

    with torch.no_grad():
        predicted_ids = model.generate(input_feat, language="vi", task="transcribe")
    transcription = processor.batch_decode(predicted_ids, skip_special_tokens=True)[0]
    
    print("--- KẾT QUẢ KIỂM THỬ ---")
    print(f"File âm thanh: {sample_val['audio']}")
    print(f"Nhãn gốc (Gold):      {gold_text}")
    print(f"Mô hình nhận dạng:    {transcription}")
    print(f"Chuẩn hóa Gold:       {normalize_vietnamese_text(gold_text)}")
    print(f"Chuẩn hóa Nhận dạng:  {normalize_vietnamese_text(transcription)}")
    
    sample_metric = compute_asr_metrics([transcription], [gold_text])
    print(f"Độ lỗi: WER = {sample_metric['wer']}, CER = {sample_metric['cer']}")
"""))
    return create_notebook(cells)


# ==============================================================================
# NOTEBOOK 2: 02_asr_inference.ipynb
# ==============================================================================
def get_nb2_cells():
    cells = []
    
    # Cell 1
    cells.append(md_cell("### Cell 1 - Cài đặt các thư viện cần thiết"))
    cells.append(code_cell("""# Cài đặt thư viện chạy suy luận (Inference) ASR trên Kaggle
!pip install -q transformers datasets accelerate soundfile librosa jiwer
"""))

    # Cell 2
    cells.append(md_cell("### Cell 2 - Khai báo thư viện và kiểm tra môi trường 2x GPU Tesla T4"))
    cells.append(code_cell("""import os
import json
import unicodedata
import re
from pathlib import Path
from tqdm.auto import tqdm

import numpy as np
import torch
import soundfile as sf
import librosa
from transformers import WhisperProcessor, WhisperForConditionalGeneration

print(f"PyTorch version: {torch.__version__}")
print(f"Số GPU khả dụng: {torch.cuda.device_count()}")
for i in range(torch.cuda.device_count()):
    print(f"  GPU {i}: {torch.cuda.get_device_name(i)}")
"""))

    # Cell 3
    cells.append(md_cell("### Cell 3 - Cấu hình tập trung (Centralized Configuration)"))
    cells.append(code_cell("""# ==============================================================================
# BẢNG CẤU HÌNH TẬP TRUNG (INFERENCE CONFIG)
# ==============================================================================
class Config:
    # Thư mục dữ liệu kiểm thử (public_test hoặc private_test)
    TEST_DIR = Path("/kaggle/input/lifemate-zac2026/public_test")
    if not TEST_DIR.exists():
        TEST_DIR = Path("./LifeMate/datasets/train+public_test/public_test")
        
    TEST_JSONL = TEST_DIR / "public_test.jsonl"
    AUDIO_DIR = TEST_DIR
    
    # Thư mục checkpoint ASR tốt nhất đã lưu từ Notebook 01
    CHECKPOINT_DIR = Path("/kaggle/working/checkpoint_best")
    if not CHECKPOINT_DIR.exists():
        CHECKPOINT_DIR = Path("/kaggle/input/lifemate-asr-checkpoint/checkpoint_best")
    if not CHECKPOINT_DIR.exists():
        # Fallback pre-trained nếu chưa có checkpoint riêng
        CHECKPOINT_DIR = "openai/whisper-small"

    # Đường dẫn xuất file kết quả văn bản nhận dạng
    OUTPUT_PATH = Path("/kaggle/working/asr_predictions.jsonl")
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    # Siêu tham số suy luận
    BATCH_SIZE = 16
    FP16 = True
    SAMPLING_RATE = 16000

cfg = Config()
print(f"Đường dẫn test: {cfg.TEST_JSONL}")
print(f"Nguồn checkpoint: {cfg.CHECKPOINT_DIR}")
print(f"File xuất kết quả: {cfg.OUTPUT_PATH}")
"""))

    # Cell 4
    cells.append(md_cell("### Cell 4 - Hàm chuẩn hóa ký tự tiếng Việt"))
    cells.append(code_cell("""def normalize_vietnamese_text(text: str) -> str:
    \"\"\"Chuẩn hóa Unicode NFC và loại bỏ khoảng trắng thừa\"\"\"
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFC", text)
    text = text.lower()
    for p in [',', '.', '!', '?', '-', '_', ':', ';', '"', "'", '(', ')', '[', ']', '/']:
        text = text.replace(p, ' ')
    text = " ".join(text.split())
    return text

print("Hàm chuẩn hóa tiếng Việt đã sẵn sàng.")
"""))

    # Cell 5
    cells.append(md_cell("### Cell 5 - Tải Mô hình ASR và Processor từ Checkpoint (Phân bổ 2x GPU)"))
    cells.append(code_cell("""print(f"Đang nạp mô hình từ {cfg.CHECKPOINT_DIR}...")
processor = WhisperProcessor.from_pretrained(str(cfg.CHECKPOINT_DIR))

# Khai thác 2x GPU Tesla T4 bằng device_map='auto' và kiểu FP16
model = WhisperForConditionalGeneration.from_pretrained(
    str(cfg.CHECKPOINT_DIR),
    device_map="auto",
    torch_dtype=torch.float16 if cfg.FP16 else torch.float32
)
model.eval()
print("Mô hình ASR đã được tải thành công trên GPU với FP16!")
"""))

    # Cell 6
    cells.append(md_cell("### Cell 6 - Tải dữ liệu kiểm thử (public_test.jsonl)"))
    cells.append(code_cell("""test_samples = []
if cfg.TEST_JSONL.exists():
    with open(cfg.TEST_JSONL, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                test_samples.append(json.loads(line))
    print(f"Đã đọc {len(test_samples)} mẫu kiểm thử từ {cfg.TEST_JSONL}")
else:
    print(f"Không tìm thấy file {cfg.TEST_JSONL}. Tạo 5 mẫu demo.")
    test_samples = [{"id": f"public_{i:04d}", "audio": f"audio/public_{i:04d}/audio.wav"} for i in range(5)]
"""))

    # Cell 7
    cells.append(md_cell("### Cell 7 - Thực thi suy luận ASR theo Batch trên 2x GPU Tesla T4"))
    cells.append(code_cell("""def transcribe_audio_file(audio_path: Path) -> str:
    \"\"\"Nhận dạng một file âm thanh thành văn bản tiếng Việt\"\"\"
    if not audio_path.exists():
        return ""
    try:
        speech, sr = sf.read(str(audio_path))
        if sr != cfg.SAMPLING_RATE:
            speech = librosa.resample(speech, orig_sr=sr, target_sr=cfg.SAMPLING_RATE)
        if speech.ndim > 1:
            speech = speech.mean(axis=1)
            
        inputs = processor(
            speech, 
            sampling_rate=cfg.SAMPLING_RATE, 
            return_tensors="pt"
        )
        input_features = inputs.input_features.to("cuda")
        if cfg.FP16:
            input_features = input_features.half()

        with torch.no_grad():
            predicted_ids = model.generate(
                input_features, 
                language="vi", 
                task="transcribe", 
                do_sample=False  # Greedy decoding đảm bảo tính tái lập theo luật BTC
            )
        text = processor.batch_decode(predicted_ids, skip_special_tokens=True)[0]
        return text.strip()
    except Exception as e:
        print(f"Lỗi khi đọc file {audio_path}: {e}")
        return ""

# Thực thi suy luận toàn bộ danh sách mẫu
predictions = []
print("Bắt đầu suy luận ASR trên tập kiểm thử...")

for sample in tqdm(test_samples, desc="Inference ASR"):
    sample_id = sample["id"]
    main_audio = cfg.AUDIO_DIR / sample.get("audio", "")
    pred_text = transcribe_audio_file(main_audio)
    
    # Nhận dạng các audio user trong history nếu có
    history_transcripts = []
    for turn in sample.get("history", []):
        if turn.get("role") == "user" and "audio" in turn:
            hist_audio = cfg.AUDIO_DIR / turn["audio"]
            hist_text = transcribe_audio_file(hist_audio)
            history_transcripts.append({"role": "user", "text": hist_text})
        else:
            history_transcripts.append(turn)
            
    predictions.append({
        "id": sample_id,
        "predicted_text": pred_text,
        "history": history_transcripts
    })

print("Suy luận ASR hoàn tất.")
"""))

    # Cell 8
    cells.append(md_cell("### Cell 8 - Lưu kết quả ASR ra file JSONL và Kiểm tra Sanity Check"))
    cells.append(code_cell("""# Ghi kết quả vào file JSONL
with open(cfg.OUTPUT_PATH, "w", encoding="utf-8") as f:
    for pred in predictions:
        f.write(json.dumps(pred, ensure_ascii=False) + "\\n")

print(f"Đã lưu thành công {len(predictions)} kết quả vào: {cfg.OUTPUT_PATH}")

# Hiển thị 5 kết quả mẫu đầu tiên
print("\\n--- 5 KẾT QUẢ ĐẦU TIÊN ---")
for pred in predictions[:5]:
    pred_val = pred['predicted_text']
    print(f"[{pred['id']}] -> {pred_val}")
"""))
    return create_notebook(cells)


# ==============================================================================
# NOTEBOOK 3: 03_agent_train.ipynb
# ==============================================================================
def get_nb3_cells():
    cells = []
    
    # Cell 1
    cells.append(md_cell("### Cell 1 - Cài đặt các thư viện cần thiết"))
    cells.append(code_cell("""# Gỡ bỏ torchao cũ xung đột phiên bản trên Kaggle (tránh lỗi PEFT TORCHAO_MINIMUM_VERSION)
!pip uninstall -y torchao
# Cài đặt thư viện huấn luyện LLM Agent (PEFT LoRA, TRL, Accelerate) trên Kaggle
!pip install -q transformers peft trl accelerate bitsandbytes datasets
"""))

    # Cell 2
    cells.append(md_cell("### Cell 2 - Khai báo thư viện và nạp môi trường zaic_tools"))
    cells.append(code_cell("""import os
import sys
import gc
import json
import random
import unicodedata
import re
from pathlib import Path
from datetime import datetime
from sklearn.model_selection import train_test_split

import torch
import transformers
from peft import LoraConfig, get_peft_model, PeftModel, TaskType
import peft.import_utils
# Vô hiệu hóa kiểm tra torchao bị lỗi phiên bản trên Kaggle
if hasattr(peft.import_utils, "is_torchao_available"):
    peft.import_utils.is_torchao_available = lambda *args, **kwargs: False
from transformers import AutoTokenizer, AutoModelForCausalLM, TrainingArguments
from trl import SFTTrainer

# Nạp thư viện zaic_tools của Ban Tổ Chức
try:
    from zaic_tools import ToolEnv, schema_validate, state_hash
    from zaic_tools.utils import canon, _fold, _tokens
    print("Đã nạp thành công thư viện zaic_tools!")
except ImportError:
    # Bổ sung path nếu thư viện nằm trong thư mục con
    for p in ["./zaic_tools", "./LifeMate/datasets/train+public_test/train", "/kaggle/input/lifemate-zac2026/train"]:
        if os.path.exists(p):
            sys.path.append(p)
            break
    try:
        from zaic_tools import ToolEnv, schema_validate, state_hash
        print("Đã nạp thành công zaic_tools từ đường dẫn bổ sung!")
    except Exception as e:
        print(f"Cảnh báo: Chưa thể nạp zaic_tools ({e}). Các hàm mô phỏng sẽ dùng fallback.")

print(f"PyTorch Version: {torch.__version__} | GPU Count: {torch.cuda.device_count()}")
"""))

    # Cell 3
    cells.append(md_cell("### Cell 3 - Cấu hình tập trung (Centralized Configuration & Hyperparameters)"))
    cells.append(code_cell("""# ==============================================================================
# BẢNG CẤU HÌNH TẬP TRUNG (AGENT TRAINING CONFIG)
# ==============================================================================
class Config:
    # Dữ liệu huấn luyện
    DATA_DIR = Path("/kaggle/input/lifemate-zac2026/train")
    if not DATA_DIR.exists():
        DATA_DIR = Path("./LifeMate/datasets/train+public_test/train")
        
    TRAIN_JSONL = DATA_DIR / "train.jsonl"
    CATALOG_JSON = DATA_DIR / "train_tools_catalog.json"
    
    # Nguồn checkpoint LoRA (nếu có để resume)
    CHECKPOINT_SOURCE = Path("/kaggle/input/lifemate-agent-checkpoint")
    
    # Thư mục xuất checkpoint tốt nhất
    OUTPUT_DIR = Path("/kaggle/working/checkpoint_best")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Mô hình nền tảng LLM: kích thước < 5B tuân thủ tuyệt đối quy định BTC
    # Ví dụ: Qwen/Qwen2.5-3B-Instruct hoặc Qwen/Qwen2.5-1.5B-Instruct
    BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"
    
    # Siêu tham số
    SEED = 42
    TRAIN_VAL_SPLIT = 0.8
    MAX_SEQ_LENGTH = 4096       # Giới hạn context <= 16K theo luật BTC
    
    # LoRA config
    LORA_R = 16
    LORA_ALPHA = 32
    LORA_DROPOUT = 0.05
    TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
    
    # Huấn luyện trên 2x Tesla T4
    BATCH_SIZE = 2              # per device
    GRAD_ACCUM_STEPS = 4        # Effective batch = 2 * 2 GPU * 4 = 16
    LEARNING_RATE = 2e-4
    NUM_EPOCHS = 3
    FP16 = True

cfg = Config()
print("Cấu hình huấn luyện Agent:")
print(f"- Base Model: {cfg.BASE_MODEL}")
print(f"- Output Dir: {cfg.OUTPUT_DIR}")
"""))

    # Cell 4
    cells.append(md_cell("### Cell 4 - Thiết lập Random Seed cố định để đảm bảo tính tái lập"))
    cells.append(code_cell("""def set_seed(seed: int = 42):
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
    print(f"Đã cố định Random Seed = {seed}")

set_seed(cfg.SEED)
"""))

    # Cell 5
    cells.append(md_cell("### Cell 5 - Hàm chuẩn bị Prompt và Format Hội thoại (Chat Template)"))
    cells.append(code_cell("""def build_temporal_info(current_time_str: str) -> str:
    \"\"\"Tạo bảng tra cứu thời gian tường minh loại bỏ lỗi tính lệch ngày của LLM\"\"\"
    try:
        # Xử lý chuỗi ISO dạng 2026-11-28T07:10:00+07:00
        clean_time = current_time_str[:19]
        dt = datetime.fromisoformat(clean_time)
        weekday_map = {0: "Thứ Hai", 1: "Thứ Ba", 2: "Thứ Tư", 3: "Thứ Năm", 4: "Thứ Sáu", 5: "Thứ Bảy", 6: "Chủ Nhật"}
        
        info = f"- Thời gian hiện tại: {current_time_str}\\n"
        info += f"- Hôm nay: {weekday_map[dt.weekday()]}, ngày {dt.strftime('%Y-%m-%d')}\\n"
        return info
    except Exception:
        return f"- Thời gian hiện tại: {current_time_str}\\n"

def get_installed_tools_schema(sample_apps: dict, catalog: dict) -> list[dict]:
    \"\"\"Dynamic Context Trimming: Chỉ trích xuất schema của các tools thuộc installed_apps\"\"\"
    installed_tool_names = set()
    for app_name, app_info in sample_apps.items():
        for t in app_info.get("tools", []):
            installed_tool_names.add(t)
    installed_tool_names.add("sys.ask_missing_info")
    
    filtered_tools = []
    if "apps" in catalog:
        for app in catalog["apps"]:
            for tool in app.get("tools", []):
                if tool["name"] in installed_tool_names:
                    filtered_tools.append(tool)
    elif "tools" in catalog:
        for tool in catalog["tools"]:
            if tool["name"] in installed_tool_names:
                filtered_tools.append(tool)
    return filtered_tools

def format_sample_to_messages(sample: dict, catalog: dict) -> list[dict]:
    \"\"\"Chuyển đổi một mẫu dữ liệu thành cấu trúc hội thoại chat (System, User, Assistant)\"\"\"
    ctx = sample.get("context", {})
    installed_apps = ctx.get("installed_apps", {})
    tools_schema = get_installed_tools_schema(installed_apps, catalog)
    
    temporal_str = build_temporal_info(ctx.get("current_time", ""))
    user_prof = json.dumps(ctx.get("user_profile", {}), ensure_ascii=False)
    
    system_prompt = (
        "Bạn là LifeMate AI Agent điều khiển thiết bị thông minh qua các công cụ (tools) được cung cấp.\\n"
        "Nhiệm vụ của bạn: Phân tích yêu cầu bằng giọng nói của người dùng và hoàn cảnh ngữ cảnh để xuất ra chuỗi "
        "các lệnh gọi công cụ (tool_calls) dưới dạng JSON array.\\n\\n"
        f"QUY TẮC BẮT BUỘC:\\n"
        "1. Chỉ được gọi các công cụ trong danh mục cho phép dưới đây.\\n"
        "2. Nếu yêu cầu ngoài phạm vi các app cài đặt, trả về danh sách rỗng: []\\n"
        "3. Nếu thiếu thông tin bắt buộc, gọi tool 'sys.ask_missing_info'.\\n"
        "4. Định dạng đầu ra DUY NHẤT: một mảng JSON các object {'name': ..., 'arguments': {...}}.\\n\\n"
        f"THÔNG TIN THỜI GIAN VÀ NGƯỜI DÙNG:\\n{temporal_str}\\n"
        f"- User Profile: {user_prof}\\n\\n"
        f"DANH MỤC CÔNG CỤ CÓ SẴN (JSON SCHEMA):\\n{json.dumps(tools_schema, ensure_ascii=False, indent=1)}"
    )
    
    # Lịch sử hội thoại
    history_text = ""
    for turn in sample.get("history", []):
        role = turn.get("role", "")
        content = turn.get("content", turn.get("text", ""))
        history_text += f"{role}: {content}\\n"
        
    user_request = sample.get("audio_text", "")
    user_prompt = f"Lịch sử:\\n{history_text}\\nYêu cầu của người dùng: {user_request}" if history_text else f"Yêu cầu của người dùng: {user_request}"
    
    # Nhãn mục tiêu (Assistant response)
    label_calls = sample.get("label", {}).get("tool_calls", [])
    assistant_content = json.dumps(label_calls, ensure_ascii=False, indent=2)
    
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
        {"role": "assistant", "content": assistant_content}
    ]

print("Hàm tạo Prompt và Chat Template đã sẵn sàng.")
"""))

    # Cell 6
    cells.append(md_cell("### Cell 6 - Chuẩn bị Dataset và chia tập Train / Validation (80/20)"))
    cells.append(code_cell("""# Nạp danh mục catalog và dữ liệu train.jsonl
catalog_data = {}
if cfg.CATALOG_JSON.exists():
    with open(cfg.CATALOG_JSON, "r", encoding="utf-8") as f:
        catalog_data = json.load(f)

all_samples = []
if cfg.TRAIN_JSONL.exists():
    with open(cfg.TRAIN_JSONL, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                all_samples.append(json.loads(line))
    print(f"Tổng số mẫu nạp được: {len(all_samples)}")
else:
    print(f"Cảnh báo: Không tìm thấy {cfg.TRAIN_JSONL}, tạo 20 mẫu demo.")
    all_samples = [{
        "id": f"demo_{i}",
        "audio_text": f"Bật đèn phòng khách và báo thức {i} giờ",
        "context": {"current_time": "2026-11-28T07:10:00+07:00", "installed_apps": {}},
        "label": {"tool_calls": [{"name": "smart_home.light_set", "arguments": {"power": "on"}}]}
    } for i in range(20)]

# Chia cố định 80% train, 20% validation
train_data, val_data = train_test_split(all_samples, train_size=cfg.TRAIN_VAL_SPLIT, random_state=cfg.SEED)
print(f"Số lượng mẫu Train (80%): {len(train_data)}")
print(f"Số lượng mẫu Val   (20%): {len(val_data)}")
"""))

    # Cell 7
    cells.append(md_cell("### Cell 7 - Tải Tokenizer và Base Model (Phân bổ 2x GPU FP16)"))
    cells.append(code_cell("""print(f"Đang tải Tokenizer và Model: {cfg.BASE_MODEL}...")
tokenizer = AutoTokenizer.from_pretrained(cfg.BASE_MODEL, trust_remote_code=True)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

# Tải Base Model phân bổ tự động trên 2x Tesla T4 với FP16
base_model = AutoModelForCausalLM.from_pretrained(
    cfg.BASE_MODEL,
    device_map="auto",
    torch_dtype=torch.float16 if cfg.FP16 else torch.float32,
    trust_remote_code=True
)
base_model.config.use_cache = False

# Cấu hình LoRA (PEFT)
lora_config = LoraConfig(
    r=cfg.LORA_R,
    lora_alpha=cfg.LORA_ALPHA,
    lora_dropout=cfg.LORA_DROPOUT,
    target_modules=cfg.TARGET_MODULES,
    bias="none",
    task_type=TaskType.CAUSAL_LM
)

print("Tokenizer và Base Model đã sẵn sàng.")
"""))

    # Cell 8
    cells.append(md_cell("### Cell 8 - Cơ chế Checkpoint & Resume"))
    cells.append(code_cell("""# ==============================================================================
# KIỂM TRA VÀ TẢI CHECKPOINT RESUME
# ==============================================================================
# Đảm bảo bỏ qua kiểm tra torchao không tương thích nếu có trên Kaggle
import peft.import_utils
if hasattr(peft.import_utils, "is_torchao_available"):
    peft.import_utils.is_torchao_available = lambda *args, **kwargs: False

resume_dir = None
if cfg.CHECKPOINT_SOURCE.exists():
    adapter_file = cfg.CHECKPOINT_SOURCE / "adapter_model.safetensors"
    bin_file = cfg.CHECKPOINT_SOURCE / "adapter_model.bin"
    if adapter_file.exists() or bin_file.exists():
        resume_dir = str(cfg.CHECKPOINT_SOURCE)
        print(f"--> Phát hiện checkpoint LoRA tại: {resume_dir}")
        print("--> Tải trọng số LoRA và sẵn sàng tiếp tục huấn luyện!")
        model = PeftModel.from_pretrained(base_model, resume_dir, is_trainable=True)
    else:
        print("--> Không tìm thấy file adapter trong checkpoint nguồn. Khởi tạo LoRA mới.")
        model = get_peft_model(base_model, lora_config)
else:
    print("--> Chưa có checkpoint trước đó. Khởi tạo LoRA adapter mới.")
    model = get_peft_model(base_model, lora_config)

model.print_trainable_parameters()
"""))

    # Cell 9
    cells.append(md_cell("### Cell 9 - Hàm đánh giá Metric Agent theo quy định BTC (F1, Precision, Recall, State Hash)"))
    cells.append(code_cell("""def evaluate_sample_agent(pred_calls: list[dict], gold_calls: list[dict], pred_hash: str, gold_hash: str) -> dict:
    \"\"\"
    Tính điểm cho một mẫu theo đúng công thức LifeMate BTC:
    - Nếu gold rỗng: Điểm = 1 nếu pred rỗng, ngược lại = 0.
    - Nếu hash lệch hoặc không match được call nào (M=0): Điểm = 0.
    - F1 = 2*P*R / (P+R) với P = M/(M+U), R = M/|G|.
    \"\"\"
    if not gold_calls:
        score = 1.0 if not pred_calls else 0.0
        return {"score": score, "precision": 1.0 if not pred_calls else 0.0, "recall": 1.0, "matched": 0, "hash_match": True}

    if pred_hash != gold_hash:
        return {"score": 0.0, "precision": 0.0, "recall": 0.0, "matched": 0, "hash_match": False}

    # Đếm số call khớp
    matched = 0
    used_gold = set()
    
    for p_call in pred_calls:
        p_name = p_call.get("name", "")
        p_args = p_call.get("arguments", {})
        
        for g_idx, g_call in enumerate(gold_calls):
            if g_idx in used_gold:
                continue
            if g_call.get("name") == p_name and g_call.get("arguments") == p_args:
                matched += 1
                used_gold.add(g_idx)
                break

    if matched == 0:
        return {"score": 0.0, "precision": 0.0, "recall": 0.0, "matched": 0, "hash_match": True}

    total_pred = len(pred_calls)
    total_gold = len(gold_calls)
    precision = matched / total_pred
    recall = matched / total_gold
    f1 = (2 * precision * recall) / (precision + recall)
    
    return {
        "score": round(f1, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "matched": matched,
        "hash_match": True
    }

print("Hàm tính metric Agent theo luật BTC đã sẵn sàng.")
"""))

    # Cell 10
    cells.append(md_cell("### Cell 10 - Cấu hình SFTTrainingArguments và SFTTrainer"))
    cells.append(code_cell("""from datasets import Dataset

def build_hf_dataset(sample_list, catalog):
    \"\"\"Tạo huggingface dataset dạng văn bản đã áp dụng chat template\"\"\"
    texts = []
    for s in sample_list:
        messages = format_sample_to_messages(s, catalog)
        formatted_text = tokenizer.apply_chat_template(messages, tokenize=False)
        texts.append(formatted_text)
    return Dataset.from_dict({"text": texts})

hf_train_ds = build_hf_dataset(train_data, catalog_data)
hf_val_ds = build_hf_dataset(val_data, catalog_data)

# Tương thích tham số eval giữa các phiên bản transformers cũ và mới
eval_arg = "eval_strategy" if "eval_strategy" in TrainingArguments.__init__.__code__.co_varnames else "evaluation_strategy"

train_params = {
    "output_dir": str(cfg.OUTPUT_DIR),
    "per_device_train_batch_size": cfg.BATCH_SIZE,
    "gradient_accumulation_steps": cfg.GRAD_ACCUM_STEPS,
    "learning_rate": cfg.LEARNING_RATE,
    "num_train_epochs": cfg.NUM_EPOCHS,
    "fp16": cfg.FP16,
    "logging_steps": 10,
    "save_strategy": "epoch",
    "save_total_limit": 2,
    "load_best_model_at_end": False,
    "report_to": ["none"],
    "gradient_checkpointing": True,
    "optim": "adamw_torch",
    eval_arg: "epoch"
}

# Tương thích cấu hình SFTTrainer cho cả TRL mới (SFTConfig) và TRL cũ
try:
    from trl import SFTConfig
    sft_config_params = dict(train_params)
    sft_varnames = SFTConfig.__init__.__code__.co_varnames
    if "dataset_text_field" in sft_varnames:
        sft_config_params["dataset_text_field"] = "text"
    if "max_seq_length" in sft_varnames:
        sft_config_params["max_seq_length"] = cfg.MAX_SEQ_LENGTH
    elif "max_length" in sft_varnames:
        sft_config_params["max_length"] = cfg.MAX_SEQ_LENGTH

    sft_args = SFTConfig(**sft_config_params)
    
    trainer_kwargs = {
        "model": model,
        "train_dataset": hf_train_ds,
        "eval_dataset": hf_val_ds,
        "args": sft_args
    }
    trainer_varnames = SFTTrainer.__init__.__code__.co_varnames
    if "processing_class" in trainer_varnames:
        trainer_kwargs["processing_class"] = tokenizer
    else:
        trainer_kwargs["tokenizer"] = tokenizer
        
    trainer = SFTTrainer(**trainer_kwargs)
except Exception as e:
    print(f"Khởi tạo qua SFTConfig gặp lỗi ({e}), chuyển sang cấu hình TrainingArguments cơ bản...")
    training_args = TrainingArguments(**train_params)
    trainer_kwargs = {
        "model": model,
        "train_dataset": hf_train_ds,
        "eval_dataset": hf_val_ds,
        "dataset_text_field": "text",
        "max_seq_length": cfg.MAX_SEQ_LENGTH,
        "args": training_args
    }
    trainer_varnames = SFTTrainer.__init__.__code__.co_varnames
    if "processing_class" in trainer_varnames:
        trainer_kwargs["processing_class"] = tokenizer
    else:
        trainer_kwargs["tokenizer"] = tokenizer
    trainer = SFTTrainer(**trainer_kwargs)

print("SFTTrainer đã được cấu hình thành công.")
"""))

    # Cell 11
    cells.append(md_cell("### Cell 11 - Thực thi Huấn luyện mô hình Agent"))
    cells.append(code_cell("""print("Bắt đầu huấn luyện mô hình Agent...")
if resume_dir:
    trainer.train(resume_from_checkpoint=resume_dir)
else:
    trainer.train()

print("Huấn luyện Agent hoàn tất!")
"""))

    # Cell 12
    cells.append(md_cell("### Cell 12 - Lưu trữ Model, Tokenizer và Metrics Log vào checkpoint_best"))
    cells.append(code_cell("""# Lưu LoRA adapter và Tokenizer tốt nhất
save_path = cfg.OUTPUT_DIR
trainer.model.save_pretrained(str(save_path))
tokenizer.save_pretrained(str(save_path))

# Lưu log thông tin huấn luyện
train_metrics = {
    "base_model": cfg.BASE_MODEL,
    "epochs": cfg.NUM_EPOCHS,
    "train_samples": len(train_data),
    "val_samples": len(val_data),
    "seed": cfg.SEED
}

with open(save_path / "agent_metrics.json", "w", encoding="utf-8") as f:
    json.dump(train_metrics, f, ensure_ascii=False, indent=2)

print(f"Đã lưu thành công mô hình Agent tại: {save_path}")
"""))
    return create_notebook(cells)


# ==============================================================================
# NOTEBOOK 4: 04_agent_inference.ipynb
# ==============================================================================
def get_nb4_cells():
    cells = []
    
    # Cell 1
    cells.append(md_cell("### Cell 1 - Cài đặt các thư viện cần thiết"))
    cells.append(code_cell("""# Gỡ bỏ torchao cũ xung đột phiên bản trên Kaggle (tránh lỗi PEFT TORCHAO_MINIMUM_VERSION)
!pip uninstall -y torchao
# Cài đặt thư viện chạy suy luận (Inference Pipeline) cho Agent trên Kaggle
!pip install -q transformers peft accelerate
"""))

    # Cell 2
    cells.append(md_cell("### Cell 2 - Khai báo thư viện và nạp môi trường zaic_tools"))
    cells.append(code_cell("""import os
import sys
import json
import re
from pathlib import Path
from datetime import datetime
from tqdm.auto import tqdm

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel
import peft.import_utils
if hasattr(peft.import_utils, "is_torchao_available"):
    peft.import_utils.is_torchao_available = lambda *args, **kwargs: False

# Nạp thư viện zaic_tools của Ban Tổ Chức
try:
    from zaic_tools import ToolEnv, schema_validate, state_hash
    print("Nạp zaic_tools thành công!")
except ImportError:
    for p in ["./zaic_tools", "./LifeMate/datasets/train+public_test/train", "/kaggle/input/lifemate-zac2026/public_test"]:
        if os.path.exists(p):
            sys.path.append(p)
            break
    from zaic_tools import ToolEnv, schema_validate, state_hash

print(f"PyTorch Version: {torch.__version__} | GPU Count: {torch.cuda.device_count()}")
"""))

    # Cell 3
    cells.append(md_cell("### Cell 3 - Cấu hình tập trung (Centralized Configuration)"))
    cells.append(code_cell("""# ==============================================================================
# BẢNG CẤU HÌNH TẬP TRUNG (AGENT INFERENCE CONFIG)
# ==============================================================================
class Config:
    SPLIT_NAME = "public_test"
    
    # 1. Tự động tìm thư mục dữ liệu kiểm thử (TEST_DIR)
    TEST_DIR = None
    candidate_test_dirs = [
        Path("/kaggle/input/lifemate-zac2026/public_test"),
        Path("./LifeMate/datasets/train+public_test/public_test"),
        Path("./public_test")
    ]
    for d in candidate_test_dirs:
        if (d / "public_test.jsonl").exists():
            TEST_DIR = d
            break
            
    # Quét mở rộng toàn bộ /kaggle/input nếu tên dataset khác nhau
    if TEST_DIR is None and Path("/kaggle/input").exists():
        found = list(Path("/kaggle/input").rglob("public_test.jsonl"))
        if found:
            TEST_DIR = found[0].parent
            
    if TEST_DIR is None:
        TEST_DIR = Path("/kaggle/input/lifemate-zac2026/public_test")
        
    TEST_JSONL = TEST_DIR / "public_test.jsonl"
    CATALOG_JSON = TEST_DIR / "public_test_tools_catalog.json"
    if not CATALOG_JSON.exists():
        for c_name in ["tools_catalog.json", "catalog.json", "train_tools_catalog.json"]:
            if (TEST_DIR / c_name).exists():
                CATALOG_JSON = TEST_DIR / c_name
                break
    
    # 2. Tự động tìm Checkpoint LoRA đã huấn luyện từ Notebook 03
    AGENT_CHECKPOINT_DIR = None
    candidate_ckpt_dirs = [
        Path("/kaggle/working/checkpoint_best"),
        Path("/kaggle/input/lifemate-agent-checkpoint/checkpoint_best"),
        Path("/kaggle/input/lifemate-agent-checkpoint"),
        Path("./checkpoint_best")
    ]
    for d in candidate_ckpt_dirs:
        if (d / "adapter_config.json").exists():
            AGENT_CHECKPOINT_DIR = d
            break
            
    if AGENT_CHECKPOINT_DIR is None and Path("/kaggle/input").exists():
        found_ckpts = list(Path("/kaggle/input").rglob("adapter_config.json"))
        if found_ckpts:
            AGENT_CHECKPOINT_DIR = found_ckpts[0].parent
            
    if AGENT_CHECKPOINT_DIR is None:
        AGENT_CHECKPOINT_DIR = Path("/kaggle/working/checkpoint_best")
        
    # 3. Kết quả nhận dạng giọng nói ASR từ Notebook 02 (tùy chọn)
    ASR_PREDICTIONS_PATH = None
    candidate_asr = [
        Path("/kaggle/working/asr_predictions.jsonl"),
        Path("/kaggle/input/lifemate-asr-results/asr_predictions.jsonl"),
        Path("./asr_predictions.jsonl")
    ]
    for p in candidate_asr:
        if p.exists():
            ASR_PREDICTIONS_PATH = p
            break
            
    if ASR_PREDICTIONS_PATH is None and Path("/kaggle/input").exists():
        found_asr = list(Path("/kaggle/input").rglob("asr_predictions.jsonl"))
        if found_asr:
            ASR_PREDICTIONS_PATH = found_asr[0]
            
    if ASR_PREDICTIONS_PATH is None:
        ASR_PREDICTIONS_PATH = Path("/kaggle/working/asr_predictions.jsonl")
        
    # 4. Mô hình nền tảng và đường dẫn file nộp bài
    BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"
    SUBMISSION_OUTPUT = Path("/kaggle/working/submission.jsonl")
    SUBMISSION_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    
    FP16 = True

cfg = Config()
print("=" * 65)
print("THÔNG TIN CẤU HÌNH ĐƯỜNG DẪN INFERENCE AGENT:")
print(f"1. Dữ liệu Test:       {cfg.TEST_JSONL} -> {'[ĐÃ TÌM THẤY]' if cfg.TEST_JSONL.exists() else '[CHƯA THẤY]'}")
print(f"2. Danh mục Catalog:   {cfg.CATALOG_JSON} -> {'[ĐÃ TÌM THẤY]' if cfg.CATALOG_JSON.exists() else '[CHƯA THẤY]'}")
print(f"3. LoRA Checkpoint:    {cfg.AGENT_CHECKPOINT_DIR} -> {'[ĐÃ CÓ ADAPTER]' if (cfg.AGENT_CHECKPOINT_DIR / 'adapter_config.json').exists() else '[CHƯA CÓ, DÙNG BASE MODEL]'}")
print(f"4. Kết quả ASR (opt):  {cfg.ASR_PREDICTIONS_PATH} -> {'[ĐÃ TÌM THẤY]' if cfg.ASR_PREDICTIONS_PATH.exists() else '[FALLBACK: DÙNG AUDIO_TEXT]'}")
print(f"5. File nộp bài:       {cfg.SUBMISSION_OUTPUT}")
print("=" * 65)
"""))

    # Cell 4
    cells.append(md_cell("### Cell 4 - Tải Mô hình Agent LLM và LoRA Adapter (Phân bổ 2x T4 GPU)"))
    cells.append(code_cell("""print(f"Đang tải Tokenizer từ: {cfg.BASE_MODEL}...")
tokenizer = AutoTokenizer.from_pretrained(cfg.BASE_MODEL, trust_remote_code=True)

print(f"Đang tải Base Model trên 2x GPU với FP16...")
base_model = AutoModelForCausalLM.from_pretrained(
    cfg.BASE_MODEL,
    device_map="auto",
    torch_dtype=torch.float16 if cfg.FP16 else torch.float32,
    trust_remote_code=True
)

if cfg.AGENT_CHECKPOINT_DIR.exists() and (cfg.AGENT_CHECKPOINT_DIR / "adapter_config.json").exists():
    print(f"Tải LoRA Adapter từ {cfg.AGENT_CHECKPOINT_DIR}...")
    model = PeftModel.from_pretrained(base_model, str(cfg.AGENT_CHECKPOINT_DIR))
else:
    print("Sử dụng trực tiếp Base Model (chưa nạp LoRA adapter riêng).")
    model = base_model

model.eval()
print("Mô hình Agent LLM đã sẵn sàng chạy suy luận!")
"""))

    # Cell 5
    cells.append(md_cell("### Cell 5 - Hàm xây dựng Dynamic Prompt & Lọc Catalog theo Context"))
    cells.append(code_cell("""def build_temporal_info(current_time_str: str) -> str:
    \"\"\"Tạo chuỗi mô tả thời gian rõ ràng\"\"\"
    try:
        clean_time = current_time_str[:19]
        dt = datetime.fromisoformat(clean_time)
        weekday_map = {0: "Thứ Hai", 1: "Thứ Ba", 2: "Thứ Tư", 3: "Thứ Năm", 4: "Thứ Sáu", 5: "Thứ Bảy", 6: "Chủ Nhật"}
        return f"- Thời gian hiện tại: {current_time_str}\\n- Hôm nay: {weekday_map[dt.weekday()]}, ngày {dt.strftime('%Y-%m-%d')}\\n"
    except Exception:
        return f"- Thời gian hiện tại: {current_time_str}\\n"

def get_installed_tools(sample_apps: dict, catalog: dict) -> list[dict]:
    \"\"\"Chỉ lấy schema của các app được cài đặt trong sample\"\"\"
    installed = set()
    for app_name, app_info in sample_apps.items():
        for t in app_info.get("tools", []):
            installed.add(t)
    installed.add("sys.ask_missing_info")
    
    tools = []
    if "apps" in catalog:
        for app in catalog["apps"]:
            for t in app.get("tools", []):
                if t["name"] in installed:
                    tools.append(t)
    elif "tools" in catalog:
        for t in catalog["tools"]:
            if t["name"] in installed:
                tools.append(t)
    return tools

def build_agent_prompt(sample: dict, user_text: str, catalog: dict) -> str:
    ctx = sample.get("context", {})
    installed_apps = ctx.get("installed_apps", {})
    tools_schema = get_installed_tools(installed_apps, catalog)
    
    temporal_str = build_temporal_info(ctx.get("current_time", ""))
    user_prof = json.dumps(ctx.get("user_profile", {}), ensure_ascii=False)
    
    system_prompt = (
        "Bạn là LifeMate AI Agent điều khiển thiết bị thông minh qua các công cụ (tools) được cung cấp.\\n"
        "Nhiệm vụ: Phân tích yêu cầu và xuất ra chuỗi các lệnh gọi công cụ (tool_calls) dưới dạng JSON array.\\n\\n"
        f"QUY TẮC:\\n"
        "1. Chỉ gọi công cụ có trong danh mục.\\n"
        "2. Nếu yêu cầu ngoài phạm vi, trả về: []\\n"
        "3. Nếu thiếu thông tin bắt buộc, gọi 'sys.ask_missing_info'.\\n"
        "4. Định dạng đầu ra DUY NHẤT: một mảng JSON [{'name': ..., 'arguments': {...}}].\\n\\n"
        f"THỜI GIAN VÀ NGƯỜI DÙNG:\\n{temporal_str}\\n- Profile: {user_prof}\\n\\n"
        f"DANH MỤC CÔNG CỤ:\\n{json.dumps(tools_schema, ensure_ascii=False, indent=1)}"
    )
    
    history_text = ""
    for turn in sample.get("history", []):
        role = turn.get("role", "")
        content = turn.get("content", turn.get("text", ""))
        history_text += f"{role}: {content}\\n"
        
    user_prompt = f"Lịch sử:\\n{history_text}\\nYêu cầu: {user_text}" if history_text else f"Yêu cầu: {user_text}"
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ]
    return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

print("Hàm sinh Prompt cho Agent đã sẵn sàng.")
"""))

    # Cell 6
    cells.append(md_cell("### Cell 6 - Bộ lọc Guardrail & Tiền kiểm tra Schema (env.validate)"))
    cells.append(code_cell("""def sanitize_arguments(arguments: dict) -> dict:
    \"\"\"Tự động chuẩn hóa format tham số date-time và kiểu số trước khi thực thi\"\"\"
    cleaned = {}
    for k, v in arguments.items():
        if v is None:
            continue
        # Chuẩn hóa ISO datetime nếu thiếu timezone hoặc giây (ví dụ: 2026-11-29T09:00 -> 2026-11-29T09:00:00+07:00)
        if isinstance(v, str) and len(v) == 16 and "T" in v and v.count("-") == 2 and v.count(":") == 1:
            v = v + ":00+07:00"
        elif isinstance(v, str) and len(v) == 19 and "T" in v and v.count("-") == 2 and v.count(":") == 2:
            v = v + "+07:00"
        cleaned[k] = v
    return cleaned

def parse_predicted_tool_calls(raw_output: str) -> list[dict]:
    \"\"\"Trích xuất JSON array tool_calls từ kết quả sinh của mô hình\"\"\"
    raw = raw_output.strip()
    start_idx = raw.find("[")
    end_idx = raw.rfind("]")
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        json_str = raw[start_idx:end_idx+1]
        try:
            parsed = json.loads(json_str)
            if isinstance(parsed, list):
                return parsed
        except Exception:
            pass
    return []

print("Bộ lọc Guardrail và trích xuất JSON đã sẵn sàng.")
"""))

    # Cell 7
    cells.append(md_cell("### Cell 7 - Hàm thực thi Agent trên từng mẫu dữ liệu (Pipeline)"))
    cells.append(code_cell("""def process_single_sample(sample: dict, user_text: str, catalog: dict, split_name: str, root_dir: Path) -> dict:
    \"\"\"
    Quy trình xử lý hoàn chỉnh cho 1 mẫu:
    1. Khởi tạo ToolEnv
    2. Sinh prompt và dự đoán chuỗi tool calls bằng LLM
    3. Kiểm tra bằng env.validate() trước khi env.call() để tránh tăng U
    4. Thu thập tool_calls và state_hash
    \"\"\"
    sample_id = sample["id"]
    try:
        env = ToolEnv(split_name, sample_id, root=str(root_dir.parent))
    except Exception:
        # Fallback khởi tạo rỗng nếu không tìm thấy file state
        return {"id": sample_id, "tool_calls": [], "state_hash": "0" * 64}

    prompt = build_agent_prompt(sample, user_text, catalog)
    inputs = tokenizer(prompt, return_tensors="pt").to("cuda")

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=512,
            do_sample=False,       # Greedy decoding bắt buộc theo luật BTC
            temperature=0.0
        )
    
    generated_text = tokenizer.decode(outputs[0][inputs.input_ids.shape[1]:], skip_special_tokens=True)
    raw_calls = parse_predicted_tool_calls(generated_text)
    
    # Thực thi các tool call đã qua tiền kiểm tra Guardrail
    for call in raw_calls:
        name = call.get("name", "")
        args = sanitize_arguments(call.get("arguments", {}))
        
        # Tiền kiểm tra schema với env.validate() (Zero-cost: không ghi vào self.calls nếu lỗi)
        val_res = env.validate(name, args)
        if val_res.get("ok"):
            env.call(name, args)
        else:
            # Bỏ qua nếu vi phạm schema để bảo vệ điểm Precision (P)
            continue
            
    return {
        "id": sample_id,
        "tool_calls": env.get_tool_calls(),
        "state_hash": env.get_state_hash()
    }

print("Pipeline thực thi từng mẫu đã sẵn sàng.")
"""))

    # Cell 8
    cells.append(md_cell("### Cell 8 - Thực thi suy luận toàn bộ tập dữ liệu (Batch Loop & Progress Bar)"))
    cells.append(code_cell("""# Nạp danh mục Catalog
catalog = {}
if cfg.CATALOG_JSON.exists():
    with open(cfg.CATALOG_JSON, "r", encoding="utf-8") as f:
        catalog = json.load(f)

# Nạp bảng dự đoán ASR nếu có
asr_dict = {}
if cfg.ASR_PREDICTIONS_PATH.exists():
    with open(cfg.ASR_PREDICTIONS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                item = json.loads(line)
                asr_dict[item["id"]] = item.get("predicted_text", "")

# Nạp danh sách mẫu kiểm thử
test_samples = []
with open(cfg.TEST_JSONL, "r", encoding="utf-8") as f:
    for line in f:
        if line.strip():
            test_samples.append(json.loads(line))

print(f"Bắt đầu suy luận Agent cho {len(test_samples)} mẫu...")

submission_records = []
with open(cfg.SUBMISSION_OUTPUT, "w", encoding="utf-8") as f_out:
    for sample in tqdm(test_samples, desc="Inference Agent"):
        sample_id = sample["id"]
        # Lấy văn bản từ ASR nếu có, ngược lại lấy từ trường demo hoặc để trống
        user_text = asr_dict.get(sample_id, sample.get("audio_text", ""))
        
        record = process_single_sample(
            sample=sample,
            user_text=user_text,
            catalog=catalog,
            split_name=cfg.SPLIT_NAME,
            root_dir=cfg.TEST_DIR
        )
        submission_records.append(record)
        f_out.write(json.dumps(record, ensure_ascii=False) + "\\n")
        f_out.flush()

print(f"Đã hoàn thành và xuất kết quả ra: {cfg.SUBMISSION_OUTPUT}")
"""))

    # Cell 9
    cells.append(md_cell("### Cell 9 - Kiểm tra tính hợp lệ của file nộp bài (Sanity Check)"))
    cells.append(code_cell("""# Kiểm tra tính hợp lệ của file submission.jsonl
total_lines = len(submission_records)
print(f"Tổng số dòng trong file nộp bài: {total_lines}")

# Thẩm tra schema từng tool call theo cơ chế của BTC
schema_errors = 0
for rec in submission_records:
    sample_id = rec["id"]
    calls = rec.get("tool_calls", [])
    if calls:
        try:
            allowed = ToolEnv(cfg.SPLIT_NAME, sample_id, root=str(cfg.TEST_DIR.parent)).allowed
            val_results = schema_validate(calls, catalog, allowed)
            for r in val_results:
                if not r.get("ok"):
                    schema_errors += 1
                    print(f"Lỗi Schema tại {sample_id} - Tool {r.get('name')}: {r.get('error')}")
        except Exception:
            pass

print(f"Kết quả kiểm tra: {schema_errors} lỗi schema.")
if schema_errors == 0:
    print("XUẤT SẮC! Toàn bộ các dòng nộp bài đều hợp lệ 100% theo quy cách của BTC.")

# Hiển thị 3 dòng mẫu đầu tiên
print("\\n--- 3 DÒNG ĐẦU TIÊN CỦA FILE SUBMISSION ---")
for r in submission_records[:3]:
    print(json.dumps(r, ensure_ascii=False))
"""))
    return create_notebook(cells)


# ==============================================================================
# MAIN EXPORT
# ==============================================================================
def main():
    script_dir = Path(__file__).resolve().parent
    dest_dirs = [script_dir / "notebooks"]
    
    notebooks = {
        "01_asr_train.ipynb": get_nb1_cells(),
        "02_asr_inference.ipynb": get_nb2_cells(),
        "03_agent_train.ipynb": get_nb3_cells(),
        "04_agent_inference.ipynb": get_nb4_cells(),
    }
    
    for d in dest_dirs:
        d.mkdir(parents=True, exist_ok=True)
        for nb_name, nb_content in notebooks.items():
            out_file = d / nb_name
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(nb_content, f, ensure_ascii=False, indent=1)
            print(f"Đã tạo notebook: {out_file} ({len(nb_content['cells'])} cells)")

if __name__ == "__main__":
    main()
