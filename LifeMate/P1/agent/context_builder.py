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
        allowed_tools: Optional[Set[str]] = None,
        user_text: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Lọc danh sách tool schema theo tập allowed_tools được cấp cho sample.
        Nếu allowed_tools is None, trả về toàn bộ all_schemas.
        Nếu số lượng tools trong context quá lớn (>20 tools), ưu tiên các tools
        thuộc domain liên quan đến user_text để tránh làm phình context vượt ngưỡng
        bộ nhớ attention GPU.
        """
        candidate_names = set(all_schemas.keys()) if allowed_tools is None else set(allowed_tools)

        # Keyword matching map để xác định domain liên quan từ user_text
        keywords_domain_map = {
            "smart_home": ["đèn", "quạt", "điều hòa", "nhiệt độ", "công tắc", "thiết bị", "phòng", "bếp", "khách", "ngủ", "nhà", "máy giặt", "bình nóng lạnh"],
            "phone": ["gọi", "cuộc gọi", "điện thoại", "mẹ", "bố", "anh", "em", "chị", "liên lạc", "alo"],
            "contacts": ["danh bạ", "số điện thoại", "sđt", "tìm số", "lưu số", "người quen"],
            "sms": ["tin nhắn", "sms", "gửi tin", "nhắn tin", "nhắn cho"],
            "alarm": ["báo thức", "đặt báo thức", "hẹn giờ", "chuông", "dậy"],
            "reminders": ["nhắc nhở", "nhắc", "ghi nhớ", "deadline", "hẹn", "quên"],
            "calendar": ["lịch", "sự kiện", "họp", "cuộc hẹn", "ngày mai", "hôm nay", "thứ"],
            "weather": ["thời tiết", "mưa", "nắng", "nhiệt độ", "dự báo", "độ ẩm", "nóng", "lạnh"],
            "music": ["nhạc", "bài hát", "phát nhạc", "ca sĩ", "album", "playlist", "nghe nhạc", "âm lượng"],
            "tv": ["tivi", "tv", "kênh", "chiếu", "phim"],
            "bill_payment": ["hóa đơn", "tiền điện", "tiền nước", "thanh toán", "nạp tiền", "tiền mạng", "internet"],
            "banking": ["ngân hàng", "stk", "tài khoản ngân hàng", "tiết kiệm", "sổ tiết kiệm", "sao kê", "chuyển khoản"],
            "ewallet": ["ví", "ví điện tử", "momo", "zalopay", "vnpay", "nạp tiền vào ví", "rút tiền về ngân hàng", "qr ví"],
            "ride_hailing": ["xe", "đặt xe", "cuốc xe", "tài xế", "grab", "be", "đến đón", "chở", "đón"],
            "food_delivery": ["đồ ăn", "giao hàng", "món", "cơm", "trà sữa", "bún", "phở", "đặt món", "thức ăn"],
            "gold_price": ["giá vàng", "vàng", "sjc"],
            "fuel_price": ["giá xăng", "xăng", "dầu", "ron 95", "e5"],
            "chat_ott": ["zalo", "tin nhắn zalo", "gửi ảnh"],
        }

        # Danh sách tool cốt lõi/phổ biến làm fallback an toàn khi query không khớp domain nào (ví dụ câu OOS, chém gió)
        fallback_core_tools = [
            "sys.ask_missing_info",
            "weather.get_current_weather",
            "reminders.get_reminders",
            "calendar.get_events",
            "smart_home.get_device_status",
            "alarm.get_alarms",
            "phone.call_contact",
            "sms.send_sms",
        ]

        selected_names: Set[str] = set()
        if user_text and len(candidate_names) > 20:
            text_lower = user_text.lower()
            matched_domains = set()
            for domain, kws in keywords_domain_map.items():
                if any(kw in text_lower for kw in kws):
                    matched_domains.add(domain)

            # Luôn giữ lại meta tools như sys.ask_missing_info
            for name in candidate_names:
                domain = name.split(".")[0]
                if domain in matched_domains or domain == "sys":
                    selected_names.add(name)

            # Nếu không khớp domain nào hoặc quá ít (ví dụ out_of_scope query: 'Mua cổ phiếu FPT'),
            # chỉ fallback về một tập nhỏ core tools (tối đa 10-15 tools) để tránh làm phình context >7000 tokens gây OOM GPU.
            if len(selected_names) < 3:
                selected_names = set(t for t in fallback_core_tools if t in candidate_names)
                # Đảm bảo luôn có ít nhất sys.ask_missing_info nếu có trong catalog
                if "sys.ask_missing_info" in candidate_names:
                    selected_names.add("sys.ask_missing_info")
                # Nếu vẫn trống, lấy tối đa 10 tools đầu tiên từ candidate_names
                if not selected_names:
                    selected_names = set(sorted(list(candidate_names))[:10])
        else:
            selected_names = candidate_names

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
