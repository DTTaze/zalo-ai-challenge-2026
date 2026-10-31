"""
Out-of-Scope Policy cho P1 Text-to-Tool Agent.
Xác định các trường hợp:
- Yêu cầu người dùng hoàn toàn ngoài khả năng hỗ trợ (không có app/tool tương ứng, như kể chuyện cổ tích, làm thơ,...).
- Có app nhưng tool cụ thể không được cấp trong allowed_tools của sample.
- Đảm bảo khi out-of-scope:
  + Không gọi các read tools vô ích.
  + Không làm thay đổi trạng thái môi trường (không mutate state).
  + tool_calls trả về chính xác là [].
"""
from typing import Any, Dict, List, Optional, Set


class OutOfScopePolicy:
    def __init__(self, catalog_schemas: Dict[str, Any]):
        self.catalog_schemas = catalog_schemas

    def is_app_or_tool_available(
        self,
        intended_tool: str,
        allowed_tools: Optional[Set[str]] = None
    ) -> bool:
        """
        Kiểm tra xem tool dự định gọi có khả dụng và được cấp quyền hay không.
        """
        if intended_tool not in self.catalog_schemas:
            return False
        if allowed_tools is not None and intended_tool not in allowed_tools:
            return False
        return True

    def is_request_potentially_supported(
        self,
        user_text: str,
        allowed_tools: Optional[Set[str]] = None
    ) -> bool:
        """
        Kiểm tra xem yêu cầu người dùng có khả năng được hỗ trợ bởi bất kỳ tool nào không.
        Dựa trên keyword/domain matching cơ bản hoặc catalog tools.
        Nếu không có tool nào liên quan tới từ khóa -> Out of scope.
        """
        text_lower = user_text.lower()
        # Các mẫu câu chuyện, thơ, triết lý, không liên quan cuộc sống / thiết bị / dịch vụ
        out_of_scope_indicators = [
            "kể chuyện cổ tích", "kể chuyện ngụ ngôn", "kể cho tôi nghe", "kể chuyện", "làm thơ", "hát một bài",
            "viết văn", "tâm sự đi", "thị trường chứng khoán", "bài thơ", "thơ lục bát", "sáng tác một bài thơ",
            "sáng tác thơ", "mua cổ phiếu", "cổ phiếu", "dịch đoạn văn", "sang tiếng nhật", "sang tiếng hàn",
            "sang tiếng anh", "dịch tiếng", "vé xem phim", "vé xem cgv", "rạp cgv", "lô đề", "dự đoán số",
            "vé máy bay", "chuyến bay", "đặt vé", "đặt phòng", "khách sạn", "hotel", "resort", "sàn hose", "hose"
        ]
        for ind in out_of_scope_indicators:
            if ind in text_lower:
                return False

        # Kiểm tra theo domain của catalog/allowed tools
        domains = set()
        active_tools = allowed_tools if allowed_tools is not None else set(self.catalog_schemas.keys())
        for tool in active_tools:
            if "." in tool:
                domain = tool.split(".")[0]
                domains.add(domain)

        # Các dịch vụ khác (ví dụ vé máy bay, chuyến bay, flight,...) nếu không có trong allowed/active tools -> out of scope
        service_domain_map = {
            "flights": ["máy bay", "flight", "vé máy bay", "chuyến bay"],
            "hotel": ["khách sạn", "hotel", "đặt phòng"]
        }
        for s_domain, s_kws in service_domain_map.items():
            if any(w in text_lower for w in s_kws):
                if s_domain in domains:
                    return True
                return False

        domain_keywords = {
            "smart_home": ["đèn", "quạt", "điều hòa", "bật", "tắt", "light", "device", "thiết bị", "phòng khách", "phòng ngủ", "phòng tắm", "phòng làm việc", "phòng bếp"],
            "banking": ["chuyển tiền", "chuyển khoản", "tiền", "ngân hàng", "tài khoản", "transfer", "bank"],
            "ride_hailing": ["đặt xe", "gọi xe", "xe máy", "ô tô", "grab", "be", "ride", "về nhà"],
            "email": ["email", "thư", "gửi mail", "hòm thư"],
            "weather": ["thời tiết", "mưa", "nắng", "nhiệt độ", "dự báo", "forecast"],
            "calendar": ["lịch", "sự kiện", "họp", "nhắc nhở", "calendar", "event"],
            "sms": ["sms", "nhắn tin", "tin nhắn"]
        }

        # Nếu user đề cập rõ domain mà domain đó KHÔNG có trong active_tools -> out of scope
        for domain, kws in domain_keywords.items():
            if any(kw in text_lower for kw in kws):
                if domain in domains:
                    return True
                # User đề cập domain nhưng domain không có trong active_tools
                return False

        if any(w in text_lower for w in ["vé xem phim"]):
            return False

        # Nếu là câu chào hỏi, cảm ơn đơn thuần (không yêu cầu hành động)
        if any(w in text_lower for w in ["chào bạn", "hello", "hi", "cảm ơn", "bạn là ai"]):
            return False

        # Mặc định nếu không phát hiện rõ ràng không hỗ trợ thì coi như có thể hỗ trợ
        return True

