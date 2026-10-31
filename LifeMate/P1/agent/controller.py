"""
Multi-step Agent Controller cho P1 LifeMate Agent.
Quản lý vòng lặp điều khiển, thực thi tool có bảo vệ và xử lý multi-step task ledger:
- Phối hợp ContextBuilder, ActionParser, ActionSafetyPolicy, OutOfScopePolicy, SchemaValidator.
- Tích hợp RuntimeEntityResolver để phân giải ID thực thể từ quan sát môi trường thực tế.
- Quản lý Task Ledger: Theo dõi các subtasks và xử lý chuyển tiếp giữa các bước READ -> WRITE.
"""
import json
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from P1.agent.action_parser import ActionParser, ActionType, ParsedAction
from P1.agent.action_safety_policy import ActionSafetyPolicy
from P1.agent.context_builder import ContextBuilder
from P1.agent.entity_resolver import RuntimeEntityResolver
from P1.agent.missing_info_policy import MissingInfoPolicy
from P1.agent.out_of_scope_policy import OutOfScopePolicy
from P1.agent.schema_validator import SchemaValidator
from P1.agent.vietnamese_normalizer import VietnameseArgumentNormalizer
from P1.config.settings import settings
from P1.llm.protocol import LLMBackendProtocol
from shared.tool_gateway import ToolGatewayProtocol

logger = logging.getLogger(__name__)


class AgentStatus(str, Enum):
    SUCCESS = "SUCCESS"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    NEED_INFO = "NEED_INFO"
    STOPPED = "STOPPED"
    UNRESOLVED = "UNRESOLVED"
    PREMATURE_FINISH = "PREMATURE_FINISH"
    PARSE_ERROR = "PARSE_ERROR"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    MAX_STEPS_REACHED = "MAX_STEPS_REACHED"
    TIMEOUT = "TIMEOUT"
    INFRA_ERROR = "INFRA_ERROR"


@dataclass
class AgentResult:
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    state_hash: Optional[str] = None
    status: AgentStatus = AgentStatus.SUCCESS
    error: Optional[str] = None
    steps_taken: int = 0
    total_latency: float = 0.0
    response_text: Optional[str] = None
    model_raw_steps: List[Dict[str, Any]] = field(default_factory=list)

    def to_submission_format(self) -> Dict[str, Any]:
        """Chuyển đổi sang định dạng nộp bài (submission) chuẩn, loại bỏ các trường debug."""
        return {
            "tool_calls": self.tool_calls,
            "state_hash": self.state_hash,
        }


class AgentController:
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

        allowed_tools: Optional[Set[str]] = None
        if hasattr(gateway, "get_allowed_tools"):
            allowed_tools = gateway.get_allowed_tools()

        catalog_schemas: Dict[str, Any] = {}
        if hasattr(gateway, "get_tool_schemas"):
            catalog_schemas = gateway.get_tool_schemas()

        validator = SchemaValidator(catalog_schemas)
        self.out_of_scope_policy = OutOfScopePolicy(catalog_schemas)
        safety_policy = ActionSafetyPolicy(catalog_schemas)
        missing_policy = MissingInfoPolicy(catalog_schemas)

        active_tool_schemas = self.context_builder.filter_tool_schemas(
            catalog_schemas, allowed_tools=allowed_tools, user_text=text
        )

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
        last_raw_response: Optional[str] = None
        model_raw_steps: List[Dict[str, Any]] = []

        while step < self.max_steps:
            elapsed = time.monotonic() - start_time
            if elapsed >= (self.max_execution_seconds - self.safety_margin_seconds):
                logger.warning("Đã chạm giới hạn thời gian: %.2fs", elapsed)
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
                last_raw_response = raw_decision
                model_raw_steps.append({
                    "step": step,
                    "raw_output": raw_decision,
                    "tokens_used": getattr(llm_response, "tokens_used", None)
                })
            except Exception as e:
                logger.exception("Lỗi khi gọi LLM backend: %s", e)
                final_status = AgentStatus.INFRA_ERROR
                last_error = f"LLM backend exception: {e}"
                break

            # B. Parse raw output
            parsed_action = self.parser.parse(raw_decision)

            # C. Xử lý các loại ActionType
            # C1. ActionType.FINISH
            if parsed_action.action_type == ActionType.FINISH:
                executed_calls = gateway.get_tool_calls()
                if len(executed_calls) == 0:
                    is_supported = self.out_of_scope_policy.is_request_potentially_supported(
                        user_text=text,
                        allowed_tools=allowed_tools
                    )
                    # Kiểm tra xem câu lệnh có bị hủy bỏ / đổi ý (Negation) hay không
                    is_cancelled, _ = safety_policy.is_action_cancelled(
                        user_text=text,
                        tool_name="",
                        arguments={}
                    )
                    cancellation_phrases = [
                        "thôi không cần", "thôi khỏi", "hủy", "không cần", "đừng", "bỏ qua", "khoan"
                    ]
                    has_cancel_phrase = any(cp in text.lower() for cp in cancellation_phrases)

                    if not is_supported:
                        final_status = AgentStatus.OUT_OF_SCOPE
                    elif is_cancelled or has_cancel_phrase:
                        # Người dùng đổi ý / hủy lệnh nên FINISH với 0 tool calls là hoàn toàn chính xác
                        final_status = AgentStatus.SUCCESS
                    else:
                        final_status = AgentStatus.PREMATURE_FINISH
                        last_error = "Model FINISH sớm khi tác vụ có thể thực hiện nhưng chưa hoàn thành"
                else:
                    final_status = AgentStatus.SUCCESS
                break

            # C2. ActionType.MALFORMED hoặc UNSTRUCTURED_TEXT
            if parsed_action.action_type in (ActionType.MALFORMED, ActionType.UNSTRUCTURED_TEXT):
                executed_calls = gateway.get_tool_calls()

                # Trường hợp 1: Chưa có tool nào và model phản hồi từ chối rõ ràng bằng văn bản tự nhiên
                if len(executed_calls) == 0 and parsed_action.action_type == ActionType.UNSTRUCTURED_TEXT:
                    is_supported = self.out_of_scope_policy.is_request_potentially_supported(
                        user_text=text,
                        allowed_tools=allowed_tools
                    )
                    refusal_phrases = ["không hỗ trợ", "chưa hỗ trợ", "không thể", "xin lỗi", "ngoài phạm vi", "không có công cụ", "tôi không thể", "tôi chưa thể"]
                    raw_lower = parsed_action.raw_text.lower()
                    has_refusal = any(p in raw_lower for p in refusal_phrases)
                    # Chỉ trả về OUT_OF_SCOPE khi câu hỏi thực sự ngoài phạm vi VÀ model có lời từ chối
                    if not is_supported and has_refusal:
                        final_status = AgentStatus.OUT_OF_SCOPE
                        break

                    # Trường hợp 1b: Yêu cầu bị hủy bỏ / đổi ý (Negation) và model xác nhận bằng văn bản dừng
                    is_cancelled, cancel_reason = safety_policy.is_action_cancelled(
                        user_text=text,
                        tool_name="",
                        arguments={}
                    )
                    cancellation_ack_phrases = [
                        "hủy bỏ", "không thực hiện", "không cần", "đã được hủy",
                        "tạm hoãn", "ghi nhận", "sẽ không", "dừng", "finish"
                    ]
                    has_cancel_ack = any(cp in raw_lower for cp in cancellation_ack_phrases)
                    if is_cancelled or has_cancel_ack:
                        final_status = AgentStatus.SUCCESS
                        break

                # Trường hợp 2: Đã có tool call trước đó và model xuất text xác nhận hoàn tất
                if len(executed_calls) > 0 and parsed_action.action_type == ActionType.UNSTRUCTURED_TEXT:
                    last_msg = messages[-1] if messages else {}
                    has_recent_tool_result = (last_msg.get("role") == "tool")
                    if has_recent_tool_result:
                        last_res_str = last_msg.get("content", "{}")
                        try:
                            last_res_data = json.loads(last_res_str)
                        except Exception:
                            last_res_data = {}

                        if last_res_data.get("ok") is False or last_res_data.get("done") is False:
                            final_status = AgentStatus.STOPPED
                            last_error = last_res_data.get("message") or last_res_data.get("error") or "Nghiệp vụ công cụ không hoàn thành"
                            break

                        # Kiểm tra câu phức đa hành động còn thiếu (" và ", " rồi ", " sau đó ")
                        multi_action_connectors = [" và ", " rồi ", " sau đó ", " đồng thời "]
                        text_lower = text.lower()
                        has_multi_action = any(conn in text_lower for conn in multi_action_connectors)
                        if has_multi_action and len(executed_calls) < 2:
                            final_status = AgentStatus.UNRESOLVED
                            last_error = "Nhiệm vụ đa hành động mới chỉ hoàn thành một phần, còn tác vụ chưa thực hiện"
                            break

                        final_status = AgentStatus.SUCCESS
                        break

                consecutive_invalid_retries += 1
                err_msg = parsed_action.error_message or "Output không phải cấu trúc <tool_call> hợp lệ"
                if consecutive_invalid_retries > self.max_invalid_retries:
                    final_status = AgentStatus.PARSE_ERROR
                    last_error = f"Vượt quá số lần sửa lỗi parse ({self.max_invalid_retries}): {err_msg}"
                    break

                messages.append({"role": "assistant", "content": raw_decision})
                messages.append({
                    "role": "user",
                    "content": f"[Lỗi định dạng]: {err_msg}. Vui lòng chỉ xuất một thẻ <tool_call> hợp lệ hoặc kết thúc."
                })
                continue

            # C3. ActionType.CALL
            if parsed_action.action_type == ActionType.CALL:
                # 1. Chuẩn hóa typed slot arguments (số lượng, tiền tệ, nhiệt độ, quạt)
                if parsed_action.tool_name and parsed_action.arguments is not None:
                    parsed_action.arguments = VietnameseArgumentNormalizer.normalize_tool_call(
                        tool_name=parsed_action.tool_name,
                        arguments=parsed_action.arguments,
                        user_text=text
                    )

                # 2. Runtime Entity Grounding: Nếu thiếu hoặc sai device_id trong smart_home, giải quyết từ ngữ cảnh
                if parsed_action.tool_name and parsed_action.tool_name.startswith("smart_home."):
                    dev_id = parsed_action.arguments.get("device_id")
                    if not dev_id:
                        resolved_id = RuntimeEntityResolver.resolve_device_id_from_context(
                            user_text=text,
                            tool_name=parsed_action.tool_name,
                            context=context,
                            conversation_history=messages
                        )
                        if resolved_id:
                            parsed_action.arguments["device_id"] = resolved_id

                # 3. Kiểm tra lặp hành động không có tiến triển
                current_sig = f"{parsed_action.tool_name}:{json.dumps(parsed_action.arguments or {}, sort_keys=True)}"
                if current_sig == last_action_sig:
                    consecutive_duplicate_actions += 1
                    if consecutive_duplicate_actions >= self.max_consecutive_duplicates:
                        final_status = AgentStatus.STOPPED
                        last_error = f"Dừng do phát hiện lặp lại hành động không đổi: {parsed_action.tool_name}"
                        break
                else:
                    consecutive_duplicate_actions = 0
                    last_action_sig = current_sig

                # 4. Xác thực Schema
                val_result = validator.validate(parsed_action, allowed_tools=allowed_tools)

                if not val_result.is_valid:
                    tool_name = parsed_action.tool_name
                    if tool_name not in catalog_schemas:
                        is_supported = self.out_of_scope_policy.is_request_potentially_supported(
                            user_text=text,
                            allowed_tools=allowed_tools
                        )
                        if not is_supported:
                            final_status = AgentStatus.OUT_OF_SCOPE
                            last_error = f"Yêu cầu ngoài phạm vi khả dụng, không có công cụ '{tool_name}'"
                            break

                    consecutive_invalid_retries += 1
                    err_msg = val_result.error_message or "Lỗi xác thực schema"
                    if consecutive_invalid_retries > self.max_invalid_retries:
                        final_status = AgentStatus.VALIDATION_ERROR
                        last_error = f"Vượt quá số lần sửa lỗi schema ({self.max_invalid_retries}): {err_msg}"
                        break

                    messages.append({"role": "assistant", "content": raw_decision})
                    messages.append({
                        "role": "user",
                        "content": f"[Lỗi tham số công cụ]: {err_msg}. Vui lòng kiểm tra lại tên tool và tham số."
                    })
                    continue

                consecutive_invalid_retries = 0

                # D1. Kiểm tra An Toàn & Phủ định (Clause-Level Negation)
                tool_name = parsed_action.tool_name
                arguments = parsed_action.arguments or {}

                is_cancelled, cancel_reason = safety_policy.is_action_cancelled(
                    user_text=text,
                    tool_name=tool_name,
                    arguments=arguments
                )
                if is_cancelled:
                    logger.info("Safety Gate: Hành động '%s' bị cấm/hủy: %s", tool_name, cancel_reason)
                    has_contrast = any(c in text.lower() for c in ["nhưng", "song", "mà "])
                    executed_calls = gateway.get_tool_calls()
                    if not has_contrast or len(executed_calls) > 0:
                        final_status = AgentStatus.STOPPED
                        last_error = f"Hành động bị hủy: {cancel_reason}"
                        break
                    else:
                        messages.append({"role": "assistant", "content": raw_decision})
                        messages.append({
                            "role": "user",
                            "content": f"[Safety Notice]: Người dùng đã hủy '{tool_name}'. Hãy thực hiện phần được phép hoặc kết thúc."
                        })
                        continue

                # D2. Missing Parameters Check
                missing_params = missing_policy.check_missing_parameters(
                    tool_name=tool_name,
                    provided_args=arguments,
                    context=context,
                    conversation_history=conversation_history
                )
                if missing_params:
                    can_ground_all = True
                    for mp in missing_params:
                        grounded_val = missing_policy.can_ground_from_context(
                            tool_name=tool_name,
                            missing_param=mp,
                            context=context,
                            conversation_history=conversation_history
                        )
                        if grounded_val is not None:
                            arguments[mp] = grounded_val
                        else:
                            can_ground_all = False

                    if not can_ground_all:
                        if not allowed_tools or "sys.ask_missing_info" in allowed_tools:
                            tool_name = "sys.ask_missing_info"
                            arguments = {
                                "tool_name": parsed_action.tool_name,
                                "params": missing_params
                            }
                            try:
                                tool_result = gateway.call_tool(tool_name=tool_name, parameters=arguments)
                            except Exception as e:
                                final_status = AgentStatus.INFRA_ERROR
                                last_error = str(e)
                                break
                            final_status = AgentStatus.NEED_INFO
                            break
                        else:
                            final_status = AgentStatus.NEED_INFO
                            last_error = f"Thiếu tham số bắt buộc cho {tool_name}: {missing_params}"
                            break

                # D3. Content Provenance Check
                is_prov_valid, prov_missing_param, prov_err = safety_policy.verify_content_provenance(
                    tool_name=tool_name,
                    arguments=arguments,
                    user_text=text,
                    context=context,
                    conversation_history=messages
                )
                if not is_prov_valid:
                    if prov_missing_param and (not allowed_tools or "sys.ask_missing_info" in allowed_tools):
                        tool_name = "sys.ask_missing_info"
                        arguments = {
                            "tool_name": parsed_action.tool_name,
                            "params": [prov_missing_param]
                        }
                        try:
                            tool_result = gateway.call_tool(tool_name=tool_name, parameters=arguments)
                        except Exception as e:
                            final_status = AgentStatus.INFRA_ERROR
                            last_error = str(e)
                            break
                        final_status = AgentStatus.NEED_INFO
                        break
                    else:
                        final_status = AgentStatus.NEED_INFO
                        last_error = prov_err
                        break

                # D4. Entity Grounding Check
                is_grounded, ground_err = safety_policy.verify_entity_grounding(
                    tool_name=tool_name,
                    arguments=arguments,
                    user_text=text,
                    context=context,
                    conversation_history=messages
                )
                if not is_grounded:
                    logger.warning("Safety Gate: Chặn hành động không có căn cứ: %s", ground_err)
                    final_status = AgentStatus.STOPPED
                    last_error = ground_err
                    break

                # E. Thực thi tool qua Gateway
                try:
                    tool_result = gateway.call_tool(tool_name=tool_name, parameters=arguments)
                except Exception as e:
                    logger.exception("Ngoại lệ khi thực thi qua Gateway: %s", e)
                    final_status = AgentStatus.INFRA_ERROR
                    last_error = f"ToolGateway execution exception: {e}"
                    break

                # F. Đưa kết quả vào hội thoại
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

                res_content = json.dumps(tool_result, ensure_ascii=False)
                messages.append({
                    "role": "tool",
                    "content": res_content
                })

                if tool_name == "sys.ask_missing_info":
                    final_status = AgentStatus.NEED_INFO
                    break

        else:
            if final_status == AgentStatus.SUCCESS:
                final_status = AgentStatus.MAX_STEPS_REACHED
                last_error = f"Đạt số bước tối đa ({self.max_steps}) mà chưa kết thúc"

        total_latency = time.monotonic() - start_time
        tool_calls = gateway.get_tool_calls()
        state_hash = gateway.get_state_hash()

        return AgentResult(
            tool_calls=tool_calls,
            state_hash=state_hash,
            status=final_status,
            error=last_error,
            steps_taken=step,
            total_latency=total_latency,
            response_text=last_raw_response,
            model_raw_steps=model_raw_steps
        )
