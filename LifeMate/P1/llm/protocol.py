from typing import Any, Dict, List, Optional, Protocol, runtime_checkable
from dataclasses import dataclass, field


@dataclass
class LLMResponse:
    """
    Phản hồi chuẩn hóa từ LLM backend.
    - text: Nội dung raw sinh ra từ model.
    - input_tokens: Số token của prompt đầu vào (nếu đo được).
    - output_tokens: Số token được sinh ra (nếu đo được).
    - metadata: Các thông tin bổ sung (model_id, generation_time, finish_reason,...).
    """
    text: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class LLMBackendProtocol(Protocol):
    """
    Protocol thống nhất cho mọi LLM backend (Mock, Local, v.v.).
    Quy định:
    - Không gọi ToolGateway hoặc ToolEnv.
    - Không tự động thực thi tool.
    - Nhận danh sách messages và tool schemas, trả về LLMResponse.
    """

    def generate(
        self,
        messages: List[Dict[str, Any]],
        tool_schemas: Optional[List[Dict[str, Any]]] = None,
        **kwargs: Any
    ) -> LLMResponse:
        """
        Sinh phản hồi từ danh sách messages và danh mục schemas.
        """
        ...

