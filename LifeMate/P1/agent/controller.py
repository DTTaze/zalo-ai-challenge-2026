"""
Agent Controller cho P1 Text-to-Tool Agent.
Điều phối vòng lặp thực thi công cụ đa bước (Multi-step Tool Execution Loop):
1. Build context/messages.
2. Gọi LLM Backend nhận quyết định kế tiếp.
3. Parse raw output bằng ActionParser.
4. Validate action qua SchemaValidator (đối chiếu allowed_tools và P0 catalog schemas).
5. Nếu hợp lệ, gọi tool qua ToolGateway (không bao giờ gọi thẳng ToolEnv).
6. Đưa tool result vào conversation history theo chuẩn chat role.
7. Lặp lại cho đến khi FINISH, vượt max_steps, lỗi không thể tự sửa hoặc chạm deadline.
8. Trả về kết quả có `tool_calls` và `state_hash` từ đúng instance Gateway/ToolEnv.
"""
import json
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from P1.agent.action_parser import ActionParser, ActionType, ParsedAction
from P1.agent.context_builder import ContextBuilder
from P1.agent.missing_info_policy import MissingInfoPolicy
from P1.agent.out_of_scope_policy import OutOfScopePolicy
from P1.agent.schema_validator import SchemaValidator, ValidationResult
from P1.config.settings import settings
from P1.llm.protocol import LLMBackendProtocol
from shared.tool_gateway import ToolGatewayProtocol

logger = logging.getLogger(__name__)


class AgentStatus(str, Enum):
    SUCCESS = "SUCCESS"
    NEED_INFO = "NEED_INFO"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    UNRESOLVED = "UNRESOLVED"
    PREMATURE_FINISH = "PREMATURE_FINISH"
    MAX_STEPS_REACHED = "MAX_STEPS_REACHED"
    TIMEOUT = "TIMEOUT"
    PARSE_ERROR = "PARSE_ERROR"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INFRA_ERROR = "INFRA_ERROR"
    STOPPED = "STOPPED"


@dataclass
class AgentResult:
    """
    Kết quả trả về sau khi hoàn thành phiên chạy agent.
    - tool_calls: Toàn bộ trace lời gọi đã thực sự gửi tới ToolEnv (từ Gateway).
    - state_hash: Mã hash trạng thái cuối cùng (từ Gateway).
    - status: Trạng thái kết thúc (phục vụ debug/đánh giá nội bộ).
    - error: Chi tiết lỗi nếu có.
    - steps_taken: Số vòng lặp đã thực hiện.
    - total_latency: Tổng thời gian thực thi (giây).
    """
    tool_calls: List[Dict[str, Any]]
    state_hash: str
    status: AgentStatus
    error: Optional[str] = None
    steps_taken: int = 0
    total_latency: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_submission_format(self) -> Dict[str, Any]:
        """Chỉ xuất các trường chuẩn phục vụ chấm thi / nộp bài, loại bỏ debug fields."""
        return {
            "tool_calls": self.tool_calls,
            "state_hash": self.state_hash
        }


class AgentController:
    """
    Bộ điều khiển trung tâm thực thi đa bước.
    """

    def __init__(
        self,
        parser: Optional[ActionParser] = None,
        context_builder: Optional[ContextBuilder] = None,
        max_steps: int = 10,
        max_invalid_retries: int = 2,
        max_execution_seconds: float = 30.0,
    ):
        self.parser = parser or ActionParser()
        self.context_builder = context_builder or ContextBuilder()
        self.max_steps = max_steps
        self.max_invalid_retries = max_invalid_retries
        self.max_execution_seconds = max_execution_seconds
        self.safety_margin_seconds = getattr(settings, "safety_margin_seconds", 1.0)
        self.max_consecutive_duplicates = getattr(settings, "max_consecutive_duplicates", 2)
        self.out_of_scope_policy: Optional[OutOfScopePolicy] = None

    def run(
        self,
        text: str,
        gateway: ToolGatewayProtocol,
        llm_backend: LLMBackendProtocol,
        context: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> AgentResult:
        start_time = time.monotonic()
        context = context or {}

        # 1. Trích xuất thông tin môi trường và schemas từ Gateway
        allowed_tools: Optional[Set[str]] = None
        if hasattr(gateway, "get_allowed_tools"):
            allowed_tools = gateway.get_allowed_tools()

        catalog_schemas: Dict[str, Any] = {}
        if hasattr(gateway, "get_tool_schemas"):
            catalog_schemas = gateway.get_tool_schemas()

        validator = SchemaValidator(catalog_schemas)
        self.out_of_scope_policy = OutOfScopePolicy(catalog_schemas)

        # Lọc danh sách tool_schemas theo allowed_tools để đưa vào LLM context
        active_tool_schemas = self.context_builder.filter_tool_schemas(
            catalog_schemas, allowed_tools=allowed_tools
        )

        # 2. Khởi tạo messages hội thoại
        current_time = context.get("current_time")
        location = context.get("location")
        user_profile = context.get("user_profile")

        messages = self.context_builder.build_messages(
            user_text=text,
            current_time=current_time,
            location=location,
            user_profile=user_profile,
            conversation_history=conversation_history,
        )

        step = 0
        consecutive_invalid_retries = 0
        consecutive_duplicate_actions = 0
        last_action_sig: Optional[str] = None
        final_status = AgentStatus.SUCCESS
        last_error: Optional[str] = None

        # 3. Vòng lặp điều khiển (Multi-step Agent Loop)
        while step < self.max_steps:
            elapsed = time.monotonic() - start_time
            if elapsed >= (self.max_execution_seconds - self.safety_margin_seconds):
                logger.warning("Đã chạm giới hạn thời gian (với safety margin): %.2fs >= %.2fs", elapsed, self.max_execution_seconds)
                final_status = AgentStatus.TIMEOUT
                last_error = f"Timeout sau {elapsed:.2f}s"
                break

            step += 1

            # A. Gọi LLM backend sinh quyết định tiếp theo
            try:
                llm_response = llm_backend.generate(
                    messages=messages,
                    tool_schemas=active_tool_schemas
                )
                raw_decision = llm_response.text
            except Exception as e:
                logger.exception("Lỗi khi gọi LLM backend: %s", e)
                final_status = AgentStatus.INFRA_ERROR
                last_error = f"LLM backend exception: {e}"
                break

            # B. Parse raw output
            parsed_action = self.parser.parse(raw_decision)

            # C. Xử lý các loại ActionType
            # C1. ActionType.FINISH -> Kiểm tra tính hợp lệ của việc kết thúc
            if parsed_action.action_type == ActionType.FINISH:
                executed_calls = gateway.get_tool_calls()
                if len(executed_calls) == 0:
                    # Kiểm tra xem yêu cầu người dùng có tiềm năng được hỗ trợ hay không
                    is_supported = self.out_of_scope_policy.is_request_potentially_supported(
                        user_text=text,
                        allowed_tools=allowed_tools
                    )
                    if not is_supported:
                        final_status = AgentStatus.OUT_OF_SCOPE
                    else:
                        # Tác vụ thuộc phạm vi hỗ trợ nhưng LLM kết thúc sớm không làm gì
                        final_status = AgentStatus.PREMATURE_FINISH
                        last_error = "Model FINISH sớm khi tác vụ có thể thực hiện nhưng chưa hoàn thành"
                else:
                    final_status = AgentStatus.SUCCESS
                break

            # C2. ActionType.MALFORMED hoặc UNSTRUCTURED_TEXT -> Tự sửa lỗi (Self-Correction) có giới hạn
            if parsed_action.action_type in (ActionType.MALFORMED, ActionType.UNSTRUCTURED_TEXT):
                consecutive_invalid_retries += 1
                err_msg = parsed_action.error_message or "Output không phải cấu trúc <tool_call> hợp lệ"
                if consecutive_invalid_retries > self.max_invalid_retries:
                    final_status = AgentStatus.PARSE_ERROR
                    last_error = f"Vượt quá số lần sửa lỗi parse ({self.max_invalid_retries}): {err_msg}"
                    break

                # Đưa thông báo lỗi về LLM yêu cầu gọi lại đúng cấu trúc
                messages.append({"role": "assistant", "content": raw_decision})
                messages.append({
                    "role": "user",
                    "content": f"[Lỗi định dạng]: {err_msg}. Vui lòng chỉ xuất một thẻ <tool_call> hợp lệ hoặc kết thúc."
                })
                continue

            # C3. ActionType.CALL -> Validate schema trước khi gọi Gateway
            if parsed_action.action_type == ActionType.CALL:
                # Kiểm tra lặp hành động không có tiến triển (consecutive duplicate actions)
                current_sig = f"{parsed_action.tool_name}:{json.dumps(parsed_action.arguments or {}, sort_keys=True)}"
                if current_sig == last_action_sig:
                    consecutive_duplicate_actions += 1
                    if consecutive_duplicate_actions >= self.max_consecutive_duplicates:
                        logger.warning("Phát hiện lặp lại cùng hành động không tiến triển: %s", current_sig)
                        final_status = AgentStatus.STOPPED
                        last_error = f"Dừng do phát hiện lặp lại hành động không đổi: {parsed_action.tool_name}"
                        break
                else:
                    consecutive_duplicate_actions = 0
                    last_action_sig = current_sig

                val_result = validator.validate(parsed_action, allowed_tools=allowed_tools)

                if not val_result.is_valid:
                    consecutive_invalid_retries += 1
                    err_msg = val_result.error_message or "Lỗi xác thực schema"
                    if consecutive_invalid_retries > self.max_invalid_retries:
                        final_status = AgentStatus.VALIDATION_ERROR
                        last_error = f"Vượt quá số lần sửa lỗi schema ({self.max_invalid_retries}): {err_msg}"
                        break

                    # Đưa lỗi schema về LLM để sửa tham số
                    messages.append({"role": "assistant", "content": raw_decision})
                    messages.append({
                        "role": "user",
                        "content": f"[Lỗi tham số công cụ]: {err_msg}. Vui lòng kiểm tra lại tên tool và tham số."
                    })
                    continue

                # Hợp lệ -> Reset bộ đếm retry lỗi cú pháp
                consecutive_invalid_retries = 0

                # D. Thực thi tool qua Gateway
                tool_name = parsed_action.tool_name
                arguments = parsed_action.arguments or {}

                try:
                    tool_result = gateway.call_tool(tool_name=tool_name, parameters=arguments)
                except Exception as e:
                    logger.exception("Ngoại lệ khi thực thi qua Gateway: %s", e)
                    final_status = AgentStatus.INFRA_ERROR
                    last_error = f"ToolGateway execution exception: {e}"
                    break

                # E. Đưa lời gọi và kết quả tool vào hội thoại cho lượt suy luận kế tiếp
                messages.append({
                    "role": "assistant",
                    "content": raw_decision,
                    "tool_calls": [
                        {
                            "type": "function",
                            "function": {
                                "name": tool_name,
                                "arguments": arguments
                            }
                        }
                    ]
                })

                # Kết quả trả về từ tool (chuẩn hóa JSON string)
                res_content = json.dumps(tool_result, ensure_ascii=False)
                messages.append({
                    "role": "tool",
                    "content": res_content
                })

                # Nếu gọi sys.ask_missing_info, đây là thao tác hỏi thông tin -> NEED_INFO
                if tool_name == "sys.ask_missing_info":
                    final_status = AgentStatus.NEED_INFO
                    break

        else:
            # Hết vòng lặp mà chưa FINISH
            if final_status == AgentStatus.SUCCESS:
                final_status = AgentStatus.MAX_STEPS_REACHED
                last_error = f"Đạt số bước tối đa ({self.max_steps}) mà chưa kết thúc"

        total_latency = time.monotonic() - start_time

        # Thu thập trace chính thức và state_hash từ Gateway
        tool_calls = gateway.get_tool_calls()
        state_hash = gateway.get_state_hash()

        return AgentResult(
            tool_calls=tool_calls,
            state_hash=state_hash,
            status=final_status,
            error=last_error,
            steps_taken=step,
            total_latency=total_latency
        )

