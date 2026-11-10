import json

# Update 03_agent_train_v2_react_colab.ipynb
nb3_path = "LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb"
with open(nb3_path, "r", encoding="utf-8") as f:
    nb3 = json.load(f)

# Cell 2 (pip)
nb3["cells"][4]["source"] = [
    "!pip uninstall -y -q torchao\n",
    "!pip install -q transformers peft accelerate bitsandbytes datasets\n"
]

# Cell 8 (model)
cell_8_code = """print(f"Đang nạp mô hình {cfg.BASE_MODEL}...")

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

# Vá lỗi xung đột phiên bản torchao trong PEFT trên Google Colab
try:
    import peft.import_utils
    peft.import_utils.is_torchao_available = lambda: False
except Exception:
    pass

model = get_peft_model(base_model, peft_config)
model.print_trainable_parameters()
print("✓ Khởi tạo LoRA Adapter thành công!")
"""
nb3["cells"][16]["source"] = [l + "\n" for l in cell_8_code.split("\n")[:-1]] + [cell_8_code.split("\n")[-1]]

with open(nb3_path, "w", encoding="utf-8") as f:
    json.dump(nb3, f, ensure_ascii=False, indent=2)

print("Updated 03_agent_train_v2_react_colab.ipynb successfully!")

# Update 01_asr_train_v2_turbo_colab.ipynb
nb1_path = "LifeMate/notebooks/01_asr_train_v2_turbo_colab.ipynb"
with open(nb1_path, "r", encoding="utf-8") as f:
    nb1 = json.load(f)

# Cell 2 (pip)
nb1["cells"][4]["source"] = [
    "!pip uninstall -y -q torchao\n",
    "!pip install -q --upgrade transformers peft accelerate soundfile librosa datasets\n"
]

# Cell 7 (model)
cell_7_code = """device = "cuda:0" if torch.cuda.is_available() else "cpu"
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

# Vá lỗi xung đột phiên bản torchao trong PEFT trên Google Colab
try:
    import peft.import_utils
    peft.import_utils.is_torchao_available = lambda: False
except Exception:
    pass

model = get_peft_model(base_model, peft_config)
model.print_trainable_parameters()
print("✓ Khởi tạo Whisper LoRA thành công!")
"""
nb1["cells"][14]["source"] = [l + "\n" for l in cell_7_code.split("\n")[:-1]] + [cell_7_code.split("\n")[-1]]

with open(nb1_path, "w", encoding="utf-8") as f:
    json.dump(nb1, f, ensure_ascii=False, indent=2)

print("Updated 01_asr_train_v2_turbo_colab.ipynb successfully!")
