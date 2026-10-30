"""
Smoke test cho Local LLM Model.
Kiểm tra khả năng tải và sinh văn bản tiếng Việt từ checkpoint cục bộ.
Chỉ chạy khi có model path hợp lệ. Nếu không có model path, trả về NOT VERIFIED.
"""
import sys
import time
from pathlib import Path

# Thêm REPO_ROOT vào sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from P1.config.settings import settings
from P1.llm.local_backend import LocalLLMBackend, LocalLLMConfig
import torch


def smoke_test_local_model(model_path: str = ""):
    target_path = model_path or settings.local_model_path

    print("=" * 60)
    print("P1 SMOKE TEST — LOCAL LLM MODEL")
    print("=" * 60)

    if not target_path or not Path(target_path).exists():
        print(f"[STATUS]: NOT VERIFIED")
        print(f"[REASON]: Không tìm thấy local checkpoint tại: '{target_path}'")
        print("Gợi ý: Cấu hình biến môi trường LIFEMATE_MODEL_PATH trỏ tới thư mục model weights.")
        return False

    print(f"Target model path : {target_path}")
    print(f"CUDA Available    : {torch.cuda.is_available()}")
    if torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)
        total_vram = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
        print(f"GPU Model         : {gpu_name}")
        print(f"Total VRAM        : {total_vram:.2f} GB")
        device = "cuda"
    else:
        device = "cpu"
    print(f"Device selected   : {device}")

    # Với VRAM 4GB của RTX 2050, ưu tiên 4-bit quantization nếu model >= 1.5B
    load_in_4bit = bool(getattr(settings, "load_in_4bit", False))
    print(f"Load in 4-bit     : {load_in_4bit}")

    config = LocalLLMConfig(
        model_path=target_path,
        device=device,
        load_in_4bit=load_in_4bit,
        max_context_tokens=settings.max_context_tokens,
        max_new_tokens=settings.max_new_tokens,
        random_seed=settings.random_seed,
        do_sample=False
    )

    backend = LocalLLMBackend(config)

    # Đo thời gian load
    t0 = time.time()
    try:
        backend.load_model()
    except Exception as e:
        print(f"[STATUS]: FAIL (Model load error: {e})")
        return False
    load_time = time.time() - t0
    print(f"Model Load Time   : {load_time:.2f}s")

    test_messages = [
        {"role": "user", "content": "Bật đèn phòng khách giúp tôi."}
    ]

    t1 = time.time()
    response = backend.generate(messages=test_messages)
    gen_time = time.time() - t1
    tok_per_sec = (response.output_tokens or 0) / max(gen_time, 0.001)

    print("-" * 60)
    print("Raw Model Output  :")
    print(response.text)
    print("-" * 60)
    print(f"Input Tokens      : {response.input_tokens}")
    print(f"Output Tokens     : {response.output_tokens}")
    print(f"Generation Time   : {gen_time:.2f}s")
    print(f"Speed             : {tok_per_sec:.2f} tokens/s")
    if torch.cuda.is_available():
        peak_vram = torch.cuda.max_memory_allocated() / (1024 ** 3)
        print(f"Peak VRAM         : {peak_vram:.2f} GB")
        current_dev = response.metadata.get("device", "")
        print(f"Executed on Device: {current_dev}")
        if "cuda" not in current_dev.lower():
            print("[WARNING]: Expected execution on CUDA but metadata shows non-cuda device!")

    print("[STATUS]: PASS")
    return True


if __name__ == "__main__":
    path_arg = sys.argv[1] if len(sys.argv) > 1 else ""
    smoke_test_local_model(path_arg)

