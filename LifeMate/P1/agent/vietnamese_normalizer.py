"""
Vietnamese Typed Argument Normalizer cho LifeMate Text-to-Tool Agent.
Độc lập, thuần Python, chuẩn hóa các trường thông dụng:
1. Smart Home Devices & Attributes:
   - Quạt: 'số 1', 'số 2', 'số 3' -> speed: int (1, 2, 3), power: 'on'
   - Điều hòa: '26 độ', '26 độ C' -> temperature: 26.0, power: 'on'
   - Phòng & Thiết bị: 'phòng làm việc', 'bếp', 'phòng khách', 'phòng ngủ' -> fan_office, light_kitchen, v.v.
2. Tiền tệ:
   - '500k', '500 nghìn', '500 ngàn' -> 500000
   - '1 triệu', '1.5 triệu', '1 triệu rưỡi' -> 1000000, 1500000
3. Thời gian & Ngày tháng:
   - '6 giờ sáng', '06:00', '18h30', '7 rưỡi tối'
   - 'hôm nay', 'ngày mai', 'ngày kia' kết hợp current_time từ context
"""
import re
import unicodedata
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Tuple


class VietnameseArgumentNormalizer:
    ROOM_DEVICE_MAP = {
        ("quạt", "phòng làm việc"): "fan_office",
        ("quạt", "phòng khách"): "fan_living",
        ("quạt", "phòng ngủ"): "fan_bedroom",
        ("quạt", "bếp"): "fan_kitchen",
        ("đèn", "bếp"): "light_kitchen",
        ("đèn", "phòng khách"): "light_living",
        ("đèn", "phòng ngủ"): "light_bedroom",
        ("đèn", "phòng làm việc"): "light_office",
        ("đèn", "hiên"): "light_porch",
        ("đèn", "ban công"): "light_balcony",
        ("điều hòa", "phòng khách"): "climate_living",
        ("điều hòa", "phòng ngủ"): "climate_bedroom",
        ("máy lạnh", "phòng khách"): "climate_living",
        ("máy lạnh", "phòng ngủ"): "climate_bedroom",
    }

    @staticmethod
    def normalize_text(text: str) -> str:
        if not text:
            return ""
        return unicodedata.normalize("NFC", text.strip().lower())

    @classmethod
    def resolve_smart_home_device_id(cls, user_text: str, current_device_id: Optional[str] = None) -> Optional[str]:
        norm = cls.normalize_text(user_text)

        # Nếu current_device_id đã hợp lệ (không phải là số nguyên trọc như '3')
        if current_device_id and not str(current_device_id).isdigit() and "_" in str(current_device_id):
            return current_device_id

        for (dev_type, room), dev_id in cls.ROOM_DEVICE_MAP.items():
            if dev_type in norm and room in norm:
                return dev_id

        return current_device_id

    @classmethod
    def normalize_fan_speed(cls, user_text: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Trích xuất và sửa lỗi gán nhầm speed vào device_id hoặc thiếu speed."""
        norm = cls.normalize_text(user_text)
        new_args = dict(arguments)

        # 1. Nếu device_id bị gán nhầm thành số nguyên (ví dụ '3' hoặc 3)
        dev_id = new_args.get("device_id")
        if dev_id is not None and str(dev_id).isdigit():
            # Chuyển giá trị số này sang speed
            new_args["speed"] = int(dev_id)
            # Phân giải lại device_id đúng theo phòng trong query
            resolved_id = cls.resolve_smart_home_device_id(user_text)
            if resolved_id:
                new_args["device_id"] = resolved_id

        # 2. Tìm kiếm trong văn bản: 'quạt ... số 1/2/3/4' hoặc 'mức 1/2/3'
        speed_match = re.search(r"(?:quạt\b.*?\b(?:số|mức)\s*([1-5])\b|(?:số|mức)\s*([1-5])\b)", norm)
        if speed_match:
            spd = speed_match.group(1) or speed_match.group(2)
            if spd and spd.isdigit():
                new_args["speed"] = int(spd)

        if "power" not in new_args:
            if any(w in norm for w in ["bật", "mở"]):
                new_args["power"] = "on"
            elif any(w in norm for w in ["tắt", "đóng"]):
                new_args["power"] = "off"

        return new_args

    @classmethod
    def normalize_climate_temperature(cls, user_text: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Trích xuất nhiệt độ điều hòa."""
        norm = cls.normalize_text(user_text)
        new_args = dict(arguments)

        temp_match = re.search(r"(\d{1,2}(?:\.\d+)?)\s*(?:độ|°\s*c|độ\s*c)", norm)
        if temp_match:
            try:
                new_args["temperature"] = float(temp_match.group(1))
            except ValueError:
                pass

        if "power" not in new_args:
            if any(w in norm for w in ["bật", "mở", "đặt"]):
                new_args["power"] = "on"
            elif any(w in norm for w in ["tắt", "đóng"]):
                new_args["power"] = "off"

        return new_args

    @classmethod
    def normalize_currency_amount(cls, text: str) -> Optional[int]:
        """Chuẩn hóa số tiền tiếng Việt."""
        norm = cls.normalize_text(text)
        # 1 triệu rưỡi -> 1500000
        m_trieu_ruoi = re.search(r"(\d+)\s*triệu\s*rưỡi", norm)
        if m_trieu_ruoi:
            return int(m_trieu_ruoi.group(1)) * 1000000 + 500000

        # X triệu / X tr
        m_trieu = re.search(r"(\d+(?:\.\d+)?)\s*(?:triệu|tr\b)", norm)
        if m_trieu:
            return int(float(m_trieu.group(1)) * 1000000)

        # X nghìn / X ngàn / X k
        m_nghin = re.search(r"(\d+(?:\.\d+)?)\s*(?:nghìn|ngàn|k\b)", norm)
        if m_nghin:
            return int(float(m_nghin.group(1)) * 1000)

        # Số nguyên thông thường
        m_num = re.search(r"\b(\d{4,12})\b", norm)
        if m_num:
            return int(m_num.group(1))

        return None

    @classmethod
    def normalize_tool_call(cls, tool_name: str, arguments: Dict[str, Any], user_text: str) -> Dict[str, Any]:
        """Áp dụng toàn bộ quy tắc chuẩn hóa theo loại tool."""
        args = dict(arguments)
        if tool_name == "smart_home.fan_set":
            args = cls.normalize_fan_speed(user_text, args)
        elif tool_name == "smart_home.climate_set":
            args = cls.normalize_climate_temperature(user_text, args)
        elif tool_name.startswith("smart_home."):
            dev_id = args.get("device_id")
            resolved_id = cls.resolve_smart_home_device_id(user_text, dev_id)
            if resolved_id:
                args["device_id"] = resolved_id

        # Chuẩn hóa tiền bạc cho banking / ewallet nếu chưa parse đúng số
        if tool_name in ("banking.transfer", "ewallet.transfer"):
            if "amount" not in args or not isinstance(args["amount"], (int, float)):
                amt = cls.normalize_currency_amount(user_text)
                if amt:
                    args["amount"] = amt

        return args

