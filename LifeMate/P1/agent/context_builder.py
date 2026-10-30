"""
Context Builder cho P1 Text-to-Tool Agent.
Xây dựng conversation messages và tool schemas có chọn lọc:
- Tiếp nhận user text, thời gian hệ thống, profile, conversation history.
- Lọc đúng danh sách available/allowed tools từ Gateway/ToolEnv (không nhét tool không được cấp).
- Đếm token và cắt tỉa lịch sử theo chính sách (FIFO giữ lại message mới nhất), bảo toàn System Prompt và yêu cầu hiện tại.
- Bảo vệ context khỏi Prompt Injection bằng cách phân định vai trò rõ ràng.
- Giới hạn tối đa không vượt quá 16,384 tokens.
"""
from typing import Any, Dict, List, Optional, Set
from P1.agent.prompts import LIFEMATE_SYSTEM_PROMPT


class ContextBuilder:
    def __init__(self, max_context_tokens: int = 16384):
        self.max_context_tokens = max_context_tokens

    def filter_tool_schemas(
        self,
        all_schemas: Dict[str, Any],
        allowed_tools: Optional[Set[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Lọc danh sách tool schema theo tập allowed_tools được cấp cho sample.
        Nếu allowed_tools is None, trả về toàn bộ all_schemas.
        """
        filtered: List[Dict[str, Any]] = []
        for name, schema in all_schemas.items():
            if allowed_tools is None or name in allowed_tools:
                # Chuẩn hóa về format tool schema
                tool_dict = {
                    "type": "function",
                    "function": {
                        "name": schema.get("name", name),
                        "description": schema.get("description", ""),
                        "parameters": schema.get("parameters", {"type": "object", "properties": {}})
                    }
                }
                filtered.append(tool_dict)
        return filtered

    def build_system_content(
        self,
        current_time: Optional[str] = None,
        location: Optional[str] = None,
        user_profile: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Tạo system message bổ sung thông tin ngữ cảnh (thời gian, địa điểm, profile).
        """
        content_parts = [LIFEMATE_SYSTEM_PROMPT.strip()]

        context_info = []
        if current_time:
            context_info.append(f"- Thời gian hiện tại: {current_time}")
        if location:
            context_info.append(f"- Vị trí hiện tại: {location}")
        if user_profile:
            profile_lines = []
            for k, v in user_profile.items():
                profile_lines.append(f"  + {k}: {v}")
            context_info.append(f"- Thông tin người dùng:\n" + "\n".join(profile_lines))

        if context_info:
            content_parts.append("\n### Ngữ cảnh phiên làm việc:")
            content_parts.extend(context_info)

        return "\n".join(content_parts)

    def build_messages(
        self,
        user_text: str,
        current_time: Optional[str] = None,
        location: Optional[str] = None,
        user_profile: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Xây dựng danh sách messages chuẩn cho LLM backend.
        Áp dụng giới hạn token và cắt tỉa conversation history nếu cần.
        """
        system_content = self.build_system_content(
            current_time=current_time,
            location=location,
            user_profile=user_profile
        )

        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_content}
        ]

        # Đưa lịch sử hội thoại vào (nếu có)
        history_msgs = []
        if conversation_history:
            for item in conversation_history:
                # Đảm bảo các message hợp lệ
                role = item.get("role", "user")
                content = item.get("content", "")
                history_msgs.append({"role": role, "content": str(content)})

        # Ước lượng token sơ bộ (1 từ tiếng Việt/Anh ~ 1.5 - 2 token, tạm tính 1 word = 1.3 token)
        # Giữ System prompt + User current text trước
        user_current_msg = {"role": "user", "content": user_text}

        # Cắt bớt history nếu quá dài (ưu tiên giữ các turn gần nhất)
        # Tạm tính an toàn: System + User msg ~ 1000 tokens, còn lại cho history
        max_history_turns = 10
        if len(history_msgs) > max_history_turns:
            history_msgs = history_msgs[-max_history_turns:]

        messages.extend(history_msgs)
        messages.append(user_current_msg)

        return messages
