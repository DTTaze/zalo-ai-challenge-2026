"""Tool decision prompt and guided JSON contract generated from the tool registry."""

from __future__ import annotations

from typing import Any

from src.domain.tools.registry import TOOL_REGISTRY, tool_names


def build_tool_guide() -> str:
    names = "|".join(tool_names())
    lines = [
        "Bạn lập kế hoạch truy vấn dữ liệu DataMate. Trả đúng một đối tượng JSON:",
        f'- {{"mode":"tool","tool":"{names}","args":{{...}}}}',
        '- {"mode":"final","type":"number|percent|string|date|boolean|list|table|unanswerable|abstain","answer":...}',
        '- {"mode":"python","reason":"tool hiện có không biểu diễn được phép tính"}',
        "",
        "Cấu trúc args các tool chính:",
    ]
    for spec in TOOL_REGISTRY.values():
        example = f" {spec.example}" if spec.example else ""
        lines.append(f"- `{spec.name}`: {spec.description}{example}")
    lines.extend((
        "",
        "Quy tắc bắt buộc:",
        "1. BÁN CHẠY NHẤT / BÁN NHIỀU NHẤT (Rulebook §3): dùng revenue_clean mode=rank với metric sum số lượng theo đơn vị cơ bản (number_kind=qty), loại cả đơn huỷ/trả. Nếu cột lượng nguồn chưa quy đổi, truyền metric.unit_conversion: với bảng quy đổi dùng rules_table, product_column, unit_column, rule_product_column, rule_unit_column, factor_column, base_unit_column; với quy tắc trong README dùng source='readme', product_column, unit_column. Nếu cột đã là Số lượng lẻ/quy đổi, không truyền unit_conversion. Không dùng doanh thu trừ khi hỏi rõ 'doanh thu cao nhất'.",
        "2. BẢNG CÔNG NỢ / TOP KHÁCH NỢ: Cột 1 LUÔN LẤY TÊN KHÁCH HÀNG (từ cột Tên/Đối tác/Bên mua), chỉ dùng mã khách nếu hoàn toàn không có cột tên.",
        "3. GIÁ NHẬP BÌNH QUÂN: dùng weighted_avg với [đơn giá, số lượng nhập] sau khi loại phiếu huỷ; không lấy trung bình cộng các đơn giá.",
        "4. Chỉ dùng tên bảng/cột có trong danh mục. Không bịa đặt.",
        "5. Sau kết quả tool: nếu đủ dữ liệu trả mode=final; nếu thiếu bằng chứng gọi tool khác hoặc mode=python.",
        "6. TOP khách/mặt hàng/nhân viên theo doanh thu (§1, §3): dùng revenue_clean mode=rank với entity_col, amount_col, status_col, order_id_col và return_table nếu có; rank thường chỉ cộng các dòng đã chọn, không tự loại đơn huỷ/trả hàng.",
        "7. JOIN có khóa ghép (ví dụ sản phẩm + đơn vị): truyền left_on và right_on là hai danh sách cột theo cùng thứ tự; chỉ join khi bộ khóa bảng tra cứu duy nhất, xem evidence matched/unmatched trước khi tính.",
        "8. MÓN + TOPPING ghi chung ô (khi README xác nhận): revenue_clean mode=rank cho item nhận topping_split gồm product_column, quantity_column, amount_column. Tool tách topping thành mặt hàng riêng sau khi loại đơn huỷ/trả, bảo toàn tiền dòng; không tự tách ở bảng không có quy ước này.",
    ))
    return "\n".join(lines)


def decision_json_schema() -> dict[str, Any]:
    """Guided decoding contract; per-tool args remain validated by handlers."""
    return {
        "type": "object",
        "properties": {
            "mode": {"type": "string", "enum": ["tool", "final", "python"]},
            "tool": {"type": "string", "enum": tool_names()},
            "args": {"type": "object"},
            "type": {"type": "string", "enum": [
                "number", "percent", "string", "date", "boolean", "list", "table", "unanswerable", "abstain",
            ]},
            "answer": {},
            "reason": {"type": "string"},
        },
        "required": ["mode"],
    }
