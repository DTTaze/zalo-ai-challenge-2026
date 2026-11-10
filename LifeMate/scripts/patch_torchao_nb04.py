import json

nb_path = "LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb"
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

cell_10_code = """print(f"Đang nạp mô hình {cfg.BASE_MODEL} tối ưu riêng cho GPU NVIDIA L4...")
tokenizer = AutoTokenizer.from_pretrained(cfg.BASE_MODEL, use_fast=True)

# Tối ưu hóa tải model: Native bfloat16, Flash Attention (SDPA), cố định trên cuda:0
model_kwargs = {
    "torch_dtype": cfg.TORCH_DTYPE,
    "device_map": {"": 0},
    "low_cpu_mem_usage": True
}

# Kiểm tra hỗ trợ Flash Attention 2
try:
    import flash_attn
    model_kwargs["attn_implementation"] = "flash_attention_2"
    print("✓ Kích hoạt Flash Attention 2 trên GPU L4!")
except ImportError:
    model_kwargs["attn_implementation"] = "sdpa"
    print("✓ Kích hoạt PyTorch SDPA (Scaled Dot-Product Attention) trên GPU L4!")

model = AutoModelForCausalLM.from_pretrained(cfg.BASE_MODEL, **model_kwargs)

# Vá lỗi xung đột phiên bản torchao trong PEFT trên Google Colab
try:
    import peft.import_utils
    peft.import_utils.is_torchao_available = lambda: False
except Exception:
    pass

if (cfg.AGENT_CHECKPOINT_DIR / "adapter_config.json").exists():
    print(f"Đang nạp LoRA Adapter từ {cfg.AGENT_CHECKPOINT_DIR}...")
    model = PeftModel.from_pretrained(model, str(cfg.AGENT_CHECKPOINT_DIR))
    print("✓ Đã nạp thành công LoRA Adapter!")
else:
    print("ℹ Sử dụng Base Model Qwen 2.5 3B (ReAct + 3 Chốt chặn Guardrail)")

model.eval()
print(f"✓ Mô hình Agent đã sẵn sàng trên GPU: {torch.cuda.get_device_name(0)}")
"""
nb["cells"][10]["source"] = [l + "\n" for l in cell_10_code.split("\n")[:-1]] + [cell_10_code.split("\n")[-1]]

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print("Updated 04_agent_inference_v2_latest_react_colab.ipynb with torchao patch successfully!")
