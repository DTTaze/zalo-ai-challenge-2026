import json
from pathlib import Path

nb_path = Path("LifeMate/notebooks/experiments/03_agent_train.ipynb")
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Cell 08: Config
new_cell_08_code = '''import os
import torch
from pathlib import Path

class Config:
    DRIVE_ROOT = Path("/content/drive/MyDrive/zaic-2026/lifemate")
    if not DRIVE_ROOT.exists():
        for p in [
            Path("/content/drive/MyDrive/zaic-2026"),
            Path("/content/drive/MyDrive"),
            Path("/content/drive/MyDrive/zaic-2026-datasets-lifemate")
        ]:
            if p.exists():
                DRIVE_ROOT = p
                break

    # Dataset paths
    DATASET_DIR = DRIVE_ROOT / "train+public_test"
    SFT_DATA_PATH = DRIVE_ROOT / "sft_v12" / "train_e1p2_sft.jsonl"
    VAL_DATA_PATH = DRIVE_ROOT / "sft_v12" / "val_e1p2_holdout.jsonl"
    
    # Model
    MODEL_ID = "Qwen/Qwen3.5-4B"
    OUTPUT_LOCAL_DIR = Path("/content/llm_lora_p2")
    OUTPUT_DRIVE_DIR = DRIVE_ROOT / "llm-lora-p2"
    OUTPUT_DRIVE_DIR.mkdir(parents=True, exist_ok=True)
    
    # Training Hyperparameters
    MAX_SEQ_LEN = 4096
    BATCH_SIZE = 1
    GRADIENT_ACCUMULATION_STEPS = 16  # Effective batch size = 16
    LEARNING_RATE = 2e-4
    NUM_EPOCHS = 2
    WARMUP_RATIO = 0.05
    WEIGHT_DECAY = 0.01
    
    # LoRA config
    LORA_R = 32
    LORA_ALPHA = 64
    LORA_DROPOUT = 0.05
    TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]

cfg = Config()
print("=" * 70)
print(f"Base Model:       {cfg.MODEL_ID}")
print(f"SFT Data:         {cfg.SFT_DATA_PATH}")
print(f"Save Checkpoint:  {cfg.OUTPUT_DRIVE_DIR}")
print(f"LoRA Modules:     {cfg.TARGET_MODULES} (r={cfg.LORA_R}, alpha={cfg.LORA_ALPHA})")
print("=" * 70)
'''
nb["cells"][8]["source"] = [new_cell_08_code]

# Cell 12: Load and Prepare Data
new_cell_12_code = '''import json
from pathlib import Path
from torch.utils.data import Dataset

# Kiểm tra nếu chưa có file SFT v12 thì sinh tự động từ script
if not cfg.SFT_DATA_PATH.exists():
    print(f"File {cfg.SFT_DATA_PATH} chưa có trên Drive, đang chuẩn bị dữ liệu SFT...")
    # Tải hoặc chạy script generate dữ liệu
    !python LifeMate/scripts/generate_e1p2_sft_data.py
    cfg.SFT_DATA_PATH = Path("LifeMate/datasets/sft_v12/train_e1p2_sft.jsonl")

with open(cfg.SFT_DATA_PATH, "r", encoding="utf-8") as f:
    sft_records = [json.loads(line) for line in f if line.strip()]

print(f"✓ Đã nạp thành công {len(sft_records)} trajectories SFT chất lượng cao!")
print(f"Ví dụ record 0: ID={sft_records[0]['id']}, số turns={len(sft_records[0]['messages'])}")
'''
nb["cells"][12]["source"] = [new_cell_12_code]

# Cell 14: Tokenizer & PyTorch Dataset with Loss Masking
new_cell_14_code = '''import torch
from transformers import AutoTokenizer

tokenizer = AutoTokenizer.from_pretrained(cfg.MODEL_ID, trust_remote_code=True)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

class NativeToolCallingDataset(Dataset):
    def __init__(self, records, tokenizer, max_len=4096):
        self.records = records
        self.tokenizer = tokenizer
        self.max_len = max_len

    def __len__(self):
        return len(self.records)

    def __getitem__(self, idx):
        rec = self.records[idx]
        msgs = rec["messages"]
        tools = rec.get("tools")
        
        # Áp dụng native chat template của Qwen3.5
        try:
            full_prompt = self.tokenizer.apply_chat_template(
                msgs,
                tools=tools,
                tokenize=False,
                add_generation_prompt=False,
                enable_thinking=False
            )
        except Exception:
            full_prompt = self.tokenizer.apply_chat_template(
                msgs,
                tokenize=False,
                add_generation_prompt=False
            )

        enc = self.tokenizer(
            full_prompt,
            truncation=True,
            max_length=self.max_len,
            padding="max_length",
            return_tensors="pt"
        )
        input_ids = enc["input_ids"][0]
        attention_mask = enc["attention_mask"][0]
        
        # Masking: Chỉ tính loss trên các token của Assistant (<tool_call>...<|im_end|>)
        labels = input_ids.clone()
        # Mặc định mask toàn bộ, sau đó unmask vùng assistant
        im_start_id = self.tokenizer.convert_tokens_to_ids("<|im_start|>")
        im_end_id = self.tokenizer.convert_tokens_to_ids("<|im_end|>")
        assistant_toks = self.tokenizer.encode("assistant", add_special_tokens=False)
        
        labels[:] = -100
        in_assistant = False
        i = 0
        while i < len(input_ids):
            if input_ids[i] == im_start_id:
                if i + 1 + len(assistant_toks) <= len(input_ids) and input_ids[i+1:i+1+len(assistant_toks)].tolist() == assistant_toks:
                    in_assistant = True
                    i += 1 + len(assistant_toks)
                    continue
            if in_assistant:
                if input_ids[i] == im_end_id:
                    labels[i] = input_ids[i]  # tính cả token kết thúc turn
                    in_assistant = False
                else:
                    labels[i] = input_ids[i]
            i += 1

        return {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
            "labels": labels
        }

train_dataset = NativeToolCallingDataset(sft_records, tokenizer, max_len=cfg.MAX_SEQ_LEN)
print(f"✓ Đã khởi tạo NativeToolCallingDataset ({len(train_dataset)} mẫu, max_len={cfg.MAX_SEQ_LEN})")
'''
nb["cells"][14]["source"] = [new_cell_14_code]

# Cell 16: Load Qwen3.5-4B & Setup LoRA
new_cell_16_code = '''import torch
from transformers import AutoModelForCausalLM
from peft import LoraConfig, get_peft_model, TaskType

print(f"Đang nạp {cfg.MODEL_ID} (bfloat16)...")
model = AutoModelForCausalLM.from_pretrained(
    cfg.MODEL_ID,
    torch_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
    device_map="auto",
    trust_remote_code=True
)

lora_config = LoraConfig(
    task_type=TaskType.CAUSAL_LM,
    r=cfg.LORA_R,
    lora_alpha=cfg.LORA_ALPHA,
    lora_dropout=cfg.LORA_DROPOUT,
    target_modules=cfg.TARGET_MODULES,
    bias="none",
)

model = get_peft_model(model, lora_config)
model.print_trainable_parameters()
'''
nb["cells"][16]["source"] = [new_cell_16_code]

# Cell 18: Training Loop
new_cell_18_code = '''from transformers import TrainingArguments, Trainer

training_args = TrainingArguments(
    output_dir=str(cfg.OUTPUT_LOCAL_DIR / "checkpoints"),
    per_device_train_batch_size=cfg.BATCH_SIZE,
    gradient_accumulation_steps=cfg.GRADIENT_ACCUMULATION_STEPS,
    learning_rate=cfg.LEARNING_RATE,
    num_train_epochs=cfg.NUM_EPOCHS,
    warmup_ratio=cfg.WARMUP_RATIO,
    weight_decay=cfg.WEIGHT_DECAY,
    logging_steps=10,
    save_strategy="epoch",
    save_total_limit=2,
    bf16=torch.cuda.is_bf16_supported(),
    fp16=not torch.cuda.is_bf16_supported(),
    gradient_checkpointing=True,
    report_to="none",
)

trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
)

print("🚀 Bắt đầu quá trình huấn luyện Qwen3.5-4B LoRA (llm-lora-p2)...")
trainer.train()
print("✓ Huấn luyện hoàn tất thành công!")
'''
nb["cells"][18]["source"] = [new_cell_18_code]

# Cell 20: Save LoRA Checkpoint to Drive
new_cell_20_code = '''import shutil

cfg.OUTPUT_LOCAL_DIR.mkdir(parents=True, exist_ok=True)
model.save_pretrained(str(cfg.OUTPUT_LOCAL_DIR))
tokenizer.save_pretrained(str(cfg.OUTPUT_LOCAL_DIR))

print(f"Đang đồng bộ llm-lora-p2 sang Google Drive: {cfg.OUTPUT_DRIVE_DIR}...")
for f in cfg.OUTPUT_LOCAL_DIR.glob("*"):
    dest = cfg.OUTPUT_DRIVE_DIR / f.name
    if f.is_file():
        shutil.copy2(f, dest)
        print(f"  + {f.name} ({f.stat().st_size / 1024:.1f} KB)")

print(f"✓ Đã lưu thành công llm-lora-p2 vào Google Drive: {cfg.OUTPUT_DRIVE_DIR}!")
'''
nb["cells"][20]["source"] = [new_cell_20_code]

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, indent=1, ensure_ascii=False)

print(f"✓ Đã nâng cấp thành công {nb_path}!")
