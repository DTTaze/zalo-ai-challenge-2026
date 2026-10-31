"""
Action Parser cho P1 Text-to-Tool Agent.
Chuyển đổi raw output từ LLM (đặc biệt chuẩn <tool_call> XML của Qwen)
thành đối tượng Action có cấu trúc rõ ràng và an toàn.
"""
import json
import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class ActionType(str, Enum):
    CALL = "CALL"                           # Yêu cầu thực thi 1 công cụ cụ thể
    FINISH = "FINISH"                       # Kết thúc hội thoại hoặc hoàn tất
    UNSTRUCTURED_TEXT = "UNSTRUCTURED_TEXT" # Phản hồi văn bản thông thường (hỏi lại, từ chối, v.v.)
    MALFORMED = "MALFORMED"                 # Lỗi cú pháp JSON hoặc XML hỏng


@dataclass
class ParsedAction:
    action_type: ActionType
    tool_name: Optional[str] = None
    arguments: Optional[Dict[str, Any]] = None
    raw_text: str = ""
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class ActionParser:
    """
    Parser độc lập, sử dụng JSON parser chuẩn của Python.
    Tuyệt đối không dùng eval() hay exec().
    """

    def parse(self, raw_text: str) -> ParsedAction:
        if not raw_text or not raw_text.strip():
            return ParsedAction(
                action_type=ActionType.UNSTRUCTURED_TEXT,
                raw_text=raw_text or "",
                error_message="Raw output rỗng"
            )

        text = raw_text.strip()

        # 1. Kiểm tra các thẻ <tool_call>
        # Tìm tất cả các đoạn nằm trong thẻ <tool_call>...</tool_call>
        tool_call_matches = list(re.finditer(r"<tool_call>(.*?)</tool_call>", text, re.DOTALL))

        # Kiểm tra nếu có thẻ mở <tool_call> nhưng thiếu thẻ đóng </tool_call>
        if "<tool_call>" in text and not tool_call_matches:
            return ParsedAction(
                action_type=ActionType.MALFORMED,
                raw_text=text,
                error_message="Thẻ <tool_call> bị malformed (thiếu thẻ đóng </tool_call>)"
            )

        # Nếu phát hiện nhiều hơn 1 tool call trong một lượt
        if len(tool_call_matches) > 1:
            return ParsedAction(
                action_type=ActionType.MALFORMED,
                raw_text=text,
                error_message=f"Model sinh ra {len(tool_call_matches)} tool calls trong 1 lượt (chỉ cho phép 1 hành động/lượt)"
            )

        if len(tool_call_matches) == 1:
            inner_json_str = tool_call_matches[0].group(1).strip()
            try:
                data = json.loads(inner_json_str)
            except json.JSONDecodeError as e:
                return ParsedAction(
                    action_type=ActionType.MALFORMED,
                    raw_text=text,
                    error_message=f"JSONDecodeError bên trong thẻ <tool_call>: {e}"
                )

            if not isinstance(data, dict):
                return ParsedAction(
                    action_type=ActionType.MALFORMED,
                    raw_text=text,
                    error_message=f"Nội dung <tool_call> phải là JSON object (dict), nhận được: {type(data).__name__}"
                )

            # Trường hợp đặc biệt: LLM sinh thẻ dừng <tool_call>{"type": "FINISH"}</tool_call>
            if data.get("type") == "FINISH" or (not data.get("name") and data.get("action") == "FINISH"):
                return ParsedAction(
                    action_type=ActionType.FINISH,
                    raw_text=text
                )

            name = data.get("name")
            arguments = data.get("arguments", {})

            if not name or not isinstance(name, str):
                return ParsedAction(
                    action_type=ActionType.MALFORMED,
                    raw_text=text,
                    error_message="Thiếu hoặc sai kiểu trường 'name' trong <tool_call>"
                )

            if not isinstance(arguments, dict):
                return ParsedAction(
                    action_type=ActionType.MALFORMED,
                    raw_text=text,
                    error_message="Trường 'arguments' trong <tool_call> phải là một JSON object (dict)"
                )

            return ParsedAction(
                action_type=ActionType.CALL,
                tool_name=name.strip(),
                arguments=arguments,
                raw_text=text
            )

        # 2. Kiểm tra nếu trong text có nhúng trực tiếp {"type": "FINISH"} hoặc direct JSON
        if '{"type": "FINISH"}' in text or '{"type":"FINISH"}' in text:
            return ParsedAction(
                action_type=ActionType.FINISH,
                raw_text=text
            )

        if (text.startswith("{") and text.endswith("}")):
            try:
                data = json.loads(text)
                if isinstance(data, dict):
                    # Check nếu là explicit FINISH action
                    if data.get("type") == "FINISH":
                        return ParsedAction(
                            action_type=ActionType.FINISH,
                            raw_text=text
                        )
                    # Check nếu là explicit CALL action dạng {"type": "CALL", "name": ..., "arguments": ...}
                    if data.get("type") == "CALL" and "name" in data:
                        return ParsedAction(
                            action_type=ActionType.CALL,
                            tool_name=str(data["name"]).strip(),
                            arguments=data.get("arguments", {}) if isinstance(data.get("arguments"), dict) else {},
                            raw_text=text
                        )
                    # Check nếu là direct format {"name": ..., "arguments": ...}
                    if "name" in data and isinstance(data.get("arguments"), dict):
                        return ParsedAction(
                            action_type=ActionType.CALL,
                            tool_name=str(data["name"]).strip(),
                            arguments=data["arguments"],
                            raw_text=text
                        )
            except json.JSONDecodeError:
                pass

        # 3. Text thông thường (câu hỏi bổ sung thông tin, từ chối ngoài phạm vi, v.v.)
        return ParsedAction(
            action_type=ActionType.UNSTRUCTURED_TEXT,
            raw_text=text
        )

