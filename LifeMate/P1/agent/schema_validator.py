"""
Schema Validator cho P1 Text-to-Tool Agent.
Xác thực parsed tool action đối chiếu với danh mục JSON Schema thực tế của P0
và tập allowed_tools được cấp quyền.
"""
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set
import jsonschema
from P1.agent.action_parser import ActionType, ParsedAction


@dataclass
class ValidationResult:
    is_valid: bool
    error_code: Optional[str] = None
    error_field: Optional[str] = None
    error_message: Optional[str] = None


class SchemaValidator:
    """
    Validator kiểm tra tính hợp lệ của action trước khi gửi tới ToolGateway.
    - Tuyệt đối không gọi ToolGateway hay ToolEnv.
    - Tuyệt đối không thay đổi app state hay can thiệp file môi trường.
    - Không tự ép kiểu dữ liệu hoặc đổi ID tham số.
    """

    def __init__(self, tool_schemas: Dict[str, Any]):
        """
        tool_schemas: Catalog schemas gốc từ P0 (env.tools)
        """
        self.tool_schemas = tool_schemas

    def validate(
        self,
        action: ParsedAction,
        allowed_tools: Optional[Set[str]] = None
    ) -> ValidationResult:
        # Nếu action là FINISH hoặc UNSTRUCTURED_TEXT thì không cần validate tool schema
        if action.action_type == ActionType.FINISH:
            return ValidationResult(is_valid=True)

        if action.action_type == ActionType.UNSTRUCTURED_TEXT:
            return ValidationResult(
                is_valid=False,
                error_code="UNSTRUCTURED_TEXT",
                error_message="Model sinh ra phản hồi văn bản tự do thay vì cấu trúc tool_call"
            )

        if action.action_type == ActionType.MALFORMED:
            return ValidationResult(
                is_valid=False,
                error_code="MALFORMED_OUTPUT",
                error_message=action.error_message or "Định dạng output không hợp lệ"
            )

        # ActionType.CALL
        tool_name = action.tool_name
        arguments = action.arguments if action.arguments is not None else {}

        if not tool_name:
            return ValidationResult(
                is_valid=False,
                error_code="MISSING_TOOL_NAME",
                error_message="Action thiếu tool_name"
            )

        # 1. Kiểm tra quyền truy cập công cụ (allowed_tools check)
        if allowed_tools is not None and tool_name not in allowed_tools:
            return ValidationResult(
                is_valid=False,
                error_code="TOOL_NOT_ALLOWED",
                error_field="tool_name",
                error_message=f"Tool '{tool_name}' không nằm trong danh sách được cấp quyền (allowed_tools) cho sample này"
            )

        # 2. Kiểm tra tool có tồn tại trong catalog của P0 hay không
        if tool_name not in self.tool_schemas:
            return ValidationResult(
                is_valid=False,
                error_code="TOOL_NOT_FOUND",
                error_field="tool_name",
                error_message=f"Tool '{tool_name}' không tồn tại trong danh mục catalog của hệ thống"
            )

        # 3. Lấy JSON Schema tương ứng từ catalog
        schema_def = self.tool_schemas[tool_name]
        parameters_schema = schema_def.get("parameters", {})

        # 4. Xác thực arguments bằng jsonschema
        try:
            jsonschema.validate(instance=arguments, schema=parameters_schema)
        except jsonschema.exceptions.ValidationError as e:
            # Trích xuất field vi phạm và mã lỗi cụ thể
            failed_field = e.path[-1] if e.path else (e.validator_value if e.validator == "required" else None)
            return ValidationResult(
                is_valid=False,
                error_code=f"SCHEMA_{e.validator.upper()}",
                error_field=str(failed_field),
                error_message=f"Lỗi schema ({e.validator}): {e.message}"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                error_code="SCHEMA_VALIDATION_ERROR",
                error_message=str(e)
            )

        # 5. Kiểm tra tính hợp lệ đặc biệt cho sys.ask_missing_info
        if tool_name == "sys.ask_missing_info":
            target_tool = arguments.get("tool_name")
            params = arguments.get("params")
            if not isinstance(target_tool, str) or not target_tool:
                return ValidationResult(
                    is_valid=False,
                    error_code="INVALID_MISSING_INFO",
                    error_field="tool_name",
                    error_message="sys.ask_missing_info yêu cầu 'tool_name' là chuỗi tên tool hợp lệ"
                )
            if not isinstance(params, list) or len(params) == 0:
                return ValidationResult(
                    is_valid=False,
                    error_code="INVALID_MISSING_INFO",
                    error_field="params",
                    error_message="sys.ask_missing_info yêu cầu 'params' là danh sách không rỗng các tham số bị thiếu"
                )

        return ValidationResult(is_valid=True)

