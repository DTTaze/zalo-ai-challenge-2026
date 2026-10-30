from typing import Any, Dict, Protocol, List, runtime_checkable

@runtime_checkable
class ToolGatewayProtocol(Protocol):
    """
    Chuẩn Interface (Contract) giữa P1 (Agent) và Execution Engine (P0 ToolEnv / SDK).
    P1 Agent chỉ được phép tương tác với môi trường thông qua interface này,
    tuyệt đối không đọc trực tiếp file state.json hay can thiệp internal state của ToolEnv.
    """

    def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Thực thi một tool theo tên và tham số.
        Trả về dict kết quả chuẩn hóa:
        - ok (bool): True nếu thành công, False nếu lỗi.
        - error (str, optional): Thông báo lỗi nếu thất bại.
        - kết quả các trường dữ liệu tương ứng của tool.
        """
        ...

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        """
        Lấy danh sách các lệnh tool đã thực thi trong phiên làm việc hiện tại.
        """
        ...

    def get_state_hash(self) -> str:
        """
        Lấy mã hash SHA256 đại diện cho trạng thái hiện tại.
        """
        ...

