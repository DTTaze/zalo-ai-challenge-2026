"""
Runtime Entity Resolver cho P1 LifeMate Agent.
Giải quyết định danh thực thể (devices, contacts, bills, accounts) hoàn toàn động:
- Tra cứu danh sách thiết bị/thực thể từ ngữ cảnh (context), lịch sử hội thoại (conversation_history),
  hoặc kết quả từ các bước đọc tool (tool observations).
- Đối chiếu thuộc tính tiếng Việt (tên phòng, loại thiết bị, nhãn người dùng) với ID thật trong hệ thống.
- Cấm suy diễn ID tĩnh (như gán cứng 'fan_office').
- Nếu không tìm thấy hoặc mơ hồ giữa nhiều thiết bị, trả về None để kích hoạt tool đọc hoặc hỏi thông tin.
"""
import re
import unicodedata
from typing import Any, Dict, List, Optional, Set, Tuple


class RuntimeEntityResolver:
    """Bộ phân giải định danh thực thể theo thời gian thực (Dynamic Entity Grounding)."""

    @staticmethod
    def normalize_text(text: str) -> str:
        if not text:
            return ""
        return unicodedata.normalize("NFC", str(text).strip().lower())

    @classmethod
    def resolve_device_id_from_observations(
        cls,
        user_text: str,
        device_type: Optional[str],
        observations: List[Dict[str, Any]]
    ) -> Optional[str]:
        """
        Tìm device_id phù hợp nhất từ danh sách devices quan sát được trong ToolEnv/Gateway.
        devices: [{'id': 'fan_office', 'name': 'quạt phòng làm việc', 'type': 'fan', 'room': 'phòng làm việc', ...}]
        """
        norm_query = cls.normalize_text(user_text)

        # Trích xuất danh sách tất cả các devices từ các observation
        devices_pool: List[Dict[str, Any]] = []
        for obs in observations:
            if isinstance(obs, dict):
                # Trường hợp smart_home.get_status trả về {'devices': [...]}
                dev_list = obs.get("devices") or obs.get("items") or []
                if isinstance(dev_list, list):
                    for d in dev_list:
                        if isinstance(d, dict) and "id" in d:
                            devices_pool.append(d)
                # Trường hợp tool trả về 1 item cụ thể
                if "id" in obs and ("room" in obs or "type" in obs):
                    devices_pool.append(obs)

        if not devices_pool:
            return None

        candidates = []
        for dev in devices_pool:
            d_id = str(dev.get("id", ""))
            d_name = cls.normalize_text(dev.get("name", ""))
            d_type = cls.normalize_text(dev.get("type", ""))
            d_room = cls.normalize_text(dev.get("room", ""))

            # Lọc theo device_type nếu có
            if device_type and d_type and device_type not in d_type and d_type not in device_type:
                continue

            # Đánh giá điểm khớp với user_text
            score = 0
            if d_id.lower() in norm_query:
                score += 10
            if d_name and d_name in norm_query:
                score += 5
            if d_room and d_room in norm_query:
                score += 3
            if d_type and d_type in norm_query:
                score += 1

            if score > 0:
                candidates.append((score, d_id))

        if not candidates:
            return None

        # Sắp xếp theo điểm số cao nhất
        candidates.sort(key=lambda x: x[0], reverse=True)
        best_score, best_id = candidates[0]

        # Nếu có sự mơ hồ (nhiều thiết bị cùng điểm cao nhất), không đoán liều
        top_candidates = [c for c in candidates if c[0] == best_score]
        if len(top_candidates) > 1 and best_score < 5:
            return None

        return best_id

    @classmethod
    def resolve_device_id_from_context(
        cls,
        user_text: str,
        tool_name: str,
        context: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[List[Dict[str, Any]]] = None
    ) -> Optional[str]:
        """
        Tìm device_id từ context (ví dụ device_list trong context) hoặc từ các turn đọc trước trong history.
        """
        observations: List[Dict[str, Any]] = []

        if context:
            devices = context.get("devices") or context.get("smart_home_devices")
            if isinstance(devices, list):
                observations.append({"devices": devices})

        if conversation_history:
            import json
            for msg in conversation_history:
                if msg.get("role") == "tool":
                    content = msg.get("content", "")
                    try:
                        data = json.loads(content)
                        if isinstance(data, dict):
                            observations.append(data)
                    except Exception:
                        pass

        # Xác định device_type cơ bản từ tool_name
        dev_type = None
        if "fan" in tool_name:
            dev_type = "fan"
        elif "light" in tool_name:
            dev_type = "light"
        elif "climate" in tool_name or "ac" in tool_name:
            dev_type = "climate"
        elif "switch" in tool_name:
            dev_type = "switch"

        return cls.resolve_device_id_from_observations(
            user_text=user_text,
            device_type=dev_type,
            observations=observations
        )

