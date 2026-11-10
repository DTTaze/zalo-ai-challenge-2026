import json
from pathlib import Path

nb_path = Path("LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb")
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Update Cell 6 (Config)
cell_6_code = """import os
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
from peft import PeftModel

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
    
    # Mô hình Whisper Large v3 Turbo & LoRA Adapter
    MODEL_ID = "openai/whisper-large-v3-turbo"
    ASR_CHECKPOINT_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/whisper_turbo_lora")
    
    # Thư mục xuất output ASR trên Google Drive
    OUTPUT_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_inference")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    OUTPUT_DRIVE = OUTPUT_DIR / "asr_002_whisper_large_v3_turbo.jsonl"
    OUTPUT_LOCAL = Path("/content/asr_002_whisper_large_v3_turbo.jsonl")
    
    # File alias để tự động kết nối với Agent notebook
    OUTPUT_ALIAS_DRIVE = OUTPUT_DIR / "asr_predictions_turbo.jsonl"
    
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
"""
nb["cells"][6]["source"] = [l + "\n" for l in cell_6_code.split("\n")[:-1]] + [cell_6_code.split("\n")[-1]]

# Update Cell 8 (Model Loader with LoRA check)
cell_8_code = """print(f"Đang nạp mô hình {cfg.MODEL_ID}...")
device = "cuda:0" if torch.cuda.is_available() else "cpu"
torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32

processor = AutoProcessor.from_pretrained(cfg.MODEL_ID)
model = AutoModelForSpeechSeq2Seq.from_pretrained(
    cfg.MODEL_ID,
    torch_dtype=torch_dtype,
    low_cpu_mem_usage=True,
    use_safetensors=True
)

if (cfg.ASR_CHECKPOINT_DIR / "adapter_config.json").exists():
    print(f"Đang nạp Whisper LoRA Adapter từ {cfg.ASR_CHECKPOINT_DIR}...")
    model = PeftModel.from_pretrained(model, str(cfg.ASR_CHECKPOINT_DIR))
    print("✓ Đã nạp thành công Whisper LoRA Adapter!")
else:
    print("ℹ Sử dụng Base Whisper Large-v3-Turbo Pretrained")

model.to(device)
model.eval()

# Ép định dạng ngôn ngữ Tiếng Việt (Vietnamese)
model.generation_config.language = "vietnamese"
model.generation_config.task = "transcribe"
model.generation_config.forced_decoder_ids = processor.get_decoder_prompt_ids(language="vietnamese", task="transcribe")

print("✓ Mô hình Whisper Large-v3-Turbo đã sẵn sàng trên GPU!")
"""
nb["cells"][8]["source"] = [l + "\n" for l in cell_8_code.split("\n")[:-1]] + [cell_8_code.split("\n")[-1]]

# Update Cell 10 (Audio Transcription + Hallucination Cleaner)
cell_10_code = """def clean_asr_hallucinations(text: str) -> str:
    \"\"\"Loại bỏ các cụm từ ảo giác video/youtube thường gặp ở Whisper\"\"\"
    patterns = [
        r"(?i)hãy (like|sub|subscribe|đăng ký).*?kênh.*",
        r"(?i)cảm ơn các bạn đã theo dõi.*",
        r"(?i)hẹn gặp lại các bạn trong.*",
        r"(?i)like và chia sẻ.*",
        r"(?i)chúc các bạn một ngày vui vẻ.*",
        r"(?i)hãy bấm chuông.*"
    ]
    for p in patterns:
        text = re.sub(p, "", text).strip()
    return text

def load_and_resample_audio(audio_path: Path, target_sr=16000):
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
    raw_text = processor.batch_decode(predicted_ids, skip_special_tokens=True)[0]
    return clean_asr_hallucinations(raw_text.strip())

print("Hàm nhận dạng âm thanh & bộ lọc ảo giác đã sẵn sàng.")
"""
nb["cells"][10]["source"] = [l + "\n" for l in cell_10_code.split("\n")[:-1]] + [cell_10_code.split("\n")[-1]]

# Update Cell 12 (Execution & Sync Alias)
cell_12_code = """with open(cfg.TEST_JSONL, "r", encoding="utf-8") as f:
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
    
    line = json.dumps(rec, ensure_ascii=False) + "\n"
    f_local.write(line)
    f_local.flush()
    f_drive.write(line)
    f_drive.flush()
    completed_ids.add(sid)

f_local.close()
f_drive.close()

# Đồng bộ file alias để notebook Agent tự động nhận diện
import shutil
shutil.copy2(cfg.OUTPUT_DRIVE, cfg.OUTPUT_ALIAS_DRIVE)

print(f"\\n✓ HOÀN THÀNH ASR LARGE-V3-TURBO! Kết quả lưu tại:")
print(f"- Cục bộ Colab: {cfg.OUTPUT_LOCAL}")
print(f"- Google Drive: {cfg.OUTPUT_DRIVE}")
print(f"- Drive Alias:  {cfg.OUTPUT_ALIAS_DRIVE}")
"""
nb["cells"][12]["source"] = [l + "\n" for l in cell_12_code.split("\n")[:-1]] + [cell_12_code.split("\n")[-1]]

# Clear outputs
for idx in [6, 8, 10, 12, 14]:
    if idx < len(nb["cells"]):
        nb["cells"][idx]["outputs"] = []
        nb["cells"][idx]["execution_count"] = None

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print("Updated 02_asr_inference_v2_latest_turbo_colab.ipynb successfully!")
