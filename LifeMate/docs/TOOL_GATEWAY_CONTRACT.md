# Tool Gateway Contract — Interface kết nối P0 và P1

Tài liệu này định nghĩa giao ước kết nối (Contract / Interface) giữa **P1 (Text-to-Tool Agent)** và **P0 (Tool Execution Engine)** nhằm cô lập hoàn toàn môi trường và đảm bảo tính module hóa.

---

## 1. Mục đích
- Ngăn chặn Agent P1 phụ thuộc vào cấu trúc file nội bộ của `zaic_tools` hoặc can thiệp trực tiếp vào file hệ thống.
- Cung cấp một lớp trừu tượng (abstraction layer) giúp có thể dễ dàng mock, test độc lập hoặc đổi backend thực thi mà không làm thay đổi logic Agent.

---

## 2. Python Protocol Definition

Vị trí file: `shared/tool_gateway.py`

```python
from typing import Any, Dict, List, Protocol

class ToolGatewayProtocol(Protocol):
    """
    Contract giữa P1 (Agent) và Execution Engine (P0 ToolEnv / SDK).
    """

    def call_tool(self, tool_name: str, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """
        Thực thi tool theo tên và tham số.
        
        Args:
            tool_name: Tên tool đầy đủ dạng 'app.action' (ví dụ: 'calendar.create_event')
            parameters: Dictionary chứa các tham số truyền cho tool
            
        Returns:
            Dict:
                - ok (bool): True nếu thực thi thành công, False nếu thất bại.
                - error (str, optional): Mô tả nguyên nhân lỗi nếu thất bại.
                - Dữ liệu trả về cụ thể của tool (nếu có).
        """
        ...

    def get_tool_calls(self) -> List[Dict[str, Any]]:
        """
        Lấy danh sách các lệnh tool đã gọi thành công trong phiên làm việc.
        """
        ...

    def get_state_hash(self) -> str:
        """
        Lấy mã hash SHA256 (64 hex characters) của trạng thái hiện hành.
        """
        ...
```

---

## 3. Quy tắc giao tiếp cho P1 Agent
1. **Chỉ gọi qua Gateway:** Mọi hành động tương tác với môi trường đều phải thông qua hàm `call_tool`.
2. **Xử lý phản hồi lỗi an toàn:** Khi nhận kết quả `ok == False`, P1 Agent phải phân tích trường `error` để thực hiện self-correction (tự sửa đổi tham số hoặc dừng lại), không được cố gọi lặp lại cùng một tham số lỗi.
3. **Trace thu thập tự động:** Không tự lưu trace thủ công nếu không cần thiết; sử dụng `get_tool_calls()` của Gateway để lấy chuỗi lệnh chuẩn hóa.

