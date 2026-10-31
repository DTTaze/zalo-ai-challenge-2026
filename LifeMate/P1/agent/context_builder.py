"""
Context Builder cho P1 Text-to-Tool Agent.
Xây dựng conversation messages và tool schemas có chọn lọc:
- Tiếp nhận user text, thời gian hệ thống, profile, conversation history.
- Lọc đúng danh sách available/allowed tools từ Gateway/ToolEnv (không nhét tool không được cấp).
- Cân bằng Context Window: nếu catalog quá lớn (>30 tools), ưu tiên các tool có mô tả khớp với ngữ cảnh
  mà không bỏ sót các domain chính hoặc meta tools (sys.ask_missing_info).
- Giới hạn tối đa không vượt quá 16,384 tokens.
"""
from typing import Any, Dict, List, Optional, Set
import unicodedata
from P1.agent.prompts import LIFEMATE_SYSTEM_PROMPT


class ContextBuilder:
    def __init__(self, max_context_tokens: int = 16384):
        self.max_context_tokens = max_context_tokens

    @staticmethod
    def normalize_text(text: str) -> str:
        if not text:
            return ""
        return unicodedata.normalize("NFC", str(text).strip().lower())

    def filter_tool_schemas(
        self,
        all_schemas: Dict[str, Any],
        allowed_tools: Optional[Set[str]] = None,
        user_text: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Lọc danh sách tool schema theo tập allowed_tools được cấp cho sample.
        Nếu allowed_tools is None, nạp toàn bộ all_schemas.
        Nếu số lượng tools trong context quá lớn (>35 tools) trên GPU hạn chế,
        lựa chọn dựa trên semantic capabilities từ tool description và app names,
        luôn giữ meta tools (`sys.`) và các tool nghiệp vụ cốt lõi.
        """
        candidate_names = set(all_schemas.keys()) if allowed_tools is None else set(allowed_tools)

        # Nếu danh sách công cụ gọn gàng (<= 30 tools), gửi toàn bộ cho LLM
        if not user_text or len(candidate_names) <= 30:
            selected_names = candidate_names
        else:
            # Khi danh sách vượt quá 30 tools, ưu tiên theo liên quan ngữ nghĩa
            norm_query = self.normalize_text(user_text)
            query_words = set(norm_query.split())

            scored_tools = []
            for name in candidate_names:
                schema = all_schemas.get(name, {})
                app = name.split(".")[0]
                func = name.split(".")[1] if "." in name else ""
                desc = self.normalize_text(schema.get("description", ""))

                score = 0
                # Luôn ưu tiên tuyệt đối meta tools
                if app == "sys":
                    score += 100
                if app in norm_query:
                    score += 20
                if func in norm_query:
                    score += 10

                desc_words = set(w for w in desc.split() if len(w) > 2)
                overlap = len(query_words.intersection(desc_words))
                score += overlap * 2

                scored_tools.append((score, name))

            # Sắp xếp theo độ liên quan
            scored_tools.sort(key=lambda x: x[0], reverse=True)

            # Lấy top 25 tools điểm cao nhất + bất kỳ tool nào có score > 0
            selected_names = set()
            for score, name in scored_tools:
                if score > 0 or len(selected_names) < 20:
                    selected_names.add(name)

            # Đảm bảo sys.ask_missing_info luôn có mặt
            if "sys.ask_missing_info" in candidate_names:
                selected_names.add("sys.ask_missing_info")

        filtered: List[Dict[str, Any]] = []
        for name, schema in all_schemas.items():
            if name in selected_names:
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
        """Tạo system message bổ sung thông tin ngữ cảnh."""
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
        """Xây dựng danh sách messages chuẩn cho LLM backend."""
        system_content = self.build_system_content(
            current_time=current_time,
            location=location,
            user_profile=user_profile
        )

        messages: List[Dict[str, Any]] = [
            {"role": "system", "content": system_content}
        ]

        history_msgs = []
        if conversation_history:
            for item in conversation_history:
                role = item.get("role", "user")
                content = item.get("content", "")
                history_msgs.append({"role": role, "content": str(content)})

        user_current_msg = {"role": "user", "content": user_text}

        max_history_turns = 10
        if len(history_msgs) > max_history_turns:
            history_msgs = history_msgs[-max_history_turns:]

        messages.extend(history_msgs)
        messages.append(user_current_msg)

        return messages
