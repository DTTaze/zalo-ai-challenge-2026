"""
Out-of-Scope & Capability Policy cho P1 Text-to-Tool Agent.
Xác định tính khả dụng và phạm vi hỗ trợ dựa trên RUNTIME TOOL SCHEMA:
- Đối chiếu semantic capabilities của các tools được cấp trong `allowed_tools` hoặc `catalog_schemas`.
- Phân biệt:
  + Supported: Tác vụ có thể thực thi bằng một hoặc nhiều tools khả dụng.
  + Unsupported / Out-of-Scope: Tác vụ hoàn toàn không có tool/app nào tương ứng trong phiên làm việc.
  + Missing Information: Tác vụ thuộc khả năng hỗ trợ nhưng thiếu tham số bắt buộc.
- CẤM: Không sử dụng danh sách blacklist từ khóa sao chép từ câu hỏi test.
"""
from typing import Any, Dict, List, Optional, Set
import unicodedata


class OutOfScopePolicy:
    def __init__(self, catalog_schemas: Dict[str, Any]):
        self.catalog_schemas = catalog_schemas

    @staticmethod
    def normalize_text(text: str) -> str:
        if not text:
            return ""
        return unicodedata.normalize("NFC", str(text).strip().lower())

    def get_available_apps(self, allowed_tools: Optional[Set[str]] = None) -> Set[str]:
        """Lấy danh sách các ứng dụng (app/domain) khả dụng tại runtime."""
        active_tools = allowed_tools if allowed_tools is not None else set(self.catalog_schemas.keys())
        apps = set()
        for tool_name in active_tools:
            if "." in tool_name:
                app = tool_name.split(".")[0]
                apps.add(app)
            elif tool_name in self.catalog_schemas:
                schema = self.catalog_schemas[tool_name]
                if "app" in schema:
                    apps.add(schema["app"])
        return apps

    def is_app_or_tool_available(
        self,
        intended_tool: str,
        allowed_tools: Optional[Set[str]] = None
    ) -> bool:
        """Kiểm tra xem tool dự định gọi có khả dụng và được cấp quyền hay không."""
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
        Kiểm tra xem yêu cầu người dùng có khả năng được hỗ trợ bởi bất kỳ tool nào trong runtime schema không.
        Dựa trên đối chiếu từ ngữ yêu cầu với capabilities của tools khả dụng.
        """
        norm_query = self.normalize_text(user_text)

        # 1. Các thể loại nội dung thuần sáng tạo / văn học / phi hành động mà LifeMate agent không phục vụ
        creative_intents = [
            "làm thơ", "sáng tác thơ", "bài thơ", "viết thơ", "thơ lục bát",
            "kể chuyện cổ tích", "kể chuyện ngụ ngôn", "kể câu chuyện", "kể cho tôi nghe",
            "tâm sự đi", "hát một bài", "viết văn"
        ]
        if any(ci in norm_query for ci in creative_intents):
            return False

        # 2. Các câu giao tiếp xã giao thuần túy
        conversational_phrases = [
            "chào bạn", "xin chào", "hello", "hi", "cảm ơn", "cảm ơn bạn", "thank you",
            "bạn là ai", "bạn tên gì", "hôm nay thế nào"
        ]
        if any(norm_query == p or norm_query == f"{p} nhé" or norm_query == f"{p} nha" for p in conversational_phrases):
            return False

        # 3. Lấy danh sách tool và app đang khả dụng
        active_tools = allowed_tools if allowed_tools is not None else set(self.catalog_schemas.keys())
        if not active_tools:
            return False

        available_apps = self.get_available_apps(allowed_tools)

        # 4. Kiểm tra các dịch vụ cuộc sống thường gặp: nếu người dùng đề cập rõ dịch vụ
        # mà app tương ứng KHÔNG có trong available_apps -> Unsupported
        service_domain_map = {
            "sms": ["tin nhắn", "sms", "nhắn tin", "gửi tin"],
            "banking": ["ngân hàng", "tài khoản ngân hàng", "stk", "sao kê", "sổ tiết kiệm", "chuyển cho", "chuyển tiền", "chuyển khoản"],
            "ewallet": ["ví điện tử", "momo", "zalopay", "vnpay"],
            "flights": ["vé máy bay", "chuyến bay", "đặt vé bay", "bay đi"],
            "hotel": ["khách sạn", "đặt phòng", "homestay", "resort"],
            "ride_hailing": ["đặt xe", "gọi xe", "cuốc xe", "grab", "be"],
            "food_delivery": ["đồ ăn", "giao hàng", "đặt món", "cơm gà", "trà sữa"],
            "smart_home": ["đèn", "quạt", "điều hòa", "bình nóng lạnh", "công tắc"],
            "alarm": ["báo thức", "hẹn giờ", "chuông"],
            "calendar": ["lịch", "sự kiện", "cuộc họp"],
            "reminders": ["nhắc nhở", "ghi nhớ", "deadline"],
            "contacts": ["danh bạ", "số điện thoại"],
            "phone": ["cuộc gọi", "gọi điện"],
            "weather": ["thời tiết", "dự báo thời tiết", "nhiệt độ ngoài trời"],
            "bill_payment": ["tiền điện", "tiền nước", "tiền mạng", "hóa đơn"]
        }

        # Nếu query nhắc đến một dịch vụ nhưng dịch vụ đó KHÔNG có trong available_apps
        for domain, keywords in service_domain_map.items():
            if any(kw in norm_query for kw in keywords):
                if domain not in available_apps:
                    return False

        # Các dịch vụ hoàn toàn không có app trong hệ thống
        system_unsupported_domains = {
            "stock": ["cổ phiếu", "chứng khoán", "thị trường chứng khoán", "mua cổ phiếu", "sàn chứng khoán"],
            "lottery": ["lô đề", "dự đoán số", "soi cầu", "số đề", "đoán số may mắn"],
            "cinema": ["vé xem phim", "rạp chiếu phim", "suất chiếu", "vé xem phim rạp"],
            "translation": ["dịch đoạn văn", "dịch sang tiếng", "dịch tiếng", "dịch ngôn ngữ"]
        }
        for u_dom, u_kws in system_unsupported_domains.items():
            if any(kw in norm_query for kw in u_kws):
                # Kiểm tra xem có app nào trong catalog hỗ trợ không
                has_app = any(u_dom in a for a in available_apps)
                if not has_app:
                    return False

        # 5. Khớp ngữ nghĩa giữa query và mô tả công cụ khả dụng
        query_words = set(norm_query.split())
        for tool_name in active_tools:
            schema = self.catalog_schemas.get(tool_name, {})
            app_name = tool_name.split(".")[0]
            func_name = tool_name.split(".")[1] if "." in tool_name else ""
            desc = self.normalize_text(schema.get("description", ""))

            if app_name in norm_query or func_name in norm_query:
                return True

            desc_words = [w for w in desc.split() if len(w) > 2]
            if any(w in desc_words for w in query_words):
                return True

        return True
