"""
Missing Information Policy cho P1 Text-to-Tool Agent.
Đảm nhận:
- Phát hiện khi yêu cầu của người dùng thiếu các tham số bắt buộc.
- Phân biệt giữa:
  1. Tham số thiếu đã có thể giải quyết qua context (profile, current location, history).
  2. Tham số thiếu có thể giải quyết bằng cách gọi tool đọc trước (read tools).
  3. Tham số thực sự thiếu và không thể suy luận -> Yêu cầu sinh `sys.ask_missing_info`.
- Tuyệt đối không tự suy đoán thông tin nhạy cảm: số tiền, tài khoản ngân hàng, địa chỉ chưa xác định, v.v.
"""
from typing import Any, Dict, List, Optional, Set
from P1.agent.action_parser import ActionType, ParsedAction


class MissingInfoPolicy:
    def __init__(self, catalog_schemas: Dict[str, Any]):
        self.catalog_schemas = catalog_schemas

    def check_missing_parameters(
        self,
        tool_name: str,
        provided_args: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[List[Dict[str, Any]]] = None
    ) -> List[str]:
        """
        Kiểm tra danh sách các tham số bắt buộc (required) còn thiếu cho tool_name.
        """
        if tool_name not in self.catalog_schemas:
            return []

        schema_def = self.catalog_schemas[tool_name]
        parameters_schema = schema_def.get("parameters", {})
        required_fields: List[str] = parameters_schema.get("required", [])

        missing = []
        for field in required_fields:
            val = provided_args.get(field)
            if val is None or val == "":
                missing.append(field)

        # Kiểm tra x-one-of trong schema
        # Nếu schema định nghĩa x-one-of (ví dụ [["contact_id"], ["phone_number"]])
        # và không có trường nào trong nhóm được cung cấp -> thêm danh sách các lựa chọn
        x_one_of = parameters_schema.get("x-one-of", [])
        for group in x_one_of:
            has_group_field = any(provided_args.get(f) is not None and provided_args.get(f) != "" for f in group)
            if not has_group_field:
                for f in group:
                    if f not in missing:
                        missing.append(f)

        return missing

    def can_ground_from_context(
        self,
        tool_name: str,
        missing_param: str,
        context: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[List[Dict[str, Any]]] = None
    ) -> Optional[Any]:
        """
        Kiểm tra xem tham số thiếu có thể lấy trực tiếp từ context, user_profile hoặc conversation_history không.
        - ride_hailing.book: 'dropoff'/'pickup' là 'nhà' -> home_address; pickup -> location.
        - banking.transfer: 'from_account_id' -> default_account/bank_account trong profile hoặc context.
        - email.send: 'to' -> nếu có trong conversation_history hoặc profile.
        """
        # 1. Tra cứu từ conversation_history trước
        if conversation_history:
            for turn in reversed(conversation_history):
                content = str(turn.get("content", ""))
                if missing_param == "to" and ("@" in content):
                    import re
                    match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", content)
                    if match:
                        return match.group(0)

        if not context:
            return None

        user_profile = context.get("user_profile", {})

        if tool_name == "ride_hailing.book":
            if missing_param == "dropoff" and "home_address" in user_profile:
                return user_profile["home_address"]
            if missing_param == "pickup" and "location" in context:
                return context["location"]

        if tool_name == "banking.transfer":
            if missing_param == "from_account_id":
                if "default_account" in user_profile:
                    return user_profile["default_account"]
                if "account_id" in user_profile:
                    return user_profile["account_id"]
                if "from_account_id" in context:
                    return context["from_account_id"]

        if tool_name == "email.send":
            if missing_param == "from" and "email" in user_profile:
                return user_profile["email"]

        return None

    def build_ask_missing_info_action(
        self,
        target_tool: str,
        missing_params: List[str]
    ) -> ParsedAction:
        """
        Tạo cấu trúc ParsedAction gọi sys.ask_missing_info chuẩn schema P0.
        """
        return ParsedAction(
            action_type=ActionType.CALL,
            tool_name="sys.ask_missing_info",
            arguments={
                "tool_name": target_tool,
                "params": missing_params
            }
        )

