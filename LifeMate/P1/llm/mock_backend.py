import json
from typing import Any, Dict, List, Optional, Union
from P1.llm.protocol import LLMBackendProtocol, LLMResponse


class MockLLMBackend(LLMBackendProtocol):
    """
    Mock LLM Backend phục vụ unit testing và phát triển agent trên CPU.
    - Nhận danh sách responses được cấu hình trước (string hoặc dict).
    - Mỗi lượt gọi generate() trả về đúng một response tiếp theo theo thứ tự FIFO.
    - Ghi nhận lịch sử các lượt gọi (history: messages + tool_schemas).
    - Báo lỗi IndexError rõ ràng nếu hết response định trước.
    - Hoàn toàn deterministic, không gọi network hay tải model.
    """

    def __init__(self, responses: Optional[List[Union[str, Dict[str, Any]]]] = None):
        """
        Args:
            responses: Danh sách phản hồi định trước (string hoặc dict sẽ được json.dumps).
        """
        self._responses: List[str] = []
        if responses:
            for r in responses:
                if isinstance(r, dict):
                    self._responses.append(json.dumps(r, ensure_ascii=False))
                elif isinstance(r, str):
                    self._responses.append(r)
                else:
                    self._responses.append(str(r))

        self._call_history: List[Dict[str, Any]] = []
        self._pointer: int = 0

    def add_response(self, response: Union[str, Dict[str, Any]]) -> None:
        """Bổ sung thêm response vào hàng đợi."""
        if isinstance(response, dict):
            self._responses.append(json.dumps(response, ensure_ascii=False))
        else:
            self._responses.append(str(response))

    def reset(self) -> None:
        """Reset con trỏ về 0 và xóa lịch sử call."""
        self._pointer = 0
        self._call_history.clear()

    @property
    def call_history(self) -> List[Dict[str, Any]]:
        return list(self._call_history)

    def generate(
        self,
        messages: List[Dict[str, Any]],
        tool_schemas: Optional[List[Dict[str, Any]]] = None,
        **kwargs: Any
    ) -> LLMResponse:
        """
        Trả về response tiếp theo trong hàng đợi và ghi log cuộc gọi.
        """
        # Lưu vết cuộc gọi phục vụ test
        self._call_history.append({
            "messages": list(messages),
            "tool_schemas": list(tool_schemas) if tool_schemas is not None else None,
            "kwargs": kwargs
        })

        if self._pointer >= len(self._responses):
            raise IndexError(
                f"MockLLMBackend đã hết responses định trước. Đã gọi {self._pointer + 1} lần "
                f"nhưng chỉ có {len(self._responses)} responses được cấu hình."
            )

        resp_text = self._responses[self._pointer]
        self._pointer += 1

        # Ước lượng token đơn giản cho mock: 1 từ ~ 1 token
        est_input_tokens = sum(len(str(m.get("content", "")).split()) for m in messages)
        est_output_tokens = len(resp_text.split())

        return LLMResponse(
            text=resp_text,
            input_tokens=est_input_tokens,
            output_tokens=est_output_tokens,
            metadata={
                "backend": "mock",
                "step_index": self._pointer - 1,
                "finish_reason": "stop"
            }
        )

