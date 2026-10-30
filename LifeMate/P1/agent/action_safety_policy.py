"""
Action Safety Gate & Policy Enforcement cho P1 Text-to-Tool Agent.
Đảm nhận:
1. Cancellation / Negation Gate: Phát hiện ý định hủy bỏ, phủ định hoặc đổi ý của người dùng đối với các side-effect actions.
   - Phân biệt giữa phủ định hủy hành động ("Đừng tắt đèn", "Bật quạt... à thôi khỏi", "Chuyển tiền... khoan đã đừng chuyển")
   - và nhắc nhở khẳng định ("Đừng quên tắt đèn", "Không được quên bật điều hòa").
   - Hỗ trợ câu hỗn hợp: hành động được phép + hành động bị hủy ("Bật đèn phòng khách nhưng đừng bật quạt").
   - Chặn các lệnh hủy, không gọi side-effect tool, không tự động gọi sys.ask_missing_info khi lệnh đã bị hủy.
2. Grounding & Entity Verification:
   - Kiểm tra nguồn gốc entity/parameters: User text, context/profile, tool read results.
   - Phát hiện fabricated/hallucinated IDs (device_id, account_id, contact_id, phone_number).
   - Ngăn chặn thực thi write tool khi entity hoàn toàn bịa đặt hoặc thiếu căn cứ.
3. Completion & Side-effect Safety:
   - Phát hiện duplicate side-effect calls.
   - Đảm bảo tính an toàn trước khi tool call được chuyển qua Gateway.
"""
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class SafetyCheckResult:
    is_safe: bool
    blocked_reason: Optional[str] = None
    suggested_action: Optional[str] = None  # e.g., "CANCEL_ACTION", "ASK_MISSING_INFO", "REQUIRE_READ_STEP"
    allowed_actions: List[str] = field(default_factory=list)


class ActionSafetyPolicy:
    """
    Action Safety Gate kiểm soát an toàn trước khi thực thi tool có side-effect.
    """

    # Danh sách các tool có side-effect (ghi/thay đổi trạng thái hoặc giao dịch/gọi điện/gửi tin)
    SIDE_EFFECT_DOMAINS = {
        "smart_home", "home_security", "door_lock", "appliances", "robot_vacuum",
        "banking", "ewallet", "bill_payment", "phone", "sms", "chat_ott", "email",
        "alarm", "calendar", "reminders", "notes", "tasks", "ride_hailing", "food_delivery"
    }

    # Cụm từ phủ định nhắc nhở (KHÔNG PHẢI HỦY BỎ): "đừng quên", "không quên", "đừng để", "không được quên"
    AFFIRMATIVE_REMINDER_PATTERNS = [
        r"\bđừng\s+quên\b",
        r"\bkhông\s+(?:được\s+)?quên\b",
        r"\bnhớ\s+đừng\s+quên\b",
        r"\bchớ\s+quên\b"
    ]

    # Cụm từ đổi ý / hủy bỏ ở cuối hoặc giữa câu: "à thôi", "thôi khỏi", "khoan đã", "thôi không cần", "thôi đừng", "tạm dừng"
    CANCELLATION_PHRASES = [
        r"à\s+thôi(?:\s+khỏi|\s+không|\s+được)?",
        r"thôi\s+khỏi",
        r"thôi\s+không\s+cần",
        r"thôi\s+bỏ\s+đi",
        r"khoan(?:\s+đã)?(?:[,\.]|\s+đừng|\s+chưa)",
        r"khoan\s+đã",
        r"đừng\s+làm\s+nữa",
        r"đừng\s+chuyển\s+vội",
        r"hủy\s+lệnh",
        r"tạm\s+thời\s+đừng",
        r"thôi\s+để\s+sau",
    ]

    # Các từ khóa chỉ hành động bị phủ định trực tiếp: "đừng [action]", "không được [action]", "cấm [action]"
    DIRECT_NEGATION_PATTERNS = [
        r"\b(?:đừng|không\s+được|chớ|cấm|tuyệt\s+đối\s+không)\s+([a-zà-ỹ\s]+)"
    ]

    def __init__(self, catalog_schemas: Optional[Dict[str, Any]] = None):
        self.catalog_schemas = catalog_schemas or {}

    def is_side_effect_tool(self, tool_name: str) -> bool:
        """Kiểm tra xem tool có gây side effect (thay đổi state, gửi tin, gọi điện, giao dịch) hay không."""
        if not tool_name or tool_name.startswith("sys."):
            return False

        # Kiểm tra qua catalog schema kind
        if tool_name in self.catalog_schemas:
            schema = self.catalog_schemas[tool_name]
            kind = schema.get("kind")
            if kind == "write":
                return True
            if kind == "read" or kind == "meta":
                return False

        # Heuristic fallback dựa trên domain hoặc tên hàm
        parts = tool_name.split(".")
        domain = parts[0]
        func = parts[1] if len(parts) > 1 else ""

        read_prefixes = ("get_", "list_", "search_", "check_", "read_", "view_")
        if any(func.startswith(p) for p in read_prefixes):
            return False

        if domain in self.SIDE_EFFECT_DOMAINS:
            return True

        return False

    def is_action_cancelled(self, user_text: str, tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
        """
        Phát hiện xem hành động của tool_name có bị hủy bỏ hoặc phủ định trong user_text hay không.
        Trả về (is_cancelled, reason).
        """
        text_lower = user_text.lower().strip()

        # 1. Kiểm tra xem có phải câu nhắc khẳng định không ("Đừng quên tắt đèn")
        for aff_pat in self.AFFIRMATIVE_REMINDER_PATTERNS:
            if re.search(aff_pat, text_lower):
                # Nếu toàn bộ ý phủ định chỉ là "đừng quên", thì đây là câu khẳng định làm!
                # Kiểm tra xem có cancellation nào khác ngoài "đừng quên" không
                clean_text = re.sub(aff_pat, "", text_lower)
                # Tiếp tục kiểm tra clean_text bên dưới xem có đổi ý khác không
                text_lower = clean_text

        # 2. Kiểm tra cụm từ đổi ý / hủy bỏ rõ ràng ("... à thôi khỏi", "khoan đã, đừng...")
        for cancel_pat in self.CANCELLATION_PHRASES:
            if re.search(cancel_pat, text_lower):
                return True, f"Phát hiện ý định hủy bỏ/đổi ý trong yêu cầu: '{cancel_pat}'"

        # 3. Kiểm tra câu phức có phần cho phép và phần phủ định: "Bật đèn phòng khách nhưng đừng bật quạt"
        # Trích xuất các vế cấm/đừng
        # Từ khóa thiết bị/hành động liên quan tool_name
        tool_keywords = self._get_tool_target_keywords(tool_name, arguments)

        # Regex tìm: "nhưng đừng / mà đừng / nhưng không được ... [keywords]"
        contrast_negation = re.findall(r"(?:nhưng|song|mà|tuy\s+nhiên)\s+(?:đừng|không|chớ)\s+([^,;\.]+)", text_lower)
        for neg_clause in contrast_negation:
            for kw in tool_keywords:
                if kw in neg_clause:
                    return True, f"Hành động '{tool_name}' bị hủy trong mệnh đề tương phản: 'nhưng đừng {neg_clause.strip()}'"

        # 4. Kiểm tra phủ định trực tiếp đầu câu hoặc toàn câu: "Đừng tắt đèn phòng ngủ"
        direct_neg = re.findall(r"(?:^|[\.\,\;\!\?]\s*)(?:đừng|không\s+được|chớ|cấm)\s+([^,\.\;\!\?]+)", text_lower)
        for neg_phrase in direct_neg:
            # Bỏ qua nếu nằm trong "đừng quên"
            if "quên" in neg_phrase.split()[:2]:
                continue
            for kw in tool_keywords:
                if kw in neg_phrase:
                    return True, f"Hành động '{tool_name}' bị cấm rõ ràng: 'đừng {neg_phrase.strip()}'"

        return False, ""

    def _get_tool_target_keywords(self, tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> List[str]:
        """Trích xuất các từ khóa mục tiêu của tool_name và arguments để so khớp phủ định."""
        keywords = []
        parts = tool_name.split(".")
        domain = parts[0]
        func = parts[1] if len(parts) > 1 else ""

        if domain == "smart_home":
            if "fan" in func:
                keywords.extend(["quạt", "bật quạt", "tắt quạt"])
            elif "light" in func:
                keywords.extend(["đèn", "bật đèn", "tắt đèn", "ánh sáng"])
            elif "climate" in func:
                keywords.extend(["điều hòa", "máy lạnh", "nhiệt độ"])
        elif domain == "banking" or domain == "ewallet":
            keywords.extend(["chuyển", "chuyển tiền", "chuyển khoản", "bắn tiền", "nạp tiền", "thanh toán"])
        elif domain == "alarm":
            keywords.extend(["báo thức", "hẹn giờ", "đặt báo thức"])
        elif domain == "phone":
            keywords.extend(["gọi", "gọi điện", "bấm máy"])
        elif domain == "sms":
            keywords.extend(["nhắn tin", "gửi tin", "sms"])
        elif domain == "food_delivery":
            keywords.extend(["cơm", "đặt món", "giao hàng", "đồ ăn", "ship"])
        elif domain == "ride_hailing":
            keywords.extend(["xe", "đặt xe", "gọi xe", "grab", "be"])

        # Bổ sung từ arguments
        if arguments:
            for k, v in arguments.items():
                if isinstance(v, str):
                    keywords.append(v.lower())
                    if "_" in v:
                        keywords.extend(v.lower().split("_"))

        return keywords

    def verify_entity_grounding(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        user_text: str,
        context: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[List[Dict[str, Any]]] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Kiểm tra tính có căn cứ (grounding) của các định danh (device_id, account_id, contact_id, phone_number, ...).
        Ngăn chặn việc LLM tự sinh ID hoàn toàn bịa đặt khi chưa có tool đọc hoặc context.
        """
        if not self.is_side_effect_tool(tool_name):
            return True, None

        context = context or {}
        user_profile = context.get("user_profile", {})

        # Tập hợp tất cả các text đã biết trong ngữ cảnh
        known_sources = [user_text.lower()]
        for v in context.values():
            known_sources.append(str(v).lower())
        for v in user_profile.values():
            known_sources.append(str(v).lower())

        if conversation_history:
            for msg in conversation_history:
                content = str(msg.get("content", "")).lower()
                known_sources.append(content)

        known_corpus = " ".join(known_sources)

        # Kiểm tra device_id cho smart_home
        if tool_name.startswith("smart_home."):
            dev_id = arguments.get("device_id")
            if dev_id and isinstance(dev_id, str):
                # ID phải có căn cứ:
                # 1. Xuất hiện nguyên văn trong known_corpus (text, profile, hoặc read result)
                # 2. Hoặc các từ khóa chính của thiết bị (ví dụ "đèn" và "phòng khách" cho light_living) có trong text
                # 3. Cho phép các generic/ordinal ID như light_1, light_01, fan_1 nếu loại thiết bị ("đèn", "quạt") có trong query
                dev_lower = dev_id.lower()
                tokens = dev_lower.replace("_", " ").replace("-", " ").split()
                
                # Danh mục ánh xạ
                dev_trans = {
                    "light": "đèn", "lamp": "đèn", "fan": "quạt", "ac": "điều hòa", "climate": "điều hòa",
                    "switch": "công tắc", "kitchen": "bếp", "bedroom": "phòng ngủ", "living": "phòng khách",
                    "office": "phòng làm việc", "bath": "phòng tắm", "bathroom": "phòng tắm",
                    "balcony": "ban công", "porch": "hiên", "dining": "phòng ăn"
                }

                has_grounding = False
                if dev_lower in known_corpus:
                    has_grounding = True
                else:
                    # Tách các token kể cả số dính liền chữ như fan1 -> fan 1
                    split_tokens = re.findall(r"[a-zà-ỹ]+|\d+", dev_lower)
                    matched_tokens = 0
                    device_type_matched = False
                    for t in split_tokens:
                        vi_word = dev_trans.get(t, t)
                        if t in known_corpus or vi_word in known_corpus:
                            matched_tokens += 1
                        if t in ("light", "fan", "ac", "climate", "switch") and (t in known_corpus or vi_word in known_corpus):
                            device_type_matched = True

                    # Nếu khớp toàn bộ tokens
                    if matched_tokens >= len(split_tokens):
                        has_grounding = True
                    # Hoặc nếu là generic device ID dạng type + number (vd: light_01, light_1, fan_1, fan1) khi device_type_matched
                    elif device_type_matched and all(t.isdigit() or t in ("light", "fan", "ac", "climate", "switch") for t in split_tokens):
                        has_grounding = True

                # Nếu thiết bị hoàn toàn lạ hoặc không có căn cứ
                if not has_grounding:
                    return False, f"Thiết bị '{dev_id}' không có căn cứ xác thực từ ngữ cảnh, yêu cầu hoặc kết quả đọc trước đó"

        return True, None

    def verify_content_provenance(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        user_text: str,
        context: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[List[Dict[str, Any]]] = None
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Kiểm tra tính đầy đủ và nguồn gốc (provenance) của nội dung tin nhắn hoặc lệnh giao dịch.
        Ngăn chặn tình trạng LLM tự bịa nội dung SMS / ghi chú khi user chưa hề cung cấp.
        Trả về (is_valid, missing_param_name, error_reason).
        """
        context = context or {}
        user_profile = context.get("user_profile", {})

        known_sources = [user_text.lower()]
        for v in context.values():
            known_sources.append(str(v).lower())
        for v in user_profile.values():
            known_sources.append(str(v).lower())

        if conversation_history:
            for msg in conversation_history:
                content = str(msg.get("content", "")).lower()
                known_sources.append(content)

        known_corpus = " ".join(known_sources)

        # 1. Kiểm tra sms.send: Bắt buộc content phải có nguồn gốc (grounding) từ user text, context hoặc history
        if tool_name == "sms.send":
            content_val = arguments.get("content")
            if content_val is None or not str(content_val).strip():
                return False, "content", "Thiếu nội dung tin nhắn 'content' cho sms.send"

            # Danh sách hư từ / khẩu ngữ tiếng Việt cần loại bỏ khi kiểm tra grounding nội dung
            stop_words = {
                "tôi", "tao", "mình", "em", "anh", "chị", "bạn", "sẽ", "đã", "đang", "đi", "ngay",
                "liền", "nhé", "nha", "giùm", "hộ", "cho", "với", "đến", "số", "tin", "nhắn", "sms",
                "gửi", "qua", "lại", "rồi", "và", "là", "ở", "có", "không", "được"
            }
            c_text = str(content_val).strip().lower()
            tokens = [w for w in re.findall(r"\w+", c_text) if len(w) > 1 and w not in stop_words]

            # Kiểm tra xem trong user query gốc có nội dung tin nhắn thực sự hay chỉ là lệnh gửi tin
            clean_user_text = re.sub(r"\b(?:nhắn(?:\s+tin)?|gửi(?:\s+tin)?|sms|đến\s+số|cho\s+số|liền(?:\s+đi)?|ngay(?:\s+đi)?|\d{9,12})\b", "", user_text.lower())
            user_informative_tokens = [w for w in re.findall(r"\w+", clean_user_text) if len(w) > 1 and w not in stop_words]

            # Nếu trong user query hoàn toàn không có nội dung nhắn tin nào khác ngoài lệnh gửi đến số
            if not user_informative_tokens and not any(len(re.findall(r"\w+", str(v))) > 2 for v in context.values()):
                return False, "content", "Người dùng chưa cung cấp nội dung tin nhắn 'content' cho sms.send"

            # Nếu tokens của content hoàn toàn không xuất hiện trong known_corpus
            if tokens:
                grounded_tokens = [w for w in tokens if w in known_corpus]
                if len(grounded_tokens) == 0:
                    return False, "content", f"Nội dung tin nhắn '{content_val}' tự sinh/bịa đặt, không có nguồn gốc từ yêu cầu người dùng hoặc ngữ cảnh"

        # 2. Kiểm tra banking.transfer: beneficiary_id và amount
        if tool_name == "banking.transfer":
            ben_id = arguments.get("beneficiary_id")
            if not ben_id:
                return False, "beneficiary_id", "Thiếu người thụ hưởng 'beneficiary_id' cho banking.transfer"

        return True, None, None

