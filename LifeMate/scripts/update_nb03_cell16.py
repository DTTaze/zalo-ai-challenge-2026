import json

nb_path = "LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb"
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

cell_16_code = """print(f"Đang nạp mô hình {cfg.BASE_MODEL}...")

# Tối ưu hóa tải model cho Trainer: sử dụng PyTorch SDPA & Native BFloat16 trên GPU L4
model_kwargs = {
    "torch_dtype": cfg.TORCH_DTYPE,
    "attn_implementation": "sdpa",
    "low_cpu_mem_usage": True
}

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
print("✓ Khởi tạo LoRA Adapter thành công!")
"""
nb["cells"][16]["source"] = [l + "\n" for l in cell_16_code.split("\n")[:-1]] + [cell_16_code.split("\n")[-1]]

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print("Updated Cell 16 in 03_agent_train_v2_react_colab.ipynb successfully!")
