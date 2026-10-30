import os
from dataclasses import dataclass
from pathlib import Path


@dataclass
class P1Settings:
    """
    Cấu hình toàn hệ thống cho module P1.
    Có thể ghi đè linh hoạt qua biến môi trường (LIFEMATE_*).
    """
    backend: str = os.getenv("LIFEMATE_LLM_BACKEND", "mock")  # "mock" hoặc "local"
    local_model_path: str = os.getenv("LIFEMATE_MODEL_PATH", "")
    max_context_tokens: int = int(os.getenv("LIFEMATE_MAX_CONTEXT", "16384"))
    max_new_tokens: int = int(os.getenv("LIFEMATE_MAX_NEW_TOKENS", "512"))
    max_steps: int = int(os.getenv("LIFEMATE_MAX_STEPS", "10"))
    timeout_seconds: float = float(os.getenv("LIFEMATE_TIMEOUT", "30.0"))
    safety_margin_seconds: float = float(os.getenv("LIFEMATE_SAFETY_MARGIN", "1.0"))
    max_consecutive_duplicates: int = int(os.getenv("LIFEMATE_MAX_CONSECUTIVE_DUPLICATES", "2"))
    deterministic: bool = True
    random_seed: int = 42
    device: str = os.getenv("LIFEMATE_DEVICE", "cuda")
    dtype: str = os.getenv("LIFEMATE_DTYPE", "bfloat16")


settings = P1Settings()
