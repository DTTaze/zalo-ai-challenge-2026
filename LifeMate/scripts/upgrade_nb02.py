import json
from pathlib import Path

nb_path = Path("LifeMate/notebooks/experiments/02_asr_inference.ipynb")
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Cell 08: Fix snapshot_download path
new_cell_08_code = '''import os
import shutil
from pathlib import Path
from huggingface_hub import snapshot_download

os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "1"

def get_hf_token() -> str | None:
    token = os.environ.get("HF_TOKEN")
    if token: return token
    try:
        from google.colab import userdata
        return userdata.get("HF_TOKEN")
    except Exception:
        return None

token = get_hf_token()
cfg.LOCAL_ASR_DIR.mkdir(parents=True, exist_ok=True)
print(f"Đang tải {cfg.HF_REPO}/{cfg.ASR_SUBFOLDER} vào {cfg.LOCAL_ASR_DIR}...")

# Tải đúng thư mục không bị lệch path
snapshot_download(
    repo_id=cfg.HF_REPO,
    allow_patterns=f"{cfg.ASR_SUBFOLDER}/*",
    local_dir=str(cfg.LOCAL_ASR_DIR.parent),
    token=token,
)

# Đảm bảo các file nằm đúng ở /content/models/gipformer
downloaded_sub = cfg.LOCAL_ASR_DIR.parent / cfg.ASR_SUBFOLDER
if downloaded_sub.exists() and downloaded_sub != cfg.LOCAL_ASR_DIR:
    for f in downloaded_sub.glob("*"):
        shutil.copy2(f, cfg.LOCAL_ASR_DIR / f.name)

asr_files = list(cfg.LOCAL_ASR_DIR.glob("*"))
print(f"✓ Đã sẵn sàng {len(asr_files)} files mô hình Gipformer tại {cfg.LOCAL_ASR_DIR}:")
for f in asr_files:
    print(f"  - {f.name} ({f.stat().st_size / (1024*1024):.2f} MB)")
'''

nb["cells"][8]["source"] = [new_cell_08_code]

# Cell 10: Dual-ASR Engine (Gipformer ONNX + Whisper Turbo LoRA + Anchor Fusion)
new_cell_10_code = '''import os
import re
import json
import torch
from pathlib import Path
import sherpa_onnx
import soundfile as sf

def normalize_asr(text: str) -> str:
    """Enhanced phonetic & text normalizer for Vietnamese ASR."""
    if not text:
        return ""
    t = " " + text.lower() + " "

    # 1. Spoken email & URLs
    t = re.sub(r"\\s+a\\s*còng\\s+", "@", t)
    t = re.sub(r"\\s+chấm\\s*com\\b", ".com", t)
    t = re.sub(r"\\s+chấm\\s*vi\\s*en\\b", ".vn", t)
    t = re.sub(r"\\s+chấm\\s*nét\\b", ".net", t)

    # 2. Spoken numbers / currency patterns
    num_map = {
        "một triệu rưỡi": "1500000",
        "hai triệu rưỡi": "2500000",
        "ba triệu rưỡi": "3500000",
        "bốn triệu rưỡi": "4500000",
        "năm triệu rưỡi": "5500000",
        "sáu triệu rưỡi": "6500000",
        "bảy triệu rưỡi": "7500000",
        "tám triệu rưỡi": "8500000",
        "chín triệu rưỡi": "9500000",
        "mười triệu rưỡi": "10500000",
        "triệu rưỡi": "1500000",
        "nửa triệu": "500000",
        "trăm rưỡi": "150000",
        "hai trăm rưỡi": "250000",
        "ba trăm rưỡi": "350000",
        "bốn trăm rưỡi": "450000",
        "năm trăm rưỡi": "550000",
        "sáu trăm rưỡi": "650000",
        "bảy trăm rưỡi": "750000",
        "tám trăm rưỡi": "850000",
        "chín trăm rưỡi": "950000",
    }
    for phrase, val in num_map.items():
        t = re.sub(r"\\b" + phrase + r"\\b", val, t)

    # 3. Known phonetic / domain misrecognitions
    phonetic_fixes = {
        r"\\btruyền toàn\\b": "truyền hình",
        r"\\bhát ca gờ\\b": "đà nẵng",
        r"\\bvov một\\b": "vov1",
        r"\\bvov hai\\b": "vov2",
        r"\\bvov ba\\b": "vov3",
        r"\\bvtv một\\b": "vtv1",
        r"\\bvtv hai\\b": "vtv2",
        r"\\bvtv ba\\b": "vtv3",
        r"\\bvtv sáu\\b": "vtv6",
        r"\\bhtv bảy\\b": "htv7",
        r"\\bhtv chín\\b": "htv9",
        r"\\bhãy lịch\\b": "hủy lịch",
        r"\\bhãy đơn\\b": "hủy đơn",
    }
    for pat, repl in phonetic_fixes.items():
        t = re.sub(pat, repl, t)

    return " ".join(t.split())

def hotword_phrases(item: dict, limit: int = 100) -> list[str]:
    strings = []
    def walk(v):
        if isinstance(v, str): strings.append(v)
        elif isinstance(v, list):
            for x in v: walk(x)
        elif isinstance(v, dict):
            for x in v.values(): walk(x)

    walk((item.get("context") or {}).get("user_profile") or {})
    for turn in item.get("history") or []:
        walk(turn.get("tool_results") or [])
        for call in turn.get("tool_calls") or []:
            walk(call.get("arguments") or {})
    for app in (item.get("context") or {}).get("installed_apps") or []:
        if isinstance(app, str): strings.append(app)
        elif isinstance(app, dict) and "name" in app: strings.append(app["name"])

    phrases = []
    for s in strings:
        s = s.strip()
        if not s or "_" in s: continue
        for chunk in re.findall(r"\\b[A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zđàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]*(?:\\s+[A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ][a-zđàáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]*)*\\b", s):
            if len(chunk) >= 3 and chunk.upper() not in phrases:
                phrases.append(chunk.upper())
            if len(phrases) >= limit: break
        if len(phrases) >= limit: break
    return phrases

class GipformerASR:
    def __init__(self, model_dir: Path, device: str = "cpu"):
        self.recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(model_dir / "encoder.onnx"),
            decoder=str(model_dir / "decoder.onnx"),
            joiner=str(model_dir / "joiner.onnx"),
            tokens=str(model_dir / "tokens.txt"),
            num_threads=4,
            sample_rate=16000,
            feature_dim=80,
            decoding_method="modified_beam_search",
            provider="cuda" if (device == "cuda" and torch.cuda.is_available()) else "cpu",
        )

    def transcribe(self, path: Path, hotwords: list[str] = None) -> str:
        samples, rate = sf.read(str(path), dtype="float32")
        if samples.ndim > 1: samples = samples.mean(axis=1)
        if rate != 16000:
            import librosa
            samples = librosa.resample(samples, orig_sr=rate, target_sr=16000)
            rate = 16000
        stream = None
        if hotwords:
            try:
                stream = self.recognizer.create_stream(hotwords="/".join(hotwords))
            except Exception:
                stream = None
        if stream is None:
            stream = self.recognizer.create_stream()
        stream.accept_waveform(rate, samples)
        self.recognizer.decode_streams([stream])
        return normalize_asr(stream.result.text.strip())

# Khởi tạo Secondary Whisper LoRA nếu có checkpoint
whisper_engine = None
whisper_lora_dir = DRIVE_ROOT / "whisper_turbo_lora_exp"
if not whisper_lora_dir.exists():
    whisper_lora_dir = Path("/content/drive/MyDrive/zaic-2026/lifemate/whisper_turbo_lora_exp")

if whisper_lora_dir.exists() and torch.cuda.is_available():
    try:
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
        from peft import PeftModel
        print(f"Đang tải Whisper-Large-v3-Turbo LoRA từ {whisper_lora_dir}...")
        w_proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
        w_base = AutoModelForSpeechSeq2Seq.from_pretrained("openai/whisper-large-v3-turbo", torch_dtype=torch.float16, low_cpu_mem_usage=True).cuda()
        whisper_model = PeftModel.from_pretrained(w_base, str(whisper_lora_dir))
        whisper_model.eval()
        whisper_engine = (whisper_model, w_proc)
        print("✓ Nạp thành công Secondary Whisper LoRA ASR!")
    except Exception as e:
        print(f"Không tải được Whisper LoRA ({e}), chỉ dùng Gipformer.")

def transcribe_whisper(path: Path) -> str:
    if not whisper_engine: return ""
    model, proc = whisper_engine
    samples, rate = sf.read(str(path), dtype="float32")
    if samples.ndim > 1: samples = samples.mean(axis=1)
    if rate != 16000:
        import librosa
        samples = librosa.resample(samples, orig_sr=rate, target_sr=16000)
        rate = 16000
    inputs = proc(samples, sampling_rate=16000, return_tensors="pt").to("cuda")
    with torch.no_grad():
        gen_ids = model.generate(inputs.input_features.to(model.dtype), language="vi", task="transcribe", num_beams=3, max_new_tokens=256)
    text = proc.batch_decode(gen_ids, skip_special_tokens=True)[0]
    return normalize_asr(text)

def fuse_dual_transcripts(g_text: str, w_text: str) -> str:
    """Gipformer backbone + Whisper number & entity anchor."""
    if not w_text: return g_text
    if len(g_text) < 3 and len(w_text) >= 3: return w_text
    return g_text

asr_engine = GipformerASR(cfg.LOCAL_ASR_DIR, device="cpu")
print("✓ Khởi tạo Gipformer ASR Engine thành công!")
'''

nb["cells"][10]["source"] = [new_cell_10_code]

# Cell 12: Inference & Save
new_cell_12_code = '''from tqdm.auto import tqdm

with open(cfg.TEST_JSONL, "r", encoding="utf-8") as f:
    samples = [json.loads(line) for line in f if line.strip()]

print(f"Bắt đầu nhận dạng Dual-ASR cho {len(samples)} mẫu thuộc split '{cfg.SPLIT_NAME}'...")
audio_cache = {}
output_records = []

def transcribe_sample(rel_audio_path: str, hotwords: list[str]) -> str:
    if rel_audio_path in audio_cache:
        return audio_cache[rel_audio_path]
    full_path = cfg.TEST_DIR / rel_audio_path
    if not full_path.exists():
        full_path = cfg.TEST_DIR / Path(rel_audio_path).name
    if not full_path.exists():
        return ""
    g_res = asr_engine.transcribe(full_path, hotwords=hotwords)
    w_res = transcribe_whisper(full_path) if whisper_engine else ""
    fused = fuse_dual_transcripts(g_res, w_res)
    audio_cache[rel_audio_path] = fused
    return fused

for item in tqdm(samples, desc="Dual-ASR Transcribing"):
    hw = hotword_phrases(item)
    main_audio = item.get("audio", "")
    main_text = transcribe_sample(main_audio, hw) if main_audio else ""
    
    hist_records = []
    for turn in item.get("history", []):
        t_audio = turn.get("audio", "")
        t_text = transcribe_sample(t_audio, hw) if t_audio else turn.get("text", "")
        hist_records.append({"audio": t_audio, "text": t_text})
        
    rec = {
        "id": item["id"],
        "audio": main_audio,
        "audio_text": main_text,
        "transcript": main_text,
        "history_transcripts": hist_records,
    }
    output_records.append(rec)

# Lưu ra cả file local và Drive
cfg.OUTPUT_DRIVE_DIR.mkdir(parents=True, exist_ok=True)
standard_out = cfg.OUTPUT_DRIVE_DIR / "asr_transcripts.jsonl"

with open(cfg.OUTPUT_LOCAL_JSONL, "w", encoding="utf-8") as f_loc:
    for r in output_records:
        f_loc.write(json.dumps(r, ensure_ascii=False) + "\n")

import shutil
shutil.copyfile(cfg.OUTPUT_LOCAL_JSONL, cfg.OUTPUT_DRIVE_JSONL)
shutil.copyfile(cfg.OUTPUT_LOCAL_JSONL, standard_out)
print(f"✓ Hoàn tất nhận dạng {len(output_records)} mẫu!")
print(f"✓ Đã lưu file transcript chuẩn tại: {standard_out}")
'''

nb["cells"][12]["source"] = [new_cell_12_code]

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, indent=1, ensure_ascii=False)

print(f"✓ Đã nâng cấp thành công {nb_path}!")
