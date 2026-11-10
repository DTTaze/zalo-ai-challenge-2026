import json

nb_path = "LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb"
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Cell 4: Dynamic Auto-Detect Config
cell_4_code = """# Tự động nhận diện kiến trúc GPU để tối ưu hóa hiệu năng và tương thích 100%
has_cuda = torch.cuda.is_available()
gpu_cap = torch.cuda.get_device_capability()[0] if has_cuda else 0
is_ampere_or_newer = has_cuda and (gpu_cap >= 8)
total_vram_gb = (torch.cuda.get_device_properties(0).total_memory / (1024**3)) if has_cuda else 0

class Config:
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
    
    # Tự động cấu hình tối ưu theo GPU thực tế:
    if total_vram_gb >= 35: # A100 (40GB / 80GB)
        MAX_SEQ_LENGTH = 4096
        BATCH_SIZE = 4
        GRADIENT_ACCUMULATION_STEPS = 4
    else: # L4 (22GB) hoặc T4 (15GB)
        MAX_SEQ_LENGTH = 3584
        BATCH_SIZE = 1
        GRADIENT_ACCUMULATION_STEPS = 16
        
    LEARNING_RATE = 2e-4
    NUM_EPOCHS = 3
    WARMUP_STEPS = 20
    WEIGHT_DECAY = 0.01
    
    # LoRA Capacity r=32, alpha=64
    LORA_R = 32
    LORA_ALPHA = 64
    LORA_DROPOUT = 0.05
    TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
    
    # Định dạng tính toán tự động tương thích:
    # A100/L4 (Ampere+) -> BFloat16 + TF32
    # T4/V100 (Turing)  -> Float16 (không kích hoạt TF32 để tránh lỗi)
    TORCH_DTYPE = torch.bfloat16 if is_ampere_or_newer else torch.float16
    USE_BF16 = is_ampere_or_newer
    USE_FP16 = not is_ampere_or_newer
    USE_TF32 = is_ampere_or_newer

cfg = Config()
print("=" * 70)
print(f"GPU:          {torch.cuda.get_device_name(0) if has_cuda else 'CPU'} ({total_vram_gb:.1f} GiB VRAM)")
print(f"Precision:    {'BFloat16 + TF32' if cfg.USE_BF16 else 'Float16 (T4)'}")
print(f"Max Seq Len:  {cfg.MAX_SEQ_LENGTH} | LoRA r={cfg.LORA_R}, alpha={cfg.LORA_ALPHA}")
print(f"Batch Size:   {cfg.BATCH_SIZE} x {cfg.GRADIENT_ACCUMULATION_STEPS} = 16 (Effective)")
print(f"Drive Output: {cfg.OUTPUT_DRIVE_DIR}")
print("=" * 70)
"""
nb["cells"][8]["source"] = [l + "\n" for l in cell_4_code.split("\n")[:-1]] + [cell_4_code.split("\n")[-1]]

# Cell 9: Trainer with dynamic precision
cell_9_code = """# Dọn sạch VRAM trước khi huấn luyện
gc.collect()
torch.cuda.empty_cache()

training_args = TrainingArguments(
    output_dir="/content/training_checkpoints",
    per_device_train_batch_size=cfg.BATCH_SIZE,
    gradient_accumulation_steps=cfg.GRADIENT_ACCUMULATION_STEPS,
    learning_rate=cfg.LEARNING_RATE,
    num_train_epochs=cfg.NUM_EPOCHS,
    lr_scheduler_type="cosine",
    warmup_steps=cfg.WARMUP_STEPS,
    weight_decay=cfg.WEIGHT_DECAY,
    logging_steps=10,
    save_strategy="no",
    bf16=cfg.USE_BF16,
    fp16=cfg.USE_FP16,
    tf32=cfg.USE_TF32,
    gradient_checkpointing=True,
    gradient_checkpointing_kwargs={"use_reentrant": False},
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
print(f"Final Train Loss: {train_result.training_loss:.4f}")
"""
nb["cells"][18]["source"] = [l + "\n" for l in cell_9_code.split("\n")[:-1]] + [cell_9_code.split("\n")[-1]]

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print("Updated 03_agent_train_v2_react_colab.ipynb with Universal GPU Auto-Config successfully!")
