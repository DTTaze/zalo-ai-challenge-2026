from typing import Any, Dict, List, Optional, Set
import logging
from shared.tool_gateway import ToolGatewayProtocol

logger = logging.getLogger(__name__)


class ZAICToolGateway(ToolGatewayProtocol):
    """
    Adapter kết nối giữa P1 (Agent) và Execution Engine P0 (ToolEnv / SDK).
    Tuân thủ nghiêm ngặt ToolGatewayProtocol:
    - Nhận tool_name và parameters (dict).
    - Map chính xác sang API thực tế của ToolEnv: env.call(name=tool_name, arguments=parameters).
    - Không can thiệp sửa đổi tên hay nội dung parameters.
    - Duy trì đúng một ToolEnv cho mỗi sample session.
    - Lấy trace get_tool_calls() và get_state_hash() trực tiếp từ ToolEnv.
    - Hỗ trợ Dependency Injection (cho phép truyền mock/fake env cho unit tests).
    """

    def __init__(self, env: Any):
        """
        Khởi tạo Gateway với instance ToolEnv (thực hoặc fake qua Dependency Injection).
        """
        if env is None:
            raise ValueError("ToolEnv instance không được là None")
        self._env = env

    @property
    def env(self) -> Any:
        return self._env

    def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Thực thi tool qua ToolEnv.
        - Map tool_name -> name
        - Map parameters -> arguments
        - Giữ nguyên exception từ hạ tầng nếu có, không nuốt lỗi bất thường.
        """
        if not isinstance(tool_name, str) or not tool_name.strip():
            raise ValueError("tool_name phải là chuỗi không rỗng")
        if not isinstance(parameters, dict):
            raise TypeError("parameters phải là dictionary")

        try:
            # Gọi trực tiếp qua ToolEnv API đã xác minh: env.call(name, arguments)
            result = self._env.call(name=tool_name, arguments=parameters)
            if not isinstance(result, dict):
                return {"ok": False, "error": f"ToolEnv trả về định dạng không hợp lệ: {type(result)}"}
            return result
        except Exception as e:
            logger.exception("Ngoại lệ phát sinh khi gọi ToolEnv.call: %s", e)
            raise

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        """
        Lấy danh sách ordered trace các cuộc gọi thực tế từ ToolEnv.
        """
        return self._env.get_tool_calls()

    def get_state_hash(self) -> str:
        """
        Lấy mã hash SHA256 (64 hex characters) trực tiếp từ ToolEnv.
        """
        return self._env.get_state_hash()

    def get_allowed_tools(self) -> Set[str]:
        """
        Truy xuất danh sách tên các tools được cấp quyền trong sample hiện tại.
        """
        if hasattr(self._env, "allowed"):
            return set(self._env.allowed)
        return set()

    def get_tool_schemas(self) -> Dict[str, Any]:
        """
        Truy xuất catalog schema của các tools trong môi trường.
        """
        if hasattr(self._env, "tools"):
            return dict(self._env.tools)
        return {}

    def validate_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Kiểm tra tính hợp lệ của tham số mà không thực thi và không ghi vào trace calls.
        """
        if hasattr(self._env, "validate"):
            return self._env.validate(name=tool_name, arguments=parameters)
        return {"ok": True}

