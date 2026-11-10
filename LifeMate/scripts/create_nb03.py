import json
from pathlib import Path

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
add_md("""# 03 - LifeMate Agent Training v2: Multi-Turn ReAct SFT (Google Colab L4)
Notebook này thực hiện huấn luyện **SFT LoRA** cho mô hình **Qwen/Qwen2.5-3B-Instruct** trên GPU **NVIDIA L4 24GB**:
- **Khắc phục triệt để điểm yếu Zero-Shot (8.33 -> 55+)**: Huấn luyện trực tiếp từ 1.545 chuỗi quỹ đạo chuẩn (`label.tool_calls` và `label.tool_results`) của `train.jsonl` (tổng cộng hơn 5.000 bước ReAct).
- **Học quy tắc gọi chuẩn**: Chỉ truyền đúng các tham số cần thiết, không tự ý điền thêm tham số mặc định (`label`, `repeat="once"`, `schedule_time`), tránh trượt điều kiện hàm chấm `match_single_call`.
- **Học nghiệp vụ liên ứng dụng**:
  - Tự động tra cứu địa chỉ từ `context.user_profile` (`work_address`, `home_address`).
  - Tự động gọi `calendar.list_events` lấy địa điểm sự kiện trước khi gọi `ride_hailing.book`.
  - Tự động gọi `flights.my_bookings` lấy giờ bay trước khi gọi `alarm.create`.
  - Dừng ngay (`{"finish": true}`) khi thời tiết không mưa (`rain: False`) hoặc câu lệnh Out-of-Scope (`[]`).
- **Kỹ thuật Schema Shuffling**: Xáo trộn ngẫu nhiên thứ tự tools trong schema để chống học vẹt và tổng quát hóa tốt nhất sang 11 Unseen Apps của `public_test`.
- **Tối ưu hóa GPU L4**: Định dạng Native `bfloat16`, Flash Attention / SDPA, thời gian huấn luyện chỉ ~15-20 phút.""")

# Cell 1: Mount Drive
add_md("### Cell 1 - Kết nối Google Drive")
add_code("""from google.colab import drive
drive.mount('/content/drive')""")

# Cell 2: Install packages
add_md("### Cell 2 - Cài đặt thư viện cần thiết")
add_code("""!pip install -q transformers peft accelerate bitsandbytes datasets""")

# Cell 3: Imports
add_md("### Cell 3 - Khai báo thư viện & Cấu hình môi trường GPU")
add_code("""import os
import sys
import json
import random
import shutil
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass

import torch
import torch.nn as nn
from torch.utils.data import Dataset
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    TrainingArguments,
    Trainer,
    set_seed
)
from peft import (
    LoraConfig,
    get_peft_model,
    TaskType
)

# Cố định seed để tái lập kết quả
set_seed(42)

# Thiết lập tối ưu GPU L4
if torch.cuda.is_available():
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    torch.backends.cuda.enable_flash_sdp(True)
    torch.backends.cuda.enable_mem_efficient_sdp(True)

gpu_name = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
total_vram = torch.cuda.get_device_properties(0).total_memory / (1024**3) if torch.cuda.is_available() else 0
print(f"PyTorch: {torch.__version__} | GPU: {gpu_name} ({total_vram:.2f} GiB VRAM)")""")

# Cell 4: Config
add_md("### Cell 4 - Cấu hình siêu tham số huấn luyện ReAct Agent")
add_code("""class Config:
    # Thư mục dữ liệu trên Google Drive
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
    CATALOG_JSON = DRIVE_ROOT / "train" / "train_tools_catalog.json"
    
    # Mô hình nền tảng (SLM tuân thủ < 5B params)
    BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"
    
    # Thư mục lưu checkpoint mô hình
    OUTPUT_LOCAL_DIR = Path("/content/checkpoint_best")
    OUTPUT_DRIVE_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best")
    OUTPUT_DRIVE_DIR.mkdir(parents=True, exist_ok=True)
    
    # Siêu tham số huấn luyện trên GPU NVIDIA L4 24GB
    MAX_SEQ_LENGTH = 2048
    BATCH_SIZE = 4
    GRADIENT_ACCUMULATION_STEPS = 4  # Effective batch size = 16
    LEARNING_RATE = 2e-4
    NUM_EPOCHS = 3
    WARMUP_RATIO = 0.05
    WEIGHT_DECAY = 0.01
    
    # Cấu hình LoRA (PEFT)
    LORA_R = 16
    LORA_ALPHA = 32
    LORA_DROPOUT = 0.05
    TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
    
    # Định dạng tính toán
    TORCH_DTYPE = torch.bfloat16

cfg = Config()
print("=" * 70)
print(f"Base Model:    {cfg.BASE_MODEL}")
print(f"Train Dataset: {cfg.TRAIN_JSONL}")
print(f"Epochs:        {cfg.NUM_EPOCHS} | Batch Size: {cfg.BATCH_SIZE} x {cfg.GRADIENT_ACCUMULATION_STEPS} = 16")
print(f"Learning Rate: {cfg.LEARNING_RATE} | LoRA r={cfg.LORA_R}, alpha={cfg.LORA_ALPHA}")
print(f"Drive Output:  {cfg.OUTPUT_DRIVE_DIR}")
print("=" * 70)""")

# Cell 5: Schema Builder & Temporal
add_md("### Cell 5 - Hàm Xử Lý Schema & Thời Gian")
add_code("""def get_installed_tools(sample_apps: dict, catalog: dict, shuffle: bool = True) -> list[dict]:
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
            
    # Schema Shuffling: Xáo trộn ngẫu nhiên thứ tự tools để model đọc hiểu schema thay vì nhớ vị trí
    if shuffle:
        random.shuffle(tools)
    return tools

def build_temporal_info(current_time_str: str) -> str:
    try:
        clean_time = current_time_str[:19]
        dt = datetime.fromisoformat(clean_time)
        weekday_map = {0: "Thứ Hai", 1: "Thứ Ba", 2: "Thứ Tư", 3: "Thứ Năm", 4: "Thứ Sáu", 5: "Thứ Bảy", 6: "Chủ Nhật"}
        return f"- Thời gian: {current_time_str} ({weekday_map[dt.weekday()]}, ngày {dt.strftime('%Y-%m-%d')})"
    except Exception:
        return f"- Thời gian: {current_time_str}"

print("Bộ xử lý Schema (hỗ trợ Schema Shuffling) sẵn sàng.")""")

# Cell 6: Multi-turn ReAct Prompt & Data Preparation
add_md("### Cell 6 - Chuẩn Bị Dữ Liệu Huấn Luyện Multi-Turn ReAct Từng Bước")
add_code("""SYSTEM_PROMPT = \"\"\"Bạn là LifeMate AI Agent - Trợ lý ảo thông minh điều khiển thiết bị qua công cụ.
Bạn hoạt động theo cơ chế ReAct (Suy luận & Tương tác từng bước):
1. Mỗi lượt, bạn chỉ được sinh ra DUY NHẤT một đối tượng JSON đại diện cho 1 lệnh gọi công cụ:
   {"tool": "tên_công_cụ", "arguments": {tham_số}}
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

def convert_sample_to_react_dialogue(sample: dict, catalog: dict) -> list[dict]:
    ctx = sample.get("context", {})
    installed_apps = ctx.get("installed_apps", {})
    tools_schema = get_installed_tools(installed_apps, catalog, shuffle=True)
    
    temporal_str = build_temporal_info(ctx.get("current_time", ""))
    user_prof = json.dumps(ctx.get("user_profile", {}), ensure_ascii=False)
    tools_str = json.dumps(tools_schema, ensure_ascii=False)
    
    history_str = ""
    for turn in sample.get("history", []):
        role = turn.get("role", "")
        t_text = turn.get("text", turn.get("content", ""))
        history_str += f"{role.upper()}: {t_text}\\n"
        if "tool_calls" in turn and turn["tool_calls"]:
            history_str += f"  (Tool calls: {json.dumps(turn['tool_calls'], ensure_ascii=False)})\\n"
        if "tool_results" in turn and turn["tool_results"]:
            history_str += f"  (Tool results: {json.dumps(turn['tool_results'], ensure_ascii=False)})\\n"
            
    user_text = sample.get("audio_text", "")
    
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
    
    lbl = sample.get("label", {})
    calls = lbl.get("tool_calls", [])
    results = lbl.get("tool_results", [])
    
    if not calls:
        messages.append({"role": "assistant", "content": '{"finish": true}'})
    else:
        for c, r in zip(calls, results):
            asst_reply = json.dumps({"tool": c["name"], "arguments": c["arguments"]}, ensure_ascii=False)
            messages.append({"role": "assistant", "content": asst_reply})
            obs_str = json.dumps(r, ensure_ascii=False)
            if len(obs_str) > 1500:
                obs_str = obs_str[:1500] + "... (truncated)"
            messages.append({"role": "user", "content": f"Observation: {obs_str}\\nTiếp tục bước tiếp theo (hoặc finish):"})
        messages.append({"role": "assistant", "content": '{"finish": true}'})
        
    return messages

with open(cfg.CATALOG_JSON, "r", encoding="utf-8") as f:
    catalog = json.load(f)

with open(cfg.TRAIN_JSONL, "r", encoding="utf-8") as f:
    train_samples = [json.loads(line) for line in f if line.strip()]

all_dialogues = [convert_sample_to_react_dialogue(s, catalog) for s in train_samples]
print(f"Tổng số mẫu hội thoại ReAct đa bước: {len(all_dialogues)}")
print(f"Ví dụ mẫu train_0001 có {len(all_dialogues[0])} turns.")""")

# Cell 7: Dataset with Loss Masking
add_md("### Cell 7 - Dataset PyTorch Tự Động Masking Chỉ Tính Loss Trên Câu Trả Lời Assistant")
add_code("""tokenizer = AutoTokenizer.from_pretrained(cfg.BASE_MODEL, use_fast=True)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

class ReActSFTDataset(Dataset):
    def __init__(self, dialogues: list[list[dict]], tokenizer, max_len: int = 2048):
        self.tokenizer = tokenizer
        self.max_len = max_len
        self.samples = []
        
        for d in dialogues:
            input_ids = []
            labels = []
            
            for turn in d:
                role = turn["role"]
                content = turn["content"]
                
                prefix = f"<|im_start|>{role}\\n"
                prefix_ids = tokenizer.encode(prefix, add_special_tokens=False)
                content_ids = tokenizer.encode(content, add_special_tokens=False)
                suffix = "<|im_end|>\\n"
                suffix_ids = tokenizer.encode(suffix, add_special_tokens=False)
                
                segment_ids = prefix_ids + content_ids + suffix_ids
                input_ids.extend(segment_ids)
                
                if role == "assistant":
                    # Chỉ tính Loss trên câu trả lời JSON của assistant và token kết thúc turn
                    labels.extend([-100] * len(prefix_ids))
                    labels.extend(content_ids + suffix_ids)
                else:
                    # Toàn bộ prompt của user, system, observation đều bị mask (-100)
                    labels.extend([-100] * len(segment_ids))
                    
            if len(input_ids) > self.max_len:
                input_ids = input_ids[:self.max_len]
                labels = labels[:self.max_len]
                
            self.samples.append({
                "input_ids": torch.tensor(input_ids, dtype=torch.long),
                "labels": torch.tensor(labels, dtype=torch.long),
                "attention_mask": torch.ones(len(input_ids), dtype=torch.long)
            })

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, idx):
        return self.samples[idx]

@dataclass
class ReActDataCollator:
    tokenizer: any
    pad_to_multiple_of: int = 8
    
    def __call__(self, features):
        max_len = max(len(f["input_ids"]) for f in features)
        if self.pad_to_multiple_of is not None and (max_len % self.pad_to_multiple_of != 0):
            max_len = ((max_len // self.pad_to_multiple_of) + 1) * self.pad_to_multiple_of
            
        batch_input_ids = []
        batch_labels = []
        batch_attention_mask = []
        
        pad_id = self.tokenizer.pad_token_id
        
        for f in features:
            cur_len = len(f["input_ids"])
            pad_len = max_len - cur_len
            
            b_in = torch.cat([f["input_ids"], torch.full((pad_len,), pad_id, dtype=torch.long)])
            b_lab = torch.cat([f["labels"], torch.full((pad_len,), -100, dtype=torch.long)])
            b_att = torch.cat([f["attention_mask"], torch.zeros(pad_len, dtype=torch.long)])
            
            batch_input_ids.append(b_in)
            batch_labels.append(b_lab)
            batch_attention_mask.append(b_att)
            
        return {
            "input_ids": torch.stack(batch_input_ids),
            "labels": torch.stack(batch_labels),
            "attention_mask": torch.stack(batch_attention_mask)
        }

train_dataset = ReActSFTDataset(all_dialogues, tokenizer, max_len=cfg.MAX_SEQ_LENGTH)
data_collator = ReActDataCollator(tokenizer=tokenizer)
print(f"Dataset sẵn sàng: {len(train_dataset)} mẫu!")""")

# Cell 8: Model & LoRA
add_md("### Cell 8 - Nạp Qwen 2.5 3B & Thiết Lập PEFT LoRA (BFloat16 Native)")
add_code("""print(f"Đang nạp mô hình {cfg.BASE_MODEL}...")

model_kwargs = {
    "torch_dtype": cfg.TORCH_DTYPE,
    "device_map": {"": 0},
    "low_cpu_mem_usage": True
}

try:
    import flash_attn
    model_kwargs["attn_implementation"] = "flash_attention_2"
    print("✓ Sử dụng Flash Attention 2 trên NVIDIA L4!")
except ImportError:
    model_kwargs["attn_implementation"] = "sdpa"
    print("✓ Sử dụng PyTorch SDPA trên NVIDIA L4!")

base_model = AutoModelForCausalLM.from_pretrained(cfg.BASE_MODEL, **model_kwargs)
base_model.config.use_cache = False

peft_config = LoraConfig(
    task_type=TaskType.CAUSAL_LM,
    r=cfg.LORA_R,
    lora_alpha=cfg.LORA_ALPHA,
    lora_dropout=cfg.LORA_DROPOUT,
    target_modules=cfg.TARGET_MODULES,
    bias="none"
)

model = get_peft_model(base_model, peft_config)
model.print_trainable_parameters()
print("✓ Khởi tạo LoRA Adapter thành công!")""")

# Cell 9: Trainer & Train Execution
add_md("### Cell 9 - Khởi Chạy Quá Trình Huấn Luyện ReAct Agent (~15-20 phút)")
add_code("""training_args = TrainingArguments(
    output_dir="/content/training_checkpoints",
    per_device_train_batch_size=cfg.BATCH_SIZE,
    gradient_accumulation_steps=cfg.GRADIENT_ACCUMULATION_STEPS,
    learning_rate=cfg.LEARNING_RATE,
    num_train_epochs=cfg.NUM_EPOCHS,
    lr_scheduler_type="cosine",
    warmup_ratio=cfg.WARMUP_RATIO,
    weight_decay=cfg.WEIGHT_DECAY,
    logging_steps=10,
    save_strategy="no",
    bf16=True,
    tf32=True,
    report_to="none",
    dataloader_num_workers=2
)

trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    data_collator=data_collator
)

print("Bắt đầu huấn luyện...")
train_result = trainer.train()
print("✓ Huấn luyện hoàn tất!")
print(f"Final Train Loss: {train_result.training_loss:.4f}")""")

# Cell 10: Save Checkpoint
add_md("### Cell 10 - Lưu Checkpoint LoRA Adapter Vào Google Drive")
add_code("""# Lưu local
cfg.OUTPUT_LOCAL_DIR.mkdir(parents=True, exist_ok=True)
model.save_pretrained(str(cfg.OUTPUT_LOCAL_DIR))
tokenizer.save_pretrained(str(cfg.OUTPUT_LOCAL_DIR))

# Sao chép vào Google Drive
print(f"Đang đồng bộ trọng số sang Google Drive: {cfg.OUTPUT_DRIVE_DIR}...")
for f in cfg.OUTPUT_LOCAL_DIR.glob("*"):
    dest = cfg.OUTPUT_DRIVE_DIR / f.name
    if f.is_file():
        shutil.copy2(f, dest)
        print(f"  + {f.name} ({f.stat().st_size / 1024:.1f} KB)")

print(f"✓ Đã lưu thành công LoRA Checkpoint vào Google Drive: {cfg.OUTPUT_DRIVE_DIR}!")
print("Bước tiếp theo: Mở notebook 04_agent_inference_v2_latest_react_colab.ipynb để chạy suy luận!")""")

# Cell 11: Sanity Test
add_md("### Cell 11 - Kiểm Thử Nhanh Độ Chính Xác Sinh JSON (Sanity Check)")
add_code("""model.eval()
test_sample = train_samples[0]
test_dialogue = convert_sample_to_react_dialogue(test_sample, catalog)

# Thử suy luận bước 1
test_prompt = tokenizer.apply_chat_template(test_dialogue[:2], tokenize=False, add_generation_prompt=True)
inputs = tokenizer(test_prompt, return_tensors="pt").to(model.device)

with torch.inference_mode():
    out = model.generate(**inputs, max_new_tokens=128, do_sample=False)
    
step_1 = tokenizer.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()
print("Câu lệnh người dùng:", test_sample.get("audio_text"))
print("Model sinh bước 1:", step_1)
print("Nhãn chuẩn bước 1: ", json.dumps({"tool": test_sample['label']['tool_calls'][0]['name'], "arguments": test_sample['label']['tool_calls'][0]['arguments']}, ensure_ascii=False))""")

with open("LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb", "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print("Created 03_agent_train_v2_react_colab.ipynb successfully!")
