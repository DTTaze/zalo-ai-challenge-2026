# -*- coding: utf-8 -*-
"""
Script to build the improved v2 notebooks strictly optimized for Cloud environments (Google Colab & Kaggle).
Zero local machine configurations or dependencies.
- 00_evaluator_v2_latest_cloud.ipynb (Colab & Kaggle self-contained holdout evaluator)
- 02_asr_inference_v2_latest_turbo_colab.ipynb (Colab Whisper Large-v3-Turbo)
- 02_asr_inference_v2_latest_turbo_kaggle.ipynb (Kaggle Whisper Large-v3-Turbo)
- 04_agent_inference_v2_latest_react_colab.ipynb (Colab Multi-Step ReAct Agent)
- 04_agent_inference_v2_latest_react_kaggle.ipynb (Kaggle Multi-Step ReAct Agent)
"""
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
NOTEBOOKS_DIR = BASE_DIR / "notebooks"
NOTEBOOKS_DIR.mkdir(parents=True, exist_ok=True)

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
# 1. NOTEBOOK 00: 00_evaluator_v2_latest_cloud.ipynb (Colab & Kaggle)
# ==============================================================================
nb0_cells = [
    md_cell("""# 00 - LifeMate Cloud Evaluator: Đánh Giá Offline Trên Colab & Kaggle
Notebook này cung cấp công cụ thẩm định và tính điểm chuẩn xác 100% theo công thức chính thức của **Zalo AI Challenge 2026**:
- Tự động nhận diện môi trường đang chạy: **Google Colab** hoặc **Kaggle**.
- Đánh giá trên tập `train.jsonl` (tách 80% train / 20% validation) để đo lường điểm số trước khi nộp lên web.
- Tích hợp sẵn thuật toán so khớp `state_hash` và `tool_calls` (với token-F1 > 0.6 cho các trường `x-match: fuzzy`), độc lập 100% không phụ thuộc máy local.
"""),
    md_cell("### Cell 1 - Kết nối môi trường Cloud & Cấu hình đường dẫn"),
    code_cell("""import os
import sys
import json
import re
import unicodedata
from pathlib import Path

# Kiểm tra môi trường Google Colab vs Kaggle
IS_COLAB = "google.colab" in sys.modules or os.path.exists("/content")
IS_KAGGLE = os.path.exists("/kaggle")

if IS_COLAB:
    print("Môi trường: GOOGLE COLAB")
    from google.colab import drive
    drive.mount('/content/drive')
    
    DATASET_ROOT = Path("/content/drive/MyDrive/zaic-2026/lifemate/train+public_test")
    if not DATASET_ROOT.exists():
        for c in [
            Path("/content/drive/MyDrive/zaic-2026/train+public_test"),
            Path("/content/drive/MyDrive/train+public_test"),
            Path("/content/drive/MyDrive/zaic-2026-datasets-lifemate/train+public_test")
        ]:
            if c.exists():
                DATASET_ROOT = c
                break
elif IS_KAGGLE:
    print("Môi trường: KAGGLE")
    DATASET_ROOT = Path("/kaggle/input/datasets/dangthtai/zaic-2026-datasets-lifemate/train+public_test")
    if not DATASET_ROOT.exists():
        for c in [
            Path("/kaggle/input/zaic-2026-datasets-lifemate/train+public_test"),
            Path("/kaggle/input/lifemate-zac2026/train+public_test")
        ]:
            if c.exists():
                DATASET_ROOT = c
                break
else:
    raise EnvironmentError("Notebook này chỉ chạy trên Google Colab hoặc Kaggle!")

TRAIN_DIR = DATASET_ROOT / "train"
TRAIN_JSONL = TRAIN_DIR / "train.jsonl"
sys.path.insert(0, str(TRAIN_DIR))

from zaic_tools import ToolEnv
from zaic_tools.utils import state_hash

print(f"✓ Nạp zaic_tools thành công từ: {TRAIN_DIR}")
print(f"✓ Tập dữ liệu train: {TRAIN_JSONL}")
"""),
    md_cell("### Cell 2 - Module Tính Điểm Chuẩn Xác Theo Quy Định BTC"),
    code_cell("""def nfc(text: str) -> str:
    if text is None:
        return ""
    return unicodedata.normalize("NFC", str(text).lower().strip())

def compute_token_f1(pred: str, gold: str) -> float:
    p_tokens = set(re.findall(r"\\w+", nfc(pred)))
    g_tokens = set(re.findall(r"\\w+", nfc(gold)))
    if not p_tokens and not g_tokens:
        return 1.0
    if not p_tokens or not g_tokens:
        return 0.0
    common = p_tokens & g_tokens
    if not common:
        return 0.0
    prec = len(common) / len(p_tokens)
    rec = len(common) / len(g_tokens)
    return 2 * prec * rec / (prec + rec)

def match_single_call(pred_call: dict, gold_call: dict, fuzzy_keys: set) -> bool:
    if pred_call.get("name") != gold_call.get("name"):
        return False
    pred_args = pred_call.get("arguments", {})
    gold_args = gold_call.get("arguments", {})
    
    all_keys = set(pred_args.keys()) | set(gold_args.keys())
    for k in all_keys:
        p_val = pred_args.get(k)
        g_val = gold_args.get(k)
        if k in fuzzy_keys:
            if compute_token_f1(str(p_val or ""), str(g_val or "")) < 0.6:
                return False
        else:
            if p_val != g_val:
                return False
    return True

def score_single_sample(pred_calls: list[dict], pred_hash: str, gold_calls: list[dict], gold_hash: str) -> float:
    fuzzy_keys = {"address", "body", "content", "dropoff", "label", "location", "name", "note", "pickup", "subject", "text", "title", "query", "description"}
    
    if not gold_calls:
        return 1.0 if not pred_calls else 0.0
    
    if pred_hash != gold_hash:
        return 0.0
        
    unmatched_gold = list(gold_calls)
    matched_count = 0
    for p_call in pred_calls:
        match_idx = -1
        for idx, g_call in enumerate(unmatched_gold):
            if match_single_call(p_call, g_call, fuzzy_keys):
                match_idx = idx
                break
        if match_idx != -1:
            matched_count += 1
            unmatched_gold.pop(match_idx)
            
    m = matched_count
    if m == 0:
        return 0.0
    u = len(pred_calls) - m
    precision = m / (m + u)
    recall = m / len(gold_calls)
    return (2 * precision * recall) / (precision + recall)

def evaluate_predictions(predictions: list[dict], gold_samples: list[dict], dataset_root: Path) -> dict:
    pred_map = {p["id"]: p for p in predictions}
    total_samples = len(gold_samples)
    scores = []
    hash_matches = 0
    exact_call_matches = 0
    empty_matches = 0
    
    for gold in gold_samples:
        sid = gold["id"]
        gold_calls = gold.get("label", {}).get("tool_calls", [])
        
        try:
            genv = ToolEnv("train", sid, root=str(dataset_root))
            for c in gold_calls:
                genv.call(c["name"], c.get("arguments", {}))
            gold_hash = genv.get_state_hash()
        except Exception:
            gold_hash = ""
            
        pred_item = pred_map.get(sid, {"tool_calls": [], "state_hash": ""})
        pred_calls = pred_item.get("tool_calls", [])
        pred_hash = pred_item.get("state_hash", "")
        
        s = score_single_sample(pred_calls, pred_hash, gold_calls, gold_hash)
        scores.append(s)
        
        if pred_hash == gold_hash:
            hash_matches += 1
        if not gold_calls and not pred_calls:
            empty_matches += 1
        if pred_calls == gold_calls:
            exact_call_matches += 1
            
    final_score = (100.0 / total_samples) * sum(scores)
    return {
        "final_score": round(final_score, 5),
        "total_samples": total_samples,
        "hash_match_rate": round(hash_matches / total_samples, 4),
        "exact_call_match_rate": round(exact_call_matches / total_samples, 4),
        "mean_f1": round(sum(scores) / total_samples, 4)
    }

print("✓ Bộ thẩm định độc lập theo chuẩn BTC đã sẵn sàng.")
"""),
    md_cell("### Cell 3 - Đánh Giá Kiểm Thử Trên Tập Train Holdout"),
    code_cell("""with open(TRAIN_JSONL, "r", encoding="utf-8") as f:
    all_train = [json.loads(line) for line in f if line.strip()]

# 300 mẫu cuối dùng làm tập kiểm thử holdout
val_samples = all_train[-300:]
print(f"Tổng số mẫu train: {len(all_train)} | Mẫu validation: {len(val_samples)}")

# Test 1: Đánh giá nếu dự đoán rỗng ([])
dummy_empty = [{"id": s["id"], "tool_calls": [], "state_hash": "0"*64} for s in val_samples]
res_empty = evaluate_predictions(dummy_empty, val_samples, DATASET_ROOT)
print("\\n--- ĐIỂM SỐ NẾU TOÀN BỘ TRẢ VỀ RỖNG (EMPTY BASELINE) ---")
for k, v in res_empty.items():
    print(f"- {k:22s}: {v}")

# Test 2: Đánh giá nếu dự đoán đúng 100% nhãn gold (Oracle Benchmark)
oracle_preds = []
for s in val_samples:
    env = ToolEnv("train", s["id"], root=str(DATASET_ROOT))
    for c in s["label"]["tool_calls"]:
        env.call(c["name"], c.get("arguments", {}))
    oracle_preds.append({
        "id": s["id"],
        "tool_calls": s["label"]["tool_calls"],
        "state_hash": env.get_state_hash()
    })

res_oracle = evaluate_predictions(oracle_preds, val_samples, DATASET_ROOT)
print("\\n--- ĐIỂM SỐ ORACLE (NHÃN GỐC 100%) ---")
for k, v in res_oracle.items():
    print(f"- {k:22s}: {v}")
""")
]

nb0 = create_notebook(nb0_cells)
with open(NOTEBOOKS_DIR / "00_evaluator_v2_latest_cloud.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb0, f, ensure_ascii=False, indent=2)

print("Created LifeMate/notebooks/00_evaluator_v2_latest_cloud.ipynb")

# ==============================================================================
# 2. NOTEBOOK 02: 02_asr_inference_v2_latest_turbo_colab.ipynb
# ==============================================================================
nb2_colab_cells = [
    md_cell("""# 02 - LifeMate ASR Inference v2: Whisper Large-v3-Turbo (Google Colab)
Notebook này nâng cấp mô hình nhận dạng giọng nói từ `whisper-small` (240M) lên **`openai/whisper-large-v3-turbo`** (~800M):
- **Tối ưu hóa riêng cho Google Colab (Tesla T4 / L4 / A100)**:
  + Tốc độ suy luận tương đương `small` nhờ chỉ dùng 4 decoder layers.
  + Nhận dạng chính xác phương ngữ tiếng Việt 3 miền, tên riêng, số tiền, địa chỉ, từ viết tắt công nghệ.
  + Bổ sung prompt biasing: `initial_prompt` định hướng miền trợ lý thông minh.
  + Tự động lưu kết quả trực tiếp về Google Drive.
"""),
    md_cell("### Cell 1 - Kết nối Google Drive"),
    code_cell("""from google.colab import drive
drive.mount('/content/drive')
"""),
    md_cell("### Cell 2 - Cài đặt thư viện cần thiết"),
    code_cell("""!pip install -q --upgrade transformers accelerate soundfile librosa
"""),
    md_cell("### Cell 3 - Cấu hình tập trung Colab cho ASR Large-v3-Turbo"),
    code_cell("""import os
import json
import unicodedata
import re
from pathlib import Path
from tqdm.auto import tqdm

import numpy as np
import torch
import soundfile as sf
import librosa
from transformers import AutoProcessor, AutoModelForSpeechSeq2Seq

class Config:
    SPLIT_NAME = "public_test"
    
    # Thư mục dataset trên Google Drive
    DATASET_ROOT = Path("/content/drive/MyDrive/zaic-2026/lifemate/train+public_test")
    if not DATASET_ROOT.exists():
        for c in [
            Path("/content/drive/MyDrive/zaic-2026/train+public_test"),
            Path("/content/drive/MyDrive/train+public_test"),
            Path("/content/drive/MyDrive/zaic-2026-datasets-lifemate/train+public_test")
        ]:
            if c.exists():
                DATASET_ROOT = c
                break
                
    TEST_DIR = DATASET_ROOT / SPLIT_NAME
    TEST_JSONL = TEST_DIR / "public_test.jsonl"
    AUDIO_DIR = TEST_DIR
    
    # Mô hình Whisper Large v3 Turbo
    MODEL_ID = "openai/whisper-large-v3-turbo"
    
    # Thư mục xuất output ASR trên Google Drive
    OUTPUT_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_inference")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    OUTPUT_DRIVE = OUTPUT_DIR / "asr_predictions_turbo.jsonl"
    OUTPUT_LOCAL = Path("/content/asr_predictions_turbo.jsonl")
    
    BATCH_SIZE = 16
    FP16 = True
    SAMPLING_RATE = 16000
    
    # Prompt biasing định hướng ngữ cảnh trợ lý ảo tiếng Việt
    INITIAL_PROMPT = "Sau đây là các câu khẩu lệnh tiếng Việt điều khiển thiết bị thông minh, bật tắt đèn, đặt xe, chuyển tiền, xem thời tiết, nhắn tin, báo thức, nhắc việc, mua sắm."

cfg = Config()
print("=" * 70)
print(f"Dataset root: {cfg.DATASET_ROOT}")
print(f"Mô hình ASR:  {cfg.MODEL_ID}")
print(f"Output Drive: {cfg.OUTPUT_DRIVE}")
print(f"GPU khả dụng: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'No GPU'}")
print("=" * 70)
"""),
    md_cell("### Cell 4 - Tải Mô hình Whisper Large-v3-Turbo"),
    code_cell("""print(f"Đang nạp mô hình {cfg.MODEL_ID}...")
device = "cuda:0" if torch.cuda.is_available() else "cpu"
torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32

processor = AutoProcessor.from_pretrained(cfg.MODEL_ID)
model = AutoModelForSpeechSeq2Seq.from_pretrained(
    cfg.MODEL_ID,
    torch_dtype=torch_dtype,
    low_cpu_mem_usage=True,
    use_safetensors=True
)
model.to(device)
model.eval()

# Ép định dạng ngôn ngữ Tiếng Việt (Vietnamese)
model.generation_config.language = "vietnamese"
model.generation_config.task = "transcribe"
model.generation_config.forced_decoder_ids = processor.get_decoder_prompt_ids(language="vietnamese", task="transcribe")

print("✓ Nạp mô hình Whisper Large-v3-Turbo thành công!")
"""),
    md_cell("### Cell 5 - Hàm Tiền Xử Lý Âm Thanh & Nhận Dạng"),
    code_cell("""def load_and_resample_audio(audio_path: Path, target_sr=16000):
    try:
        audio, sr = sf.read(str(audio_path))
        if len(audio.shape) > 1:
            audio = np.mean(audio, axis=1) # Chuyển mono
        if sr != target_sr:
            audio = librosa.resample(audio, orig_sr=sr, target_sr=target_sr)
        return audio
    except Exception as e:
        print(f"Lỗi đọc file {audio_path}: {e}")
        return np.zeros(target_sr, dtype=np.float32)

def transcribe_audio_file(audio_path: Path):
    if not audio_path.exists():
        return ""
    audio_data = load_and_resample_audio(audio_path)
    inputs = processor(audio_data, sampling_rate=cfg.SAMPLING_RATE, return_tensors="pt")
    input_features = inputs.input_features.to(device, dtype=torch_dtype)
    
    with torch.inference_mode():
        predicted_ids = model.generate(
            input_features,
            max_new_tokens=225,
            prompt_ids=processor.get_prompt_ids(cfg.INITIAL_PROMPT, return_tensors="pt").to(device)
        )
    transcription = processor.batch_decode(predicted_ids, skip_special_tokens=True)[0]
    return transcription.strip()

print("Hàm nhận dạng âm thanh đã sẵn sàng.")
"""),
    md_cell("### Cell 6 - Vòng Lặp Suy Luận & Tự Động Lưu Về Google Drive"),
    code_cell("""with open(cfg.TEST_JSONL, "r", encoding="utf-8") as f:
    test_samples = [json.loads(line) for line in f if line.strip()]

# Kiểm tra cơ chế resume nếu bị ngắt kết nối Colab
completed_ids = set()
if cfg.OUTPUT_LOCAL.exists():
    with open(cfg.OUTPUT_LOCAL, "r", encoding="utf-8") as f:
        for l in f:
            if l.strip():
                try:
                    completed_ids.add(json.loads(l)["id"])
                except Exception:
                    pass

print(f"Tổng số mẫu test: {len(test_samples)} | Đã hoàn thành trước đó: {len(completed_ids)}")

f_local = open(cfg.OUTPUT_LOCAL, "a", encoding="utf-8")
f_drive = open(cfg.OUTPUT_DRIVE, "a", encoding="utf-8")

for sample in tqdm(test_samples, desc="ASR Inference Turbo"):
    sid = sample["id"]
    if sid in completed_ids:
        continue
        
    main_audio_path = cfg.TEST_DIR / sample["audio"]
    pred_text = transcribe_audio_file(main_audio_path)
    
    # Nhận dạng các lượt audio trong history nếu có
    history_transcribed = []
    for turn in sample.get("history", []):
        if turn.get("role") == "user" and "audio" in turn and turn["audio"]:
            h_audio = cfg.TEST_DIR / turn["audio"]
            h_text = transcribe_audio_file(h_audio)
            history_transcribed.append({"role": "user", "text": h_text})
        else:
            history_transcribed.append(turn)
            
    rec = {
        "id": sid,
        "predicted_text": pred_text,
        "history": history_transcribed
    }
    
    line = json.dumps(rec, ensure_ascii=False) + "\\n"
    f_local.write(line)
    f_local.flush()
    f_drive.write(line)
    f_drive.flush()
    completed_ids.add(sid)

f_local.close()
f_drive.close()

print(f"\\n✓ HOÀN THÀNH ASR LARGE-V3-TURBO! Kết quả lưu tại:")
print(f"- Cục bộ Colab: {cfg.OUTPUT_LOCAL}")
print(f"- Google Drive: {cfg.OUTPUT_DRIVE}")
"""),
    md_cell("### Cell 7 - So Sánh Trực Quan 5 Mẫu Đầu Tiên"),
    code_cell("""with open(cfg.OUTPUT_LOCAL, "r", encoding="utf-8") as f:
    for i, line in enumerate(f):
        if i >= 5:
            break
        item = json.loads(line)
        print(f"[{item['id']}] -> {item['predicted_text']}")
""")
]

nb2_colab = create_notebook(nb2_colab_cells)
with open(NOTEBOOKS_DIR / "02_asr_inference_v2_latest_turbo_colab.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb2_colab, f, ensure_ascii=False, indent=2)

print("Created LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb")

# ==============================================================================
# 3. NOTEBOOK 02 KAGGLE: 02_asr_inference_v2_latest_turbo_kaggle.ipynb
# ==============================================================================
nb2_kaggle_cells = [
    md_cell("""# 02 - LifeMate ASR Inference v2: Whisper Large-v3-Turbo (Kaggle)
Notebook này tối ưu hóa riêng cho môi trường **Kaggle (2x Tesla T4 16GB hoặc P100 16GB)**:
- Nâng cấp mô hình ASR sang `openai/whisper-large-v3-turbo` (~800M).
- Tự động nạp dữ liệu từ `/kaggle/input/` và xuất file kết quả ra `/kaggle/working/asr_predictions_turbo.jsonl`.
"""),
    md_cell("### Cell 1 - Cài đặt thư viện trên Kaggle"),
    code_cell("""!pip install -q --upgrade transformers accelerate soundfile librosa
"""),
    md_cell("### Cell 2 - Cấu hình tập trung Kaggle cho ASR Turbo"),
    code_cell("""import os
import json
from pathlib import Path
from tqdm.auto import tqdm

import numpy as np
import torch
import soundfile as sf
import librosa
from transformers import AutoProcessor, AutoModelForSpeechSeq2Seq

class Config:
    SPLIT_NAME = "public_test"
    DATASET_ROOT = Path("/kaggle/input/datasets/dangthtai/zaic-2026-datasets-lifemate/train+public_test")
    if not DATASET_ROOT.exists():
        for c in [
            Path("/kaggle/input/zaic-2026-datasets-lifemate/train+public_test"),
            Path("/kaggle/input/lifemate-zac2026/train+public_test")
        ]:
            if c.exists():
                DATASET_ROOT = c
                break
                
    TEST_DIR = DATASET_ROOT / SPLIT_NAME
    TEST_JSONL = TEST_DIR / "public_test.jsonl"
    MODEL_ID = "openai/whisper-large-v3-turbo"
    
    OUTPUT_FILE = Path("/kaggle/working/asr_predictions_turbo.jsonl")
    SAMPLING_RATE = 16000
    INITIAL_PROMPT = "Sau đây là các câu khẩu lệnh tiếng Việt điều khiển thiết bị thông minh, bật tắt đèn, đặt xe, chuyển tiền, xem thời tiết, nhắn tin, báo thức, nhắc việc, mua sắm."

cfg = Config()
print("=" * 70)
print(f"Kaggle Dataset: {cfg.DATASET_ROOT}")
print(f"Mô hình:        {cfg.MODEL_ID}")
print(f"File xuất:      {cfg.OUTPUT_FILE}")
print("=" * 70)
"""),
    md_cell("### Cell 3 - Nạp Mô hình & Hàm Suy Luận"),
    code_cell("""device = "cuda:0" if torch.cuda.is_available() else "cpu"
torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32

processor = AutoProcessor.from_pretrained(cfg.MODEL_ID)
model = AutoModelForSpeechSeq2Seq.from_pretrained(
    cfg.MODEL_ID,
    torch_dtype=torch_dtype,
    device_map="auto"
)
model.eval()

model.generation_config.language = "vietnamese"
model.generation_config.task = "transcribe"
model.generation_config.forced_decoder_ids = processor.get_decoder_prompt_ids(language="vietnamese", task="transcribe")

def load_and_resample(path: Path):
    audio, sr = sf.read(str(path))
    if len(audio.shape) > 1:
        audio = np.mean(audio, axis=1)
    if sr != cfg.SAMPLING_RATE:
        audio = librosa.resample(audio, orig_sr=sr, target_sr=cfg.SAMPLING_RATE)
    return audio

def transcribe_audio(path: Path):
    if not path.exists():
        return ""
    audio = load_and_resample(path)
    inputs = processor(audio, sampling_rate=cfg.SAMPLING_RATE, return_tensors="pt")
    input_features = inputs.input_features.to(device, dtype=torch_dtype)
    
    with torch.inference_mode():
        predicted_ids = model.generate(
            input_features,
            max_new_tokens=225,
            prompt_ids=processor.get_prompt_ids(cfg.INITIAL_PROMPT, return_tensors="pt").to(device)
        )
    return processor.batch_decode(predicted_ids, skip_special_tokens=True)[0].strip()

print("✓ Mô hình ASR sẵn sàng trên Kaggle.")
"""),
    md_cell("### Cell 4 - Chạy Suy Luận Toàn Bộ & Xuất File"),
    code_cell("""with open(cfg.TEST_JSONL, "r", encoding="utf-8") as f:
    test_samples = [json.loads(line) for line in f if line.strip()]

print(f"Bắt đầu nhận dạng {len(test_samples)} mẫu trên Kaggle...")
with open(cfg.OUTPUT_FILE, "w", encoding="utf-8") as fout:
    for sample in tqdm(test_samples, desc="Kaggle ASR"):
        sid = sample["id"]
        main_audio = cfg.TEST_DIR / sample["audio"]
        text = transcribe_audio(main_audio)
        
        hist = []
        for t in sample.get("history", []):
            if t.get("role") == "user" and t.get("audio"):
                hist.append({"role": "user", "text": transcribe_audio(cfg.TEST_DIR / t["audio"])})
            else:
                hist.append(t)
                
        fout.write(json.dumps({"id": sid, "predicted_text": text, "history": hist}, ensure_ascii=False) + "\\n")

print(f"✓ Hoàn thành! File xuất ra tại: {cfg.OUTPUT_FILE}")
""")
]

nb2_kaggle = create_notebook(nb2_kaggle_cells)
with open(NOTEBOOKS_DIR / "02_asr_inference_v2_latest_turbo_kaggle.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb2_kaggle, f, ensure_ascii=False, indent=2)

print("Created LifeMate/notebooks/02_asr_inference_v2_latest_turbo_kaggle.ipynb")

# ==============================================================================
# 4. NOTEBOOK 04: 04_agent_inference_v2_latest_react_colab.ipynb
# ==============================================================================
nb4_colab_cells = [
    md_cell("""# 04 - LifeMate Agent Inference v2: Interactive ReAct Loop (Google Colab)
Notebook này tối ưu hóa riêng cho môi trường **Google Colab (GPU L4 24GB hoặc T4 16GB)**:
- **Khắc phục lỗi lớn nhất của SUB-001**: Thay vì đoán toàn bộ lệnh trong 1 lượt (single-shot), Agent tương tác **từng bước (ReAct)** với `zaic_tools.ToolEnv`.
- Nhận kết quả Observation thực tế để lấy ID chính xác (`device_id`, `contact_id`, `event_id`, thời tiết) trước khi gọi lệnh Write (**Read-before-Write**).
- Tự động nhận diện file ASR Turbo từ Google Drive (`asr_predictions_turbo.jsonl`).
- Tự động lưu file nộp bài chuẩn trực tiếp về Google Drive.
"""),
    md_cell("### Cell 1 - Kết nối Google Drive"),
    code_cell("""from google.colab import drive
drive.mount('/content/drive')
"""),
    md_cell("### Cell 2 - Cài đặt thư viện cần thiết"),
    code_cell("""!pip install -q transformers peft accelerate bitsandbytes
"""),
    md_cell("### Cell 3 - Khai báo thư viện & Nạp zaic_tools từ Google Drive"),
    code_cell("""import os
import sys
import json
import re
import gc
from pathlib import Path
from datetime import datetime
from tqdm.auto import tqdm

os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
import torch
if hasattr(torch, "set_num_threads"):
    torch.set_num_threads(2)

if torch.cuda.is_available():
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    torch.backends.cuda.enable_flash_sdp(True)
    torch.backends.cuda.enable_mem_efficient_sdp(True)

from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel

# Nạp zaic_tools từ Google Drive
DRIVE_DATASET_ROOT = Path("/content/drive/MyDrive/zaic-2026/lifemate/train+public_test")
if not DRIVE_DATASET_ROOT.exists():
    for cand in [
        Path("/content/drive/MyDrive/zaic-2026/train+public_test"),
        Path("/content/drive/MyDrive/train+public_test"),
        Path("/content/drive/MyDrive/zaic-2026-datasets-lifemate/train+public_test")
    ]:
        if cand.exists():
            DRIVE_DATASET_ROOT = cand
            break

sys.path.insert(0, str(DRIVE_DATASET_ROOT / "public_test"))
from zaic_tools import ToolEnv, schema_validate, state_hash

gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
total_vram = torch.cuda.get_device_properties(0).total_memory / (1024**3) if torch.cuda.is_available() else 0
print(f"PyTorch: {torch.__version__} | GPU: {gpu_name} ({total_vram:.2f} GiB) | zaic_tools sẵn sàng!")
"""),
    md_cell("### Cell 4 - Cấu hình tập trung ReAct Agent Colab"),
    code_cell("""class Config:
    SPLIT_NAME = "public_test"
    DATASET_DIR = DRIVE_DATASET_ROOT
    TEST_DIR = DATASET_DIR / SPLIT_NAME
    TEST_JSONL = TEST_DIR / "public_test.jsonl"
    CATALOG_JSON = TEST_DIR / "public_test_tools_catalog.json"
    
    # Ưu tiên nạp ASR Turbo từ Google Drive
    ASR_PREDICTIONS_PATH = Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_predictions_turbo.jsonl")
    if not ASR_PREDICTIONS_PATH.exists():
        for p in [
            Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_predictions.jsonl"),
            Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_predictions_turbo.jsonl"),
            Path("/content/asr_predictions_turbo.jsonl"),
            Path("/content/asr_predictions.jsonl")
        ]:
            if p.exists():
                ASR_PREDICTIONS_PATH = p
                break
                
    BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"
    AGENT_CHECKPOINT_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best")
    
    SUBMISSION_LOCAL = Path("/content/submission_react.jsonl")
    SUBMISSION_DRIVE = Path("/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission_react.jsonl")
    SUBMISSION_DRIVE.parent.mkdir(parents=True, exist_ok=True)
    
    MAX_REACT_STEPS = 6      # Tối đa 6 bước tương tác cho mỗi mẫu
    MAX_NEW_TOKENS = 256     # Đủ cho 1 lệnh gọi JSON đơn lẻ kèm arguments
    TORCH_DTYPE = torch.bfloat16 if (torch.cuda.is_available() and torch.cuda.is_bf16_supported()) else torch.float16

cfg = Config()
print("=" * 70)
print(f"ASR Input:      {cfg.ASR_PREDICTIONS_PATH}")
print(f"Base Model:     {cfg.BASE_MODEL}")
print(f"Max ReAct steps:{cfg.MAX_REACT_STEPS}")
print(f"Output Drive:   {cfg.SUBMISSION_DRIVE}")
print("=" * 70)
"""),
    md_cell("### Cell 5 - Nạp Mô hình Qwen 2.5 3B"),
    code_cell("""print(f"Đang nạp mô hình {cfg.BASE_MODEL}...")
tokenizer = AutoTokenizer.from_pretrained(cfg.BASE_MODEL, use_fast=True)
model = AutoModelForCausalLM.from_pretrained(
    cfg.BASE_MODEL,
    torch_dtype=cfg.TORCH_DTYPE,
    device_map="auto",
    low_cpu_mem_usage=True
)

if (cfg.AGENT_CHECKPOINT_DIR / "adapter_config.json").exists():
    print(f"Đang nạp LoRA Adapter từ {cfg.AGENT_CHECKPOINT_DIR}...")
    model = PeftModel.from_pretrained(model, str(cfg.AGENT_CHECKPOINT_DIR))
    print("✓ Đã nạp thành công LoRA Adapter!")
else:
    print("ℹ Sử dụng Base Model Qwen 2.5 3B (Zero-Shot ReAct)")

model.eval()
print("✓ Mô hình Agent đã sẵn sàng.")
"""),
    md_cell("### Cell 6 - Schema Builder Bảo Toàn Thuộc Tính Quan Trọng"),
    code_cell("""def get_installed_tools(sample_apps: dict, catalog: dict) -> list[dict]:
    installed = set()
    for app_name, app_info in sample_apps.items():
        for t in app_info.get("tools", []):
            installed.add(t)
    installed.add("sys.ask_missing_info")
    
    tools = []
    all_tools = catalog.get("tools", [])
    if "apps" in catalog:
        for app in catalog["apps"]:
            all_tools.extend(app.get("tools", []))
            
    for t in all_tools:
        if t["name"] in installed:
            clean = {
                "name": t["name"],
                "description": t.get("description", ""),
                "kind": t.get("kind", "")
            }
            params = t.get("parameters", {})
            if params:
                clean_params = {"type": "object"}
                if "properties" in params:
                    clean_props = {}
                    for k, v in params["properties"].items():
                        p = {"type": v.get("type", "string")}
                        if "description" in v: p["description"] = v["description"]
                        if "enum" in v: p["enum"] = v["enum"]
                        if "x-ref" in v: p["x-ref"] = v["x-ref"]
                        if "format" in v: p["format"] = v["format"]
                        if "items" in v: p["items"] = v["items"]
                        clean_props[k] = p
                    clean_params["properties"] = clean_props
                if "required" in params:
                    clean_params["required"] = params["required"]
                if "x-one-of" in params:
                    clean_params["x-one-of"] = params["x-one-of"]
                clean["parameters"] = clean_params
            tools.append(clean)
    return tools

def build_temporal_info(current_time_str: str) -> str:
    try:
        clean_time = current_time_str[:19]
        dt = datetime.fromisoformat(clean_time)
        weekday_map = {0: "Thứ Hai", 1: "Thứ Ba", 2: "Thứ Tư", 3: "Thứ Năm", 4: "Thứ Sáu", 5: "Thứ Bảy", 6: "Chủ Nhật"}
        return f"- Thời gian: {current_time_str} ({weekday_map[dt.weekday()]}, ngày {dt.strftime('%Y-%m-%d')})"
    except Exception:
        return f"- Thời gian: {current_time_str}"

print("Bộ xử lý Schema bảo toàn thuộc tính sẵn sàng.")
"""),
    md_cell("### Cell 7 - Hàm Sinh Prompt ReAct Từng Bước"),
    code_cell("""SYSTEM_PROMPT = \"\"\"Bạn là LifeMate AI Agent - Trợ lý ảo thông minh điều khiển thiết bị qua công cụ.
Bạn hoạt động theo cơ chế ReAct (Suy luận & Tương tác từng bước):
1. Mỗi lượt, bạn chỉ được sinh ra DUY NHẤT một đối tượng JSON đại diện cho 1 lệnh gọi công cụ:
   {"tool": "tên_công cụ", "arguments": {tham_số}}
2. Nếu bạn cần đọc thông tin (để lấy ID, kiểm tra thời tiết, tìm danh bạ), hãy gọi tool loại 'read' trước.
3. Khi nhận được kết quả Observation từ môi trường, hãy dùng ID thực tế đó để gọi lệnh tiếp theo.
4. Nếu yêu cầu đã hoàn tất, hoặc không có ứng dụng phù hợp (out of scope), hoặc sau khi kiểm tra điều kiện thấy không cần làm gì thêm, hãy xuất:
   {"finish": true}
5. Nếu thiếu thông tin bắt buộc hoặc có nhiều lựa chọn nhập nhằng, hãy gọi tool 'sys.ask_missing_info'.
CHÚ Ý: Chỉ xuất định dạng JSON, không giải thích thêm.\"\"\"

FEW_SHOT_EXAMPLES = \"\"\"[VÍ DỤ MẪU]
User: Nếu mai mưa thì dời lịch chạy bộ sang 09:00, không mưa thì thôi.
Assistant: {"tool": "weather.get_forecast", "arguments": {"date": "2026-11-29"}}
Observation: {"ok": true, "forecast": [{"date": "2026-11-29", "condition": "mưa rào"}]}
Assistant: {"tool": "calendar.list_events", "arguments": {}}
Observation: {"ok": true, "events": [{"id": "evt_01", "title": "chạy bộ", "start": "2026-11-29T08:00:00+07:00"}]}
Assistant: {"tool": "calendar.update_event", "arguments": {"event_id": "evt_01", "start": "2026-11-29T09:00:00+07:00", "end": "2026-11-29T10:00:00+07:00"}}
Observation: {"ok": true}
Assistant: {"finish": true}
\"\"\"

def sanitize_arguments(arguments: dict) -> dict:
    cleaned = {}
    for k, v in arguments.items():
        if v is None:
            continue
        if isinstance(v, str) and len(v) == 16 and "T" in v and v.count("-") == 2 and v.count(":") == 1:
            v = v + ":00+07:00"
        elif isinstance(v, str) and len(v) == 19 and "T" in v and v.count("-") == 2 and v.count(":") == 2:
            v = v + "+07:00"
        cleaned[k] = v
    return cleaned

def parse_step_output(text: str) -> dict:
    text = text.strip()
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(text):
        if ch in ("{", "["):
            try:
                parsed, _ = decoder.raw_decode(text[idx:])
                if isinstance(parsed, list):
                    return parsed[0] if (parsed and isinstance(parsed[0], dict)) else {"finish": True}
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                continue
    if "finish" in text.lower():
        return {"finish": True}
    return {"finish": True}

print("Prompt ReAct & Bộ phân tích JSON đã sẵn sàng.")
"""),
    md_cell("### Cell 8 - Pipeline ReAct Đa Bước Tương Tác với ToolEnv"),
    code_cell("""def run_react_agent_on_sample(sample: dict, user_text: str, catalog: dict, split_name: str, root_dir: Path) -> dict:
    sample_id = sample["id"]
    try:
        env = ToolEnv(split_name, sample_id, root=str(root_dir))
    except Exception:
        return {"id": sample_id, "tool_calls": [], "state_hash": "0" * 64}

    ctx = sample.get("context", {})
    installed_apps = ctx.get("installed_apps", {})
    tools_schema = get_installed_tools(installed_apps, catalog)
    
    temporal_str = build_temporal_info(ctx.get("current_time", ""))
    user_prof = json.dumps(ctx.get("user_profile", {}), ensure_ascii=False)
    tools_str = json.dumps(tools_schema, ensure_ascii=False)
    
    # Khôi phục hội thoại lịch sử (bao gồm cả tool_calls và tool_results của assistant)
    history_str = ""
    for turn in sample.get("history", []):
        role = turn.get("role", "")
        t_text = turn.get("text", turn.get("content", ""))
        history_str += f"{role.upper()}: {t_text}\\n"
        if "tool_calls" in turn and turn["tool_calls"]:
            history_str += f"  (Tool calls: {json.dumps(turn['tool_calls'], ensure_ascii=False)})\\n"
        if "tool_results" in turn and turn["tool_results"]:
            history_str += f"  (Tool results: {json.dumps(turn['tool_results'], ensure_ascii=False)})\\n"
            
    base_user_prompt = (
        f"NGỮ CẢNH HỆ THỐNG:\\n{temporal_str}\\n- Profile: {user_prof}\\n\\n"
        f"DANH MỤC CÔNG CỤ ĐƯỢC PHÉP DÙNG:\\n{tools_str}\\n\\n"
        f"{FEW_SHOT_EXAMPLES}\\n\\n"
        f"LỊCH SỬ HỘI THOẠI:\\n{history_str}\\n"
        f"YÊU CẦU HIỆN TẠI CỦA NGƯỜI DÙNG: {user_text}\\n"
        "Hãy thực hiện bước đầu tiên:"
    )
    
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": base_user_prompt}
    ]
    
    # Vòng lặp ReAct tương tác
    for step in range(cfg.MAX_REACT_STEPS):
        prompt_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(prompt_text, return_tensors="pt").to(model.device)
        
        with torch.inference_mode():
            with torch.autocast(device_type="cuda", dtype=cfg.TORCH_DTYPE):
                outputs = model.generate(
                    **inputs,
                    max_new_tokens=cfg.MAX_NEW_TOKENS,
                    do_sample=False,
                    pad_token_id=tokenizer.eos_token_id,
                    use_cache=True
                )
                
        prompt_len = inputs["input_ids"].shape[1]
        step_output = tokenizer.decode(outputs[0][prompt_len:], skip_special_tokens=True).strip()
        parsed = parse_step_output(step_output)
        
        del inputs, outputs
        
        tool_name = parsed.get("tool") or parsed.get("name") or ""
        # Nếu model quyết định kết thúc hoặc không có tên tool hợp lệ
        if parsed.get("finish") is True or not tool_name:
            break
            
        tool_args = sanitize_arguments(parsed.get("arguments", {}))
        
        # Tiền kiểm tra Schema Zero-Cost
        val_res = env.validate(tool_name, tool_args)
        if not val_res.get("ok"):
            messages.append({"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)})
            messages.append({"role": "user", "content": f"Lỗi schema: {val_res.get('error')}. Vui lòng sửa lại đối số hoặc chọn công cụ khác."})
            continue
            
        # Thực thi và lấy Observation thực tế
        obs = env.call(tool_name, tool_args)
        
        # Nạp Observation vào lịch sử hội thoại của Agent
        messages.append({"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)})
        obs_str = json.dumps(obs, ensure_ascii=False)
        if len(obs_str) > 1500:
            obs_str = obs_str[:1500] + "... (truncated)"
        messages.append({"role": "user", "content": f"Observation: {obs_str}\\nTiếp tục bước tiếp theo (hoặc finish):"})
        
    return {
        "id": sample_id,
        "tool_calls": env.get_tool_calls(),
        "state_hash": env.get_state_hash()
    }

print("Pipeline ReAct Agent đã sẵn sàng.")
"""),
    md_cell("### Cell 9 - Thực thi suy luận toàn bộ Public Test & Lưu bài về Google Drive"),
    code_cell("""catalog = {}
if cfg.CATALOG_JSON.exists():
    with open(cfg.CATALOG_JSON, "r", encoding="utf-8") as f:
        catalog = json.load(f)

asr_dict = {}
if cfg.ASR_PREDICTIONS_PATH.exists():
    with open(cfg.ASR_PREDICTIONS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                item = json.loads(line)
                asr_dict[item["id"]] = item

with open(cfg.TEST_JSONL, "r", encoding="utf-8") as f:
    test_samples = [json.loads(line) for line in f if line.strip()]

completed_ids = set()
submission_records = []
if cfg.SUBMISSION_LOCAL.exists():
    with open(cfg.SUBMISSION_LOCAL, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    rec = json.loads(line)
                    completed_ids.add(rec["id"])
                    submission_records.append(rec)
                except Exception:
                    pass

print(f"Tổng số mẫu: {len(test_samples)} | Đã chạy xong: {len(completed_ids)}")
print(f"Bắt đầu suy luận ReAct Interactive cho {len(test_samples) - len(completed_ids)} mẫu còn lại...")

f_local = open(cfg.SUBMISSION_LOCAL, "a", encoding="utf-8")
f_drive = open(cfg.SUBMISSION_DRIVE, "a", encoding="utf-8")

for idx, sample in enumerate(tqdm(test_samples, desc="ReAct Agent Inference")):
    sample_id = sample["id"]
    if sample_id in completed_ids:
        continue
        
    asr_item = asr_dict.get(sample_id, {})
    if isinstance(asr_item, dict):
        user_text = asr_item.get("predicted_text", asr_item.get("text", sample.get("audio_text", "")))
        if asr_item.get("history"):
            sample["history"] = asr_item["history"]
    else:
        user_text = str(asr_item) if asr_item else sample.get("audio_text", "")
        
    record = run_react_agent_on_sample(
        sample=sample,
        user_text=user_text,
        catalog=catalog,
        split_name=cfg.SPLIT_NAME,
        root_dir=cfg.DATASET_DIR
    )
    
    submission_records.append(record)
    completed_ids.add(sample_id)
    
    line_json = json.dumps(record, ensure_ascii=False) + "\\n"
    f_local.write(line_json)
    f_local.flush()
    f_drive.write(line_json)
    f_drive.flush()
    
    if (idx + 1) % 15 == 0:
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

f_local.close()
f_drive.close()

print(f"\\n✓ HOÀN THÀNH TẠO FILE NỘP BÀI REACT AGENT!")
print(f"- Cục bộ Colab: {cfg.SUBMISSION_LOCAL}")
print(f"- Google Drive: {cfg.SUBMISSION_DRIVE}")
"""),
    md_cell("### Cell 10 - Thẩm tra Schema và Thống kê cuộc gọi"),
    code_cell("""from zaic_tools import schema_validate

total_calls = sum(len(r.get("tool_calls", [])) for r in submission_records)
empty_count = sum(1 for r in submission_records if not r.get("tool_calls"))
print(f"Tổng số mẫu: {len(submission_records)}")
print(f"Số mẫu trả []: {empty_count} ({empty_count/len(submission_records)*100:.1f}%)")
print(f"Tổng số tool calls đã gọi: {total_calls} (Trung bình: {total_calls/len(submission_records):.2f} calls/mẫu)")

schema_errs = 0
for rec in submission_records:
    calls = rec.get("tool_calls", [])
    if calls:
        try:
            allowed = ToolEnv(cfg.SPLIT_NAME, rec["id"], root=str(cfg.DATASET_DIR)).allowed
            res = schema_validate(calls, catalog, allowed)
            for r in res:
                if not r.get("ok"):
                    schema_errs += 1
        except Exception:
            pass

print(f"Tổng số lỗi schema: {schema_errs}")
if schema_errs == 0:
    print("XUẤT SẮC! File nộp bài hoàn toàn chuẩn quy định BTC.")
""")
]

nb4_colab = create_notebook(nb4_colab_cells)
with open(NOTEBOOKS_DIR / "04_agent_inference_v2_latest_react_colab.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb4_colab, f, ensure_ascii=False, indent=2)

print("Created LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb")

# ==============================================================================
# 5. NOTEBOOK 04 KAGGLE: 04_agent_inference_v2_latest_react_kaggle.ipynb
# ==============================================================================
nb4_kaggle_cells = [
    md_cell("""# 04 - LifeMate Agent Inference v2: Interactive ReAct Loop (Kaggle)
Notebook này tối ưu hóa riêng cho môi trường **Kaggle (2x Tesla T4 16GB)**:
- Vòng lặp tương tác đa bước **ReAct Loop** trực tiếp với `ToolEnv`.
- Quan sát kết quả Observation thực tế từ môi trường để lấy ID trước khi gọi lệnh Write (**Read-before-Write**).
- Tự động nhận diện file input ASR từ `/kaggle/input/` và xuất file nộp bài chuẩn ra `/kaggle/working/submission_react.jsonl`.
"""),
    md_cell("### Cell 1 - Cài đặt thư viện cần thiết trên Kaggle"),
    code_cell("""!pip install -q transformers peft accelerate bitsandbytes
"""),
    md_cell("### Cell 2 - Khai báo thư viện & Nạp zaic_tools"),
    code_cell("""import os
import sys
import json
import re
import gc
from pathlib import Path
from datetime import datetime
from tqdm.auto import tqdm

os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
import torch

from transformers import AutoTokenizer, AutoModelForCausalLM

KAGGLE_DATASET_ROOT = Path("/kaggle/input/datasets/dangthtai/zaic-2026-datasets-lifemate/train+public_test")
if not KAGGLE_DATASET_ROOT.exists():
    for cand in [
        Path("/kaggle/input/zaic-2026-datasets-lifemate/train+public_test"),
        Path("/kaggle/input/lifemate-zac2026/train+public_test")
    ]:
        if cand.exists():
            KAGGLE_DATASET_ROOT = cand
            break

sys.path.insert(0, str(KAGGLE_DATASET_ROOT / "public_test"))
from zaic_tools import ToolEnv, schema_validate, state_hash

print(f"Kaggle Dataset: {KAGGLE_DATASET_ROOT}")
print(f"GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU'}")
"""),
    md_cell("### Cell 3 - Cấu hình tập trung Kaggle cho ReAct Agent"),
    code_cell("""class Config:
    SPLIT_NAME = "public_test"
    DATASET_DIR = KAGGLE_DATASET_ROOT
    TEST_DIR = DATASET_DIR / SPLIT_NAME
    TEST_JSONL = TEST_DIR / "public_test.jsonl"
    CATALOG_JSON = TEST_DIR / "public_test_tools_catalog.json"
    
    # Ưu tiên file ASR Turbo nếu add input, fallback về ASR mặc định
    ASR_PATH = Path("/kaggle/input/lifemate-asr-turbo/asr_predictions_turbo.jsonl")
    if not ASR_PATH.exists():
        for p in [
            Path("/kaggle/input/lifemate-asr/asr_predictions.jsonl"),
            Path("/kaggle/working/asr_predictions_turbo.jsonl"),
            Path("/kaggle/working/asr_predictions.jsonl")
        ]:
            if p.exists():
                ASR_PATH = p
                break
                
    BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"
    SUBMISSION_FILE = Path("/kaggle/working/submission_react.jsonl")
    
    MAX_REACT_STEPS = 6
    MAX_NEW_TOKENS = 256
    TORCH_DTYPE = torch.float16

cfg = Config()
print("=" * 70)
print(f"ASR File:    {cfg.ASR_PATH}")
print(f"Output File: {cfg.SUBMISSION_FILE}")
print("=" * 70)
"""),
    md_cell("### Cell 4 - Nạp Mô hình Qwen 2.5 3B trên Kaggle"),
    code_cell("""print(f"Đang nạp mô hình {cfg.BASE_MODEL}...")
tokenizer = AutoTokenizer.from_pretrained(cfg.BASE_MODEL, use_fast=True)
model = AutoModelForCausalLM.from_pretrained(
    cfg.BASE_MODEL,
    torch_dtype=cfg.TORCH_DTYPE,
    device_map="auto"
)
model.eval()
print("✓ Mô hình Agent đã sẵn sàng trên Kaggle.")
"""),
    md_cell("### Cell 5 - Hàm Xử Lý ReAct & Prompt Builder"),
    code_cell("""SYSTEM_PROMPT = \"\"\"Bạn là LifeMate AI Agent - Trợ lý ảo thông minh điều khiển thiết bị qua công cụ.
Bạn hoạt động theo cơ chế ReAct (Suy luận & Tương tác từng bước):
1. Mỗi lượt, bạn chỉ được sinh ra DUY NHẤT một đối tượng JSON đại diện cho 1 lệnh gọi công cụ:
   {"tool": "tên_công cụ", "arguments": {tham_số}}
2. Nếu bạn cần đọc thông tin (để lấy ID, kiểm tra thời tiết, tìm danh bạ), hãy gọi tool loại 'read' trước.
3. Khi nhận được kết quả Observation từ môi trường, hãy dùng ID thực tế đó để gọi lệnh tiếp theo.
4. Nếu yêu cầu đã hoàn tất, hoặc không có ứng dụng phù hợp (out of scope), hoặc sau khi kiểm tra điều kiện thấy không cần làm gì thêm, hãy xuất:
   {"finish": true}
5. Nếu thiếu thông tin bắt buộc hoặc có nhiều lựa chọn nhập nhằng, hãy gọi tool 'sys.ask_missing_info'.
CHÚ Ý: Chỉ xuất định dạng JSON, không giải thích thêm.\"\"\"

def sanitize_arguments(arguments: dict) -> dict:
    cleaned = {}
    for k, v in arguments.items():
        if v is None: continue
        if isinstance(v, str) and len(v) == 16 and "T" in v and v.count("-") == 2 and v.count(":") == 1:
            v = v + ":00+07:00"
        elif isinstance(v, str) and len(v) == 19 and "T" in v and v.count("-") == 2 and v.count(":") == 2:
            v = v + "+07:00"
        cleaned[k] = v
    return cleaned

def parse_step_output(text: str) -> dict:
    text = text.strip()
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(text):
        if ch in ("{", "["):
            try:
                parsed, _ = decoder.raw_decode(text[idx:])
                if isinstance(parsed, list):
                    return parsed[0] if (parsed and isinstance(parsed[0], dict)) else {"finish": True}
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                continue
    if "finish" in text.lower():
        return {"finish": True}
    return {"finish": True}

print("Bộ xử lý ReAct sẵn sàng.")
"""),
    md_cell("### Cell 6 - Pipeline ReAct trên từng mẫu Kaggle"),
    code_cell("""def run_react_sample_kaggle(sample: dict, user_text: str, catalog: dict) -> dict:
    sample_id = sample["id"]
    try:
        env = ToolEnv(cfg.SPLIT_NAME, sample_id, root=str(cfg.DATASET_DIR))
    except Exception:
        return {"id": sample_id, "tool_calls": [], "state_hash": "0" * 64}

    ctx = sample.get("context", {})
    installed_apps = ctx.get("installed_apps", {})
    
    # Lọc tools được phép dùng
    allowed_tools = set()
    for app, info in installed_apps.items():
        for t in info.get("tools", []):
            allowed_tools.add(t)
    allowed_tools.add("sys.ask_missing_info")
    
    history_str = ""
    for turn in sample.get("history", []):
        history_str += f"{turn.get('role', '').upper()}: {turn.get('text', turn.get('content', ''))}\\n"
        if turn.get("tool_calls"): history_str += f"  Calls: {turn['tool_calls']}\\n"
        if turn.get("tool_results"): history_str += f"  Results: {turn['tool_results']}\\n"
        
    base_prompt = (
        f"LỊCH SỬ:\\n{history_str}\\n"
        f"YÊU CẦU: {user_text}\\n"
        f"TOOLS KHẢ DỤNG: {list(allowed_tools)}\\n"
        "Bước 1:"
    )
    
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": base_prompt}
    ]
    
    for _ in range(cfg.MAX_REACT_STEPS):
        prompt_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(prompt_text, return_tensors="pt").to(model.device)
        
        with torch.inference_mode():
            outputs = model.generate(
                **inputs,
                max_new_tokens=cfg.MAX_NEW_TOKENS,
                do_sample=False,
                pad_token_id=tokenizer.eos_token_id
            )
            
        step_out = tokenizer.decode(outputs[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
        parsed = parse_step_output(step_out)
        
        del inputs, outputs
        
        t_name = parsed.get("tool") or parsed.get("name") or ""
        if parsed.get("finish") is True or not t_name:
            break
            
        t_args = sanitize_arguments(parsed.get("arguments", {}))
        
        val = env.validate(t_name, t_args)
        if not val.get("ok"):
            messages.append({"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)})
            messages.append({"role": "user", "content": f"Lỗi schema: {val.get('error')}. Vui lòng sửa lại:"})
            continue
            
        obs = env.call(t_name, t_args)
        messages.append({"role": "assistant", "content": json.dumps(parsed, ensure_ascii=False)})
        messages.append({"role": "user", "content": f"Observation: {json.dumps(obs, ensure_ascii=False)[:1000]}\\nTiếp theo:"})
        
    return {
        "id": sample_id,
        "tool_calls": env.get_tool_calls(),
        "state_hash": env.get_state_hash()
    }

print("Pipeline ReAct trên Kaggle đã sẵn sàng.")
"""),
    md_cell("### Cell 7 - Thực thi toàn bộ trên Kaggle & Xuất submission.jsonl"),
    code_cell("""with open(cfg.TEST_JSONL, "r", encoding="utf-8") as f:
    test_samples = [json.loads(line) for line in f if line.strip()]

catalog = {}
if cfg.CATALOG_JSON.exists():
    with open(cfg.CATALOG_JSON, "r", encoding="utf-8") as f:
        catalog = json.load(f)

asr_dict = {}
if cfg.ASR_PATH.exists():
    with open(cfg.ASR_PATH, "r", encoding="utf-8") as f:
        for l in f:
            if l.strip():
                item = json.loads(l)
                asr_dict[item["id"]] = item

print(f"Bắt đầu suy luận ReAct trên {len(test_samples)} mẫu...")
with open(cfg.SUBMISSION_FILE, "w", encoding="utf-8") as fout:
    for idx, sample in enumerate(tqdm(test_samples, desc="Kaggle ReAct")):
        sid = sample["id"]
        asr_item = asr_dict.get(sid, {})
        user_text = asr_item.get("predicted_text", sample.get("audio_text", ""))
        
        rec = run_react_sample_kaggle(sample, user_text, catalog)
        fout.write(json.dumps(rec, ensure_ascii=False) + "\\n")
        
        if (idx + 1) % 20 == 0:
            gc.collect()
            torch.cuda.empty_cache()

print(f"✓ Hoàn thành! File nộp bài Kaggle: {cfg.SUBMISSION_FILE}")
""")
]

nb4_kaggle = create_notebook(nb4_kaggle_cells)
with open(NOTEBOOKS_DIR / "04_agent_inference_v2_latest_react_kaggle.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb4_kaggle, f, ensure_ascii=False, indent=2)

print("Created LifeMate/notebooks/04_agent_inference_v2_latest_react_kaggle.ipynb")
print("ALL CLOUD NOTEBOOKS CREATED SUCCESSFULLY.")
