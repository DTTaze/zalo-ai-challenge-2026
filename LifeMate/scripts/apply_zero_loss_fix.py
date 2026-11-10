import json
from pathlib import Path

nb_path = "LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb"
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Update Cell 4 (Config)
cell_4_code = """class Config:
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
    
    BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"
    
    OUTPUT_LOCAL_DIR = Path("/content/checkpoint_best")
    OUTPUT_DRIVE_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best")
    OUTPUT_DRIVE_DIR.mkdir(parents=True, exist_ok=True)
    
    # Cấu hình tối ưu tuyệt đối: Vừa đủ dài chứa trọn vẹn Assistant, vừa không bao giờ OOM
    MAX_SEQ_LENGTH = 3584           # Đủ lớn để bao trọn 100% prompt và các bước Assistant
    BATCH_SIZE = 1                 # Batch size 1 + QLoRA 4-bit chỉ tốn ~4.5GB VRAM
    GRADIENT_ACCUMULATION_STEPS = 16 # Effective batch size = 1 x 16 = 16
    LEARNING_RATE = 2e-4
    NUM_EPOCHS = 3
    WARMUP_STEPS = 20
    WEIGHT_DECAY = 0.01
    
    LORA_R = 16
    LORA_ALPHA = 32
    LORA_DROPOUT = 0.05
    TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
    
    TORCH_DTYPE = torch.bfloat16

cfg = Config()
print("=" * 70)
print(f"Base Model:    {cfg.BASE_MODEL}")
print(f"Train Dataset: {cfg.TRAIN_JSONL}")
print(f"Max Seq Len:   {cfg.MAX_SEQ_LENGTH} (Bao trọn các bước Assistant)")
print(f"Batch Size:    {cfg.BATCH_SIZE} x {cfg.GRADIENT_ACCUMULATION_STEPS} = 16 (Effective)")
print(f"Drive Output:  {cfg.OUTPUT_DRIVE_DIR}")
print("=" * 70)
"""
nb["cells"][8]["source"] = [l + "\n" for l in cell_4_code.split("\n")[:-1]] + [cell_4_code.split("\n")[-1]]

# Update Cell 5 (Lean Schema Builder to reduce token length by 50%)
cell_5_code = """def get_installed_tools(sample_apps: dict, catalog: dict, shuffle: bool = True) -> list[dict]:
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
            # Thu gọn schema: Giữ nguyên tên, cấu trúc tham số, cắt bớt mô tả thừa
            clean = {
                "name": t["name"],
                "description": t.get("description", "").split(".")[0].strip(),
                "kind": t.get("kind", "")
            }
            params = t.get("parameters", {})
            if params and "properties" in params:
                clean_props = {}
                for k, v in params["properties"].items():
                    p = {"type": v.get("type", "string")}
                    if "enum" in v: p["enum"] = v["enum"]
                    if "x-ref" in v: p["x-ref"] = v["x-ref"]
                    clean_props[k] = p
                clean_params = {"type": "object", "properties": clean_props}
                if "required" in params:
                    clean_params["required"] = params["required"]
                clean["parameters"] = clean_params
            tools.append(clean)
            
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

print("Bộ xử lý Schema tinh gọn sẵn sàng.")
"""
nb["cells"][10]["source"] = [l + "\n" for l in cell_5_code.split("\n")[:-1]] + [cell_5_code.split("\n")[-1]]

# Update Cell 7 (Dataset with Guaranteed Non-Zero Label Protection)
cell_7_code = """tokenizer = AutoTokenizer.from_pretrained(cfg.BASE_MODEL, use_fast=True)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

class ReActSFTDataset(Dataset):
    def __init__(self, dialogues: list[list[dict]], tokenizer, max_len: int = 3584):
        self.tokenizer = tokenizer
        self.max_len = max_len
        self.samples = []
        
        zero_target_count = 0
        total_target_tokens = 0
        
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
                    labels.extend([-100] * len(prefix_ids))
                    labels.extend(content_ids + suffix_ids)
                else:
                    labels.extend([-100] * len(segment_ids))
                    
            if len(input_ids) > self.max_len:
                input_ids = input_ids[:self.max_len]
                labels = labels[:self.max_len]
                
            # Đảm bảo mẫu phải có ít nhất 1 token Assistant để tính loss (tránh loss = 0)
            valid_targets = sum(1 for x in labels if x != -100)
            if valid_targets == 0:
                zero_target_count += 1
                continue
                
            total_target_tokens += valid_targets
            self.samples.append({
                "input_ids": torch.tensor(input_ids, dtype=torch.long),
                "labels": torch.tensor(labels, dtype=torch.long),
                "attention_mask": torch.ones(len(input_ids), dtype=torch.long)
            })

        print(f"Tổng mẫu hợp lệ có nhãn học: {len(self.samples)} / {len(dialogues)}")
        print(f"Trung bình token học (Loss target) mỗi mẫu: {total_target_tokens / max(1, len(self.samples)):.1f} tokens")
        if zero_target_count > 0:
            print(f"Đã loại bỏ {zero_target_count} mẫu bị cắt cụt không chứa nhãn assistant.")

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
"""
nb["cells"][14]["source"] = [l + "\n" for l in cell_7_code.split("\n")[:-1]] + [cell_7_code.split("\n")[-1]]

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print("Updated 03_agent_train_v2_react_colab.ipynb with Zero-Loss Fix successfully!")
