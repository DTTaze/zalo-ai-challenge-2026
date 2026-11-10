import json

nb_path = "LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb"
with open(nb_path, "r", encoding="utf-8") as f:
    nb = json.load(f)

# Cell 2: pip install with uninstall torchao
nb["cells"][4]["source"] = [
    "!pip uninstall -y -q torchao\n",
    "!pip install -q transformers peft accelerate bitsandbytes\n"
]

# Cell 4: Config with dynamic precision
cell_4_code = """class Config:
    SPLIT_NAME = "public_test"
    DATASET_DIR = DRIVE_DATASET_ROOT
    TEST_DIR = DATASET_DIR / SPLIT_NAME
    TEST_JSONL = TEST_DIR / "public_test.jsonl"
    CATALOG_JSON = TEST_DIR / "public_test_tools_catalog.json"
    
    # Ưu tiên nạp file ASR chuẩn (Large-v3-Turbo) từ Google Drive
    ASR_PREDICTIONS_PATH = Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_002_whisper_large_v3_turbo.jsonl")
    if not ASR_PREDICTIONS_PATH.exists():
        for p in [
            Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_predictions_turbo.jsonl"),
            Path("/content/drive/MyDrive/zaic-2026/lifemate/asr_predictions/asr_002_whisper_large_v3_turbo.jsonl"),
            Path("/content/asr_002_whisper_large_v3_turbo.jsonl"),
            Path("/content/asr_predictions_turbo.jsonl")
        ]:
            if p.exists():
                ASR_PREDICTIONS_PATH = p
                break
                
    BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"
    AGENT_CHECKPOINT_DIR = Path("/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best")
    
    SUBMISSION_LOCAL = Path("/content/submission_react_v4_react_sft.jsonl")
    SUBMISSION_DRIVE = Path("/content/drive/MyDrive/zaic-2026/lifemate/submissions/submission_react_v4_react_sft.jsonl")
    SUBMISSION_DRIVE.parent.mkdir(parents=True, exist_ok=True)
    
    MAX_REACT_STEPS = 6      # Tối đa 6 bước tương tác cho mỗi mẫu
    MAX_NEW_TOKENS = 256     # Đủ cho 1 lệnh gọi JSON đơn lẻ kèm arguments
    
    # Tự động chọn định dạng tính toán tối ưu theo GPU
    is_bf16_ok = torch.cuda.is_available() and torch.cuda.is_bf16_supported()
    TORCH_DTYPE = torch.bfloat16 if is_bf16_ok else torch.float16

cfg = Config()
print("=" * 70)
print(f"ASR Input:      {cfg.ASR_PREDICTIONS_PATH}")
print(f"Base Model:     {cfg.BASE_MODEL}")
print(f"LoRA Adapter:   {cfg.AGENT_CHECKPOINT_DIR}")
print(f"Max ReAct steps:{cfg.MAX_REACT_STEPS}")
print(f"Output Drive:   {cfg.SUBMISSION_DRIVE}")
print(f"Precision:      {cfg.TORCH_DTYPE}")
print("=" * 70)
"""
nb["cells"][8]["source"] = [l + "\n" for l in cell_4_code.split("\n")[:-1]] + [cell_4_code.split("\n")[-1]]

# Cell 5: Model load with complete 2-module torchao patch
cell_5_code = """print(f"Đang nạp mô hình {cfg.BASE_MODEL}...")
tokenizer = AutoTokenizer.from_pretrained(cfg.BASE_MODEL, use_fast=True)

# Tối ưu hóa tải model: Native bfloat16 / float16, Flash Attention (SDPA), cố định trên cuda:0
model_kwargs = {
    "torch_dtype": cfg.TORCH_DTYPE,
    "device_map": {"": 0},
    "low_cpu_mem_usage": True
}

# Kiểm tra hỗ trợ Flash Attention 2
try:
    import flash_attn
    model_kwargs["attn_implementation"] = "flash_attention_2"
    print("✓ Kích hoạt Flash Attention 2 trên GPU!")
except ImportError:
    model_kwargs["attn_implementation"] = "sdpa"
    print("✓ Kích hoạt PyTorch SDPA (Scaled Dot-Product Attention) trên GPU!")

model = AutoModelForCausalLM.from_pretrained(cfg.BASE_MODEL, **model_kwargs)

# Vá triệt để lỗi xung đột torchao trong PEFT trên Google Colab
try:
    import peft.import_utils
    import peft.tuners.lora.torchao
    peft.import_utils.is_torchao_available = lambda: False
    peft.tuners.lora.torchao.is_torchao_available = lambda: False
except Exception:
    pass

if (cfg.AGENT_CHECKPOINT_DIR / "adapter_config.json").exists():
    print(f"Đang nạp LoRA Adapter từ {cfg.AGENT_CHECKPOINT_DIR}...")
    model = PeftModel.from_pretrained(model, str(cfg.AGENT_CHECKPOINT_DIR))
    print("✓ Đã nạp thành công LoRA Adapter!")
else:
    print("ℹ CẢNH BÁO: Chưa tìm thấy LoRA Adapter tại {cfg.AGENT_CHECKPOINT_DIR}, chạy Base Model!")

model.eval()
print(f"✓ Mô hình Agent đã sẵn sàng trên GPU: {torch.cuda.get_device_name(0)}")
"""
nb["cells"][10]["source"] = [l + "\n" for l in cell_5_code.split("\n")[:-1]] + [cell_5_code.split("\n")[-1]]

with open(nb_path, "w", encoding="utf-8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=2)

print("Updated 04_agent_inference_v2_latest_react_colab.ipynb with complete patch successfully!")
