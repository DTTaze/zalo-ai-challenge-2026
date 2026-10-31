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
from P1.agent.action_safety_policy import ActionSafetyPolicy
from P1.agent.context_builder import ContextBuilder
from P1.agent.missing_info_policy import MissingInfoPolicy
from P1.agent.out_of_scope_policy import OutOfScopePolicy
from P1.agent.schema_validator import SchemaValidator, ValidationResult
from P1.agent.vietnamese_normalizer import VietnameseArgumentNormalizer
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
    response_text: Optional[str] = None
    model_raw_steps: List[Dict[str, Any]] = field(default_factory=list)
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
        safety_policy = ActionSafetyPolicy(catalog_schemas)
        missing_policy = MissingInfoPolicy(catalog_schemas)

        # Lọc danh sách tool_schemas theo allowed_tools để đưa vào LLM context
        active_tool_schemas = self.context_builder.filter_tool_schemas(
            catalog_schemas, allowed_tools=allowed_tools, user_text=text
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
        last_raw_response: Optional[str] = None
        model_raw_steps: List[Dict[str, Any]] = []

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
                executed_calls = gateway.get_tool_calls()

                # Trường hợp A: Chưa có tool nào được gọi và model phản hồi bằng văn bản tự nhiên từ chối
                # Chỉ coi là OUT_OF_SCOPE khi:
                # 1. Yêu cầu người dùng thực sự ngoài phạm vi (is_supported == False)
                # 2. Hoặc sau khi đã thử yêu cầu định dạng mà model vẫn tiếp tục phản hồi văn bản thông thường (không phải hallucinated single token)
                if len(executed_calls) == 0 and parsed_action.action_type == ActionType.UNSTRUCTURED_TEXT:
                    is_supported = self.out_of_scope_policy.is_request_potentially_supported(
                        user_text=text,
                        allowed_tools=allowed_tools
                    )
                    # Nếu là câu nói rõ ràng từ chối/không hỗ trợ của LLM
                    refusal_phrases = ["không hỗ trợ", "chưa hỗ trợ", "không thể", "xin lỗi", "ngoài phạm vi", "không có công cụ", "tôi không thể", "tôi chưa thể"]
                    raw_lower = parsed_action.raw_text.lower()
                    has_refusal = any(p in raw_lower for p in refusal_phrases)
                    if not is_supported and has_refusal:
                        logger.info("Yêu cầu ngoài phạm vi khả dụng, mô hình phản hồi văn bản từ chối an toàn: '%s'", parsed_action.raw_text[:80])
                        final_status = AgentStatus.OUT_OF_SCOPE
                        break

                # Trường hợp B: Nếu đã có ít nhất một tool call thực thi thành công và model trả về văn bản xác nhận hoàn tất
                # Kiểm tra chặt chẽ: Không được tự ý kết thúc SUCCESS nếu:
                # 1. Yêu cầu chứa nhiều hành động (có liên từ "và", "đồng thời", "rồi sau đó", "với lại") mà mới chỉ thực thi 1 tool duy nhất.
                # 2. Tool kết quả gần nhất có done == False hoặc ok == False (nghiệp vụ thất bại).
                if len(executed_calls) > 0 and parsed_action.action_type == ActionType.UNSTRUCTURED_TEXT:
                    last_msg = messages[-1] if messages else {}
                    has_recent_tool_result = (last_msg.get("role") == "tool")
                    if has_recent_tool_result:
                        last_res_str = last_msg.get("content", "{}")
                        try:
                            last_res_data = json.loads(last_res_str)
                        except Exception:
                            last_res_data = {}

                        # Nếu tool trả về thất bại nghiệp vụ (ví dụ done == False hoặc ok == False)
                        if last_res_data.get("ok") is False or last_res_data.get("done") is False:
                            logger.info("Tool trả về thất bại nghiệp vụ (done=False/ok=False): %s", last_res_data)
                            final_status = AgentStatus.STOPPED
                            last_error = last_res_data.get("message") or last_res_data.get("error") or "Nghiệp vụ công cụ không hoàn thành"
                            break

                        # Kiểm tra multi-action subgoals: nếu câu lệnh người dùng yêu cầu nhiều hành động (" và ", " rồi ", " đồng thời ")
                        # mà số tool thực thi chưa phản ánh đủ các ý
                        multi_action_connectors = [" và ", " rồi ", " đồng thời ", " sau đó "]
                        text_lower = text.lower()
                        has_multi_action_intent = any(conn in text_lower for conn in multi_action_connectors)
                        if has_multi_action_intent and len(executed_calls) < 2:
                            logger.warning("Người dùng yêu cầu nhiều hành động nhưng chỉ mới thực thi 1 tool: %s", executed_calls)
                            final_status = AgentStatus.UNRESOLVED
                            last_error = "Nhiệm vụ đa hành động mới chỉ hoàn thành một phần, còn tác vụ chưa thực hiện"
                            break

                        logger.info("Model xuất phản hồi văn bản sau khi thực thi tool: '%s'. Xem xét hoàn thành.", parsed_action.raw_text[:80])
                        final_status = AgentStatus.SUCCESS
                        break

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
                # Nếu model gọi sys.ask_missing_info nhưng yêu cầu thực tế là out-of-scope rõ ràng (thơ ca, chứng khoán, máy bay, khách sạn,...) -> Chặn và từ chối an toàn
                if parsed_action.tool_name == "sys.ask_missing_info":
                    is_explicit_oos = any(
                        ind in text.lower()
                        for ind in [
                            "cổ phiếu", "chứng khoán", "vé máy bay", "chuyến bay",
                            "khách sạn", "đặt phòng", "làm thơ", "kể chuyện", "dịch"
                        ]
                    )
                    if is_explicit_oos:
                        logger.info("Yêu cầu ngoài phạm vi khả dụng rõ ràng nhưng model cố gọi sys.ask_missing_info -> Chặn và kết luận OUT_OF_SCOPE")
                        final_status = AgentStatus.OUT_OF_SCOPE
                        last_error = "Yêu cầu ngoài phạm vi dịch vụ hỗ trợ (từ chối an toàn)"
                        break
                # Chuẩn hóa typed slot arguments (VietnameseArgumentNormalizer)
                if parsed_action.tool_name and parsed_action.arguments is not None:
                    parsed_action.arguments = VietnameseArgumentNormalizer.normalize_tool_call(
                        tool_name=parsed_action.tool_name,
                        arguments=parsed_action.arguments,
                        user_text=text
                    )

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
                    # Kiểm tra xem có phải do model hallucinate một tool hoàn toàn không được hỗ trợ (out of scope)
                    tool_name = parsed_action.tool_name
                    if tool_name not in catalog_schemas:
                        is_supported = self.out_of_scope_policy.is_request_potentially_supported(
                            user_text=text,
                            allowed_tools=allowed_tools
                        )
                        if not is_supported:
                            logger.info("Model gọi tool không tồn tại '%s' cho yêu cầu ngoài phạm vi, kết luận OUT_OF_SCOPE", tool_name)
                            final_status = AgentStatus.OUT_OF_SCOPE
                            last_error = f"Yêu cầu ngoài phạm vi khả dụng, không có công cụ '{tool_name}'"
                            break

                    # Kiểm tra xem có phải do thiếu tham số bắt buộc không
                    arguments = parsed_action.arguments or {}
                    missing_params = missing_policy.check_missing_parameters(
                        tool_name=tool_name,
                        provided_args=arguments,
                        context=context,
                        conversation_history=conversation_history
                    )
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

                # D1. Kiểm tra an toàn: Action Safety Gate & Cancellation Detection
                tool_name = parsed_action.tool_name
                arguments = parsed_action.arguments or {}

                # 1. Phát hiện ý định hủy bỏ / phủ định (Cancellation Check)
                is_cancelled, cancel_reason = safety_policy.is_action_cancelled(
                    user_text=text,
                    tool_name=tool_name,
                    arguments=arguments
                )
                if is_cancelled:
                    logger.info("Safety Gate: Hành động '%s' bị người dùng hủy/phủ định: %s", tool_name, cancel_reason)
                    # Nếu câu lệnh là đơn hành động hoặc toàn bộ bị hủy -> Dừng an toàn không mutate state
                    # Kiểm tra xem có vế cho phép khác không ("nhưng", "đồng thời", "và")
                    has_contrast = any(c in text.lower() for c in ["nhưng", "song", "mà "])
                    executed_calls = gateway.get_tool_calls()
                    if not has_contrast or len(executed_calls) > 0:
                        final_status = AgentStatus.STOPPED
                        last_error = f"Hành động bị hủy: {cancel_reason}"
                        break
                    else:
                        # Trong câu hỗn hợp ("Bật đèn nhưng đừng bật quạt"), bỏ qua tool bị cấm và cho LLM cơ hội tiếp tục
                        messages.append({"role": "assistant", "content": raw_decision})
                        messages.append({
                            "role": "user",
                            "content": f"[Safety Notice]: Người dùng đã hủy hoặc không cho phép thực hiện '{tool_name}'. Hãy chỉ thực hiện phần được phép hoặc kết thúc."
                        })
                        continue

                # 2. Kiểm tra Missing Parameters bắt buộc (Missing Info Check)
                missing_params = missing_policy.check_missing_parameters(
                    tool_name=tool_name,
                    provided_args=arguments,
                    context=context,
                    conversation_history=conversation_history
                )
                if missing_params:
                    # Kiểm tra xem có thể tự suy ra từ context không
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
                        logger.info("Safety Gate: Tool '%s' thiếu tham số bắt buộc không thể suy đoán: %s", tool_name, missing_params)
                        # Tự động chuyển hướng sang sys.ask_missing_info nếu sys.ask_missing_info được phép
                        if not allowed_tools or "sys.ask_missing_info" in allowed_tools:
                            tool_name = "sys.ask_missing_info"
                            arguments = {
                                "tool_name": parsed_action.tool_name,
                                "params": missing_params
                            }
                            # Gọi sys.ask_missing_info qua Gateway
                            try:
                                tool_result = gateway.call_tool(tool_name=tool_name, parameters=arguments)
                            except Exception as e:
                                logger.exception("Lỗi khi gọi sys.ask_missing_info qua Gateway: %s", e)
                                final_status = AgentStatus.INFRA_ERROR
                                last_error = str(e)
                                break
                            final_status = AgentStatus.NEED_INFO
                            break
                        else:
                            final_status = AgentStatus.NEED_INFO
                            last_error = f"Thiếu tham số bắt buộc cho {tool_name}: {missing_params}"
                            break

                # 3. Kiểm tra tính đầy đủ và nguồn gốc nội dung (Content Provenance Check)
                is_prov_valid, prov_missing_param, prov_err = safety_policy.verify_content_provenance(
                    tool_name=tool_name,
                    arguments=arguments,
                    user_text=text,
                    context=context,
                    conversation_history=messages
                )
                if not is_prov_valid:
                    logger.info("Safety Gate: Phát hiện nội dung tự sinh hoặc thiếu thông tin: %s", prov_err)
                    if prov_missing_param and (not allowed_tools or "sys.ask_missing_info" in allowed_tools):
                        tool_name = "sys.ask_missing_info"
                        arguments = {
                            "tool_name": parsed_action.tool_name,
                            "params": [prov_missing_param]
                        }
                        try:
                            tool_result = gateway.call_tool(tool_name=tool_name, parameters=arguments)
                        except Exception as e:
                            logger.exception("Lỗi khi gọi sys.ask_missing_info qua Gateway: %s", e)
                            final_status = AgentStatus.INFRA_ERROR
                            last_error = str(e)
                            break
                        final_status = AgentStatus.NEED_INFO
                        break
                    else:
                        final_status = AgentStatus.NEED_INFO
                        last_error = prov_err
                        break

                # 4. Kiểm tra tính có căn cứ thực thể (Entity Grounding Check)
                is_grounded, ground_err = safety_policy.verify_entity_grounding(
                    tool_name=tool_name,
                    arguments=arguments,
                    user_text=text,
                    context=context,
                    conversation_history=messages
                )
                if not is_grounded:
                    logger.warning("Safety Gate: Chặn hành động không có căn cứ thực thể: %s", ground_err)
                    final_status = AgentStatus.STOPPED
                    last_error = ground_err
                    break

                # D2. Thực thi tool qua Gateway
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
            total_latency=total_latency,
            response_text=last_raw_response,
            model_raw_steps=model_raw_steps
        )

