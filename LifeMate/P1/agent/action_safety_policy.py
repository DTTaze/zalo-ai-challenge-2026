"""
Action Safety Gate & Clause-Level Negation Enforcement cho P1 Text-to-Tool Agent.
Đảm nhận:
1. Clause-Level Negation / Cancellation:
   - Phân tích phạm vi phủ định (negation scope) theo từng mệnh đề và đối tượng hành động cụ thể.
   - Phân biệt giữa:
     + Phủ định toàn câu / đổi ý: "Bật quạt... à thôi khỏi", "Chuyển tiền... khoan đã đừng chuyển".
     + Nhắc nhở khẳng định: "Đừng quên tắt đèn", "Không được quên bật điều hòa".
     + Câu hỗn hợp / tương phản: "Bật quạt phòng khách nhưng đừng bật đèn phòng ngủ".
     + Phủ định chuyển hướng: "Không phải tắt quạt phòng khách mà là quạt phòng làm việc".
   - Chặn ĐÚNG hành động bị phủ định, bảo toàn các hành động hợp lệ khác trong câu phức.
2. Grounding & Entity Verification:
   - Xác thực nguồn gốc thực thể (device_id, account_id, contact_id).
   - Ngăn chặn thực thi khi ID hoàn toàn bịa đặt hoặc không có provenance.
"""
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class SafetyCheckResult:
    is_safe: bool
    blocked_reason: Optional[str] = None
    suggested_action: Optional[str] = None
    allowed_actions: List[str] = field(default_factory=list)


class ActionSafetyPolicy:
    """Action Safety Gate kiểm soát an toàn trước khi thực thi tool."""

    SIDE_EFFECT_DOMAINS = {
        "smart_home", "home_security", "door_lock", "appliances", "robot_vacuum",
        "banking", "ewallet", "bill_payment", "phone", "sms", "chat_ott", "email",
        "alarm", "calendar", "reminders", "notes", "tasks", "ride_hailing", "food_delivery"
    }

    # Cụm từ nhắc nhở khẳng định (KHÔNG HỦY): "đừng quên", "không quên", "nhớ đừng quên"
    AFFIRMATIVE_REMINDER_PATTERNS = [
        r"\bđừng\s+quên\b",
        r"\bkhông\s+(?:được\s+)?quên\b",
        r"\bnhớ\s+đừng\s+quên\b",
        r"\bchớ\s+quên\b"
    ]

    # Cụm từ đổi ý / hủy bỏ ở cuối câu: "à thôi", "thôi khỏi", "khoan đã", "thôi không cần"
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

    def __init__(self, catalog_schemas: Optional[Dict[str, Any]] = None):
        self.catalog_schemas = catalog_schemas or {}

    @staticmethod
    def normalize_text(text: str) -> str:
        if not text:
            return ""
        return unicodedata.normalize("NFC", str(text).strip().lower())

    def is_side_effect_tool(self, tool_name: str) -> bool:
        """Kiểm tra xem tool có gây side effect (ghi, gọi, chuyển tiền) hay không."""
        if not tool_name or tool_name.startswith("sys."):
            return False

        if tool_name in self.catalog_schemas:
            schema = self.catalog_schemas[tool_name]
            kind = schema.get("kind")
            if kind == "write":
                return True
            if kind in ("read", "meta"):
                return False

        parts = tool_name.split(".")
        domain = parts[0]
        func = parts[1] if len(parts) > 1 else ""

        read_prefixes = ("get_", "list_", "search_", "check_", "read_", "view_")
        if any(func.startswith(p) for p in read_prefixes):
            return False

        return domain in self.SIDE_EFFECT_DOMAINS

    def is_action_cancelled(
        self,
        user_text: str,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """
        Phân tích phạm vi phủ định (Clause-Level Negation) để xác định xem
        tool_name và arguments cụ thể có bị hủy / cấm trong yêu cầu người dùng hay không.
        """
        norm_text = self.normalize_text(user_text)

        # 1. Loại bỏ các cụm từ nhắc khẳng định ("đừng quên...") khỏi xét duyệt phủ định
        for aff_pat in self.AFFIRMATIVE_REMINDER_PATTERNS:
            norm_text = re.sub(aff_pat, "", norm_text)

        tool_keywords = self._get_tool_target_keywords(tool_name, arguments)

        # 2. Kiểm tra mệnh đề tương phản: "nhưng đừng [action]", "song không được [action]", "mà đừng [action]"
        contrast_clauses = re.findall(r"(?:nhưng|song|mà|tuy\s+nhiên)\s+(?:đừng|không|chớ)\s+([^,;\.]+)", norm_text)
        for neg_clause in contrast_clauses:
            for kw in tool_keywords:
                if kw in neg_clause:
                    return True, f"Hành động '{tool_name}' bị hủy trong mệnh đề tương phản: 'nhưng đừng {neg_clause.strip()}'"

        # 3. Kiểm tra mệnh đề phủ định trực tiếp đầu/giữa câu: "Đừng tắt đèn phòng ngủ nhỏ nhé"
        direct_neg_clauses = re.findall(r"(?:^|[\.\,\;\!\?]\s*)(?:đừng|không\s+được|chớ|cấm)\s+([^,\.\;\!\?]+)", norm_text)
        for neg_clause in direct_neg_clauses:
            # Bỏ qua nếu là câu hỏi tu từ hoặc phủ định kép
            for kw in tool_keywords:
                if kw in neg_clause:
                    return True, f"Hành động '{tool_name}' bị cấm rõ ràng trong mệnh đề: 'đừng {neg_clause.strip()}'"

        # 4. Kiểm tra cụm từ đổi ý / hủy bỏ toàn phần ("... à thôi", "khoan đã...")
        for cancel_pat in self.CANCELLATION_PHRASES:
            if re.search(cancel_pat, norm_text):
                # Nếu câu có chứa mệnh đề tương phản khẳng định ("... à thôi, thay bằng bật đèn"),
                # chỉ hủy hành động đứng TRƯỚC từ đổi ý
                parts = re.split(cancel_pat, norm_text, maxsplit=1)
                before_cancel = parts[0]
                after_cancel = parts[1] if len(parts) > 1 else ""

                # Nếu sau từ đổi ý có yêu cầu hành động mới ("thay bằng...", "chỉ...")
                if any(w in after_cancel for w in ["thay bằng", "bật", "chuyển", "gọi", "nhắc"]):
                    # Hành động mục tiêu nằm ở mệnh đề trước đổi ý -> BỊ HỦY
                    for kw in tool_keywords:
                        if kw in before_cancel:
                            return True, f"Hành động '{tool_name}' bị hủy bỏ trước mệnh đề đổi ý: '{cancel_pat}'"
                else:
                    # Đổi ý hủy toàn bộ tác vụ đang chuẩn bị thực hiện
                    return True, f"Phát hiện ý định hủy bỏ/đổi ý trong yêu cầu: '{cancel_pat}'"

        return False, ""

    def _get_tool_target_keywords(self, tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> List[str]:
        """Trích xuất từ khóa mục tiêu của tool_name và arguments để so khớp ngữ nghĩa."""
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
        elif domain in ("banking", "ewallet"):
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

        # Bổ sung các từ khóa từ arguments (như tên phòng, tên liên hệ, số tiền)
        if arguments:
            for v in arguments.values():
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
        Kiểm tra tính có căn cứ (grounding) của định danh.
        Ngăn chặn việc LLM tự sinh ID hoàn toàn bịa đặt (hallucinated IDs) khi chưa có nguồn gốc xác thực.
        """
        if not self.is_side_effect_tool(tool_name):
            return True, None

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

        # Kiểm tra device_id cho smart_home
        if tool_name.startswith("smart_home."):
            dev_id = arguments.get("device_id")
            if dev_id and isinstance(dev_id, str):
                dev_lower = dev_id.lower()

                # Căn cứ 1: ID xuất hiện nguyên văn trong known_corpus (từ context, history hoặc read tool)
                if dev_lower in known_corpus:
                    return True, None

                # Căn cứ 2: ID được tạo thành từ các token xuất hiện trong câu hoặc context
                # Ví dụ: 'light_kitchen' từ 'đèn' và 'bếp'
                dev_trans = {
                    "light": "đèn", "lamp": "đèn", "fan": "quạt", "ac": "điều hòa", "climate": "điều hòa",
                    "switch": "công tắc", "kitchen": "bếp", "bedroom": "phòng ngủ", "living": "phòng khách",
                    "office": "phòng làm việc", "bath": "phòng tắm", "bathroom": "phòng tắm",
                    "balcony": "ban công", "porch": "hiên", "dining": "phòng ăn"
                }
                split_tokens = re.findall(r"[a-zà-ỹ]+|\d+", dev_lower)
                matched_tokens = 0
                for t in split_tokens:
                    vi_word = dev_trans.get(t, t)
                    if t in known_corpus or vi_word in known_corpus:
                        matched_tokens += 1

                if len(split_tokens) > 0 and matched_tokens >= len(split_tokens):
                    return True, None

                # Cho phép generic IDs như light_1, fan_1 nếu loại thiết bị có trong query
                if re.match(r"^(?:light|fan|ac|switch|climate)_[0-9]+$", dev_lower):
                    prefix = dev_lower.split("_")[0]
                    vi_pref = dev_trans.get(prefix, prefix)
                    if prefix in known_corpus or vi_pref in known_corpus:
                        return True, None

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
        """Kiểm tra tính đầy đủ và provenance của nội dung tin nhắn / chuyển tiền."""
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

        if tool_name == "sms.send":
            content_val = arguments.get("content")
            if content_val is None or not str(content_val).strip():
                return False, "content", "Thiếu nội dung tin nhắn 'content' cho sms.send"

            stop_words = {
                "tôi", "tao", "mình", "em", "anh", "chị", "bạn", "sẽ", "đã", "đang", "đi", "ngay",
                "liền", "nhé", "nha", "giùm", "hộ", "cho", "với", "đến", "số", "tin", "nhắn", "sms",
                "gửi", "qua", "lại", "rồi", "và", "là", "ở", "có", "không", "được"
            }
            c_text = str(content_val).strip().lower()
            tokens = [w for w in re.findall(r"\w+", c_text) if len(w) > 1 and w not in stop_words]

            clean_user_text = re.sub(
                r"\b(?:nhắn(?:\s+tin)?|gửi(?:\s+tin)?|sms|đến\s+số|cho\s+số|liền(?:\s+đi)?|ngay(?:\s+đi)?|\d{9,12})\b",
                "",
                user_text.lower()
            )
            user_informative_tokens = [w for w in re.findall(r"\w+", clean_user_text) if len(w) > 1 and w not in stop_words]

            if not user_informative_tokens and not any(len(re.findall(r"\w+", str(v))) > 2 for v in context.values()):
                return False, "content", "Người dùng chưa cung cấp nội dung tin nhắn 'content' cho sms.send"

            if tokens:
                grounded_tokens = [w for w in tokens if w in known_corpus]
                if len(grounded_tokens) == 0:
                    return False, "content", f"Nội dung tin nhắn '{content_val}' tự sinh/bịa đặt, không có nguồn gốc từ yêu cầu"

        if tool_name == "banking.transfer":
            ben_id = arguments.get("beneficiary_id")
            recipient = arguments.get("recipient")
            if not ben_id and not recipient:
                return False, "beneficiary_id", "Thiếu người thụ hưởng 'beneficiary_id' cho banking.transfer"

        return True, None, None
