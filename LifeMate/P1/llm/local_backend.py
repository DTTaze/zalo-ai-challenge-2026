import logging
import os
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import torch

from P1.llm.protocol import LLMBackendProtocol, LLMResponse

logger = logging.getLogger(__name__)


@dataclass
class LocalLLMConfig:
    """
    Cấu hình cho Local LLM Backend:
    - model_path: Đường dẫn tuyệt đối hoặc tương đối tới checkpoint local.
    - device: 'cpu', 'cuda', hoặc 'auto'.
    - dtype: 'float16', 'bfloat16', 'float32', '4bit', hoặc '8bit'.
    - load_in_4bit: Sử dụng quantization 4-bit qua bitsandbytes (phù hợp GPU VRAM 4GB).
    - load_in_8bit: Sử dụng quantization 8-bit.
    - max_context_tokens: Tối đa 16384 theo quy định cuộc thi.
    - max_new_tokens: Giới hạn token sinh ra mỗi lượt (mặc định 512).
    - random_seed: Seed cố định cho deterministic decoding.
    - do_sample: Luôn False để đảm bảo tái lập (greedy decoding).
    """
    model_path: str = ""
    device: str = "cuda" if torch.cuda.is_available() else "cpu"
    dtype: str = "float16" if torch.cuda.is_available() else "float32"
    load_in_4bit: bool = False
    load_in_8bit: bool = False
    max_context_tokens: int = 16384
    max_new_tokens: int = 512
    random_seed: int = 42
    do_sample: bool = False


class LocalLLMBackend(LLMBackendProtocol):
    """
    Local LLM Backend tải checkpoint cục bộ bằng Hugging Face Transformers.
    - Tuyệt đối KHÔNG download checkpoint khi inference (local_files_only=True).
    - Model và tokenizer chỉ tải đúng 1 lần cho mỗi instance (singleton loader).
    - Deterministic decoding (do_sample=False, fixed seed).
    - Kiểm tra độ dài context < 16,384 tokens.
    - Không gọi API cloud hay các dịch vụ ngoài.
    - Không gọi ToolGateway hoặc ToolEnv.
    """

    def __init__(self, config: Optional[LocalLLMConfig] = None):
        self.config = config or LocalLLMConfig()
        self._validate_config()
        self._set_deterministic_seeds()

        self._tokenizer = None
        self._model = None
        self._is_loaded = False

    def _validate_config(self) -> None:
        if self.config.max_context_tokens > 16384:
            raise ValueError(f"max_context_tokens ({self.config.max_context_tokens}) vượt quá 16,384 tokens quy định.")
        if self.config.do_sample:
            logger.warning("do_sample=True vi phạm quy định deterministic. Đang tự động đặt lại thành False.")
            self.config.do_sample = False

    def _set_deterministic_seeds(self) -> None:
        seed = self.config.random_seed
        random.seed(seed)
        np.random.seed(seed)
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)

    def load_model(self) -> None:
        """
        Nạp model và tokenizer từ local path. Chỉ load một lần duy nhất.
        """
        if self._is_loaded:
            return

        # Kiểm tra đường dẫn tồn tại trước khi load
        if not self.config.model_path:
            raise FileNotFoundError("model_path chưa được cấu hình.")

        model_dir = Path(self.config.model_path)
        if not model_dir.exists():
            raise FileNotFoundError(
                f"Không tìm thấy thư mục model cục bộ tại: {self.config.model_path}. "
                "Hệ thống không được phép tự động tải từ internet khi inference."
            )

        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as e:
            raise ImportError(
                "Thư viện 'transformers' chưa được cài đặt. Hãy cài đặt 'transformers' để dùng LocalLLMBackend."
            ) from e

        # Kiểm tra CUDA bắt buộc nếu cấu hình yêu cầu CUDA
        if "cuda" in self.config.device and not torch.cuda.is_available():
            raise RuntimeError(
                f"Cấu hình yêu cầu device='{self.config.device}' nhưng CUDA không khả dụng trên hệ thống. "
                "Tuyệt đối không tự động fallback về CPU khi cấu hình yêu cầu GPU."
            )

        # Xác định torch_dtype và quantization
        dtype_map = {
            "float16": torch.float16,
            "bfloat16": torch.bfloat16,
            "float32": torch.float32,
        }
        torch_dtype = dtype_map.get(self.config.dtype, torch.float32)

        # Tối ưu hóa SDPA attention: vô hiệu hóa math kernel (vốn cấp phát O(N^2) ~5.8GB ma trận attention)
        # Bắt buộc sử dụng mem_efficient_sdp hoặc flash_sdp (chỉ tốn O(N) ~150MB trên CUDA)
        if torch.cuda.is_available() and "cuda" in self.config.device:
            try:
                torch.backends.cuda.enable_math_sdp(False)
                torch.backends.cuda.enable_mem_efficient_sdp(True)
                torch.backends.cuda.enable_flash_sdp(True)
            except Exception as e:
                logger.warning("Không thể cấu hình torch.backends.cuda SDPA flags: %s", e)

        # Chặn kết nối mạng hoàn toàn
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"

        logger.info("Đang nạp tokenizer từ %s...", self.config.model_path)
        self._tokenizer = AutoTokenizer.from_pretrained(
            self.config.model_path,
            local_files_only=True,
            trust_remote_code=True,
        )

        load_kwargs: Dict[str, Any] = {
            "local_files_only": True,
            "trust_remote_code": True,
        }

        if self.config.load_in_4bit:
            try:
                from transformers import BitsAndBytesConfig
                load_kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_quant_type="nf4",
                )
                load_kwargs["device_map"] = "auto" if self.config.device == "cuda" else self.config.device
            except Exception as e:
                raise RuntimeError(f"Lỗi khi cấu hình 4-bit quantization qua bitsandbytes: {e}") from e
        elif self.config.load_in_8bit:
            load_kwargs["load_in_8bit"] = True
            load_kwargs["device_map"] = "auto" if self.config.device == "cuda" else self.config.device
        else:
            load_kwargs["torch_dtype"] = torch_dtype
            if self.config.device != "cpu":
                load_kwargs["device_map"] = self.config.device

        logger.info("Đang nạp model từ %s lên device %s...", self.config.model_path, self.config.device)
        self._model = AutoModelForCausalLM.from_pretrained(
            self.config.model_path,
            **load_kwargs
        )
        if self.config.device == "cpu" and not (self.config.load_in_4bit or self.config.load_in_8bit):
            self._model.to("cpu")

        # Đảm bảo model đã được đưa lên đúng device nếu không dùng device_map
        if "cuda" in self.config.device and not hasattr(self._model, "device"):
            self._model.to("cuda")

        self._model.eval()
        self._is_loaded = True
        logger.info("Nạp local model thành công.")

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded

    def generate(
        self,
        messages: List[Dict[str, Any]],
        tool_schemas: Optional[List[Dict[str, Any]]] = None,
        **kwargs: Any
    ) -> LLMResponse:
        """
        Sinh phản hồi text từ messages sử dụng mô hình local.
        """
        if not self._is_loaded:
            self.load_model()

        assert self._tokenizer is not None
        assert self._model is not None

        # Format prompt bằng chat template nếu có
        template_kwargs: Dict[str, Any] = {
            "tokenize": False,
            "add_generation_prompt": True,
        }
        if tool_schemas:
            # Chuyển đổi tool_schemas sang định dạng chuẩn OpenAPI/Qwen function calling nếu cần
            formatted_tools = []
            for t in tool_schemas:
                if "type" in t and "function" in t:
                    formatted_tools.append(t)
                else:
                    formatted_tools.append({
                        "type": "function",
                        "function": {
                            "name": t.get("name", ""),
                            "description": t.get("description", ""),
                            "parameters": t.get("parameters", {"type": "object", "properties": {}}),
                        }
                    })
            template_kwargs["tools"] = formatted_tools

        if hasattr(self._tokenizer, "apply_chat_template") and self._tokenizer.chat_template:
            try:
                prompt_text = self._tokenizer.apply_chat_template(
                    messages,
                    **template_kwargs
                )
            except Exception as e:
                logger.warning("apply_chat_template thất bại với tools: %s, fallback không tools", e)
                prompt_text = self._tokenizer.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True,
                )
        else:
            # Fallback đơn giản ghép chuỗi text
            lines = []
            for m in messages:
                role = m.get("role", "user")
                content = m.get("content", "")
                lines.append(f"<|im_start|>{role}\n{content}<|im_end|>")
            lines.append("<|im_start|>assistant\n")
            prompt_text = "\n".join(lines)

        inputs = self._tokenizer(prompt_text, return_tensors="pt")
        input_ids = inputs.input_ids.to(self._model.device)
        input_token_count = input_ids.shape[1]

        if input_token_count > self.config.max_context_tokens:
            raise ValueError(
                f"Độ dài input ({input_token_count} tokens) vượt quá giới hạn context "
                f"({self.config.max_context_tokens} tokens)."
            )

        # Giới hạn số token sinh để không vượt tổng 16,384 tokens
        remaining_budget = self.config.max_context_tokens - input_token_count
        actual_max_new = min(self.config.max_new_tokens, remaining_budget)

        with torch.no_grad():
            outputs = self._model.generate(
                input_ids,
                max_new_tokens=actual_max_new,
                do_sample=False,
                pad_token_id=self._tokenizer.eos_token_id,
            )

        # Cắt lấy phần output tokens mới sinh
        generated_ids = outputs[0][input_token_count:]
        output_token_count = len(generated_ids)
        response_text = self._tokenizer.decode(generated_ids, skip_special_tokens=True).strip()

        return LLMResponse(
            text=response_text,
            input_tokens=input_token_count,
            output_tokens=output_token_count,
            metadata={
                "backend": "local",
                "model_path": self.config.model_path,
                "device": str(self._model.device),
                "dtype": self.config.dtype,
            }
        )

    def is_ready(self) -> bool:
        return self._is_loaded and self._model is not None

    def get_model_info(self) -> Dict[str, Any]:
        return {
            "model_type": "LocalLLMBackend",
            "model_name_or_path": self.config.model_path,
            "device": self.config.device,
            "dtype": self.config.dtype,
            "load_in_4bit": self.config.load_in_4bit,
            "is_loaded": self._is_loaded,
        }

