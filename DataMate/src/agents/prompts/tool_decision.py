"""Tool decision prompt and guided JSON contract generated from the tool registry."""

from __future__ import annotations

from typing import Any

from src.domain.tools.registry import TOOL_REGISTRY, tool_names


def build_tool_guide() -> str:
    names = ", ".join(tool_names())
    lines = [
        "Bạn lập kế hoạch truy vấn dữ liệu DataMate. Trả đúng một đối tượng JSON:",
        '- {"mode":"tool","tool":"catalog","args":{}}',
        f"Tên tool hợp lệ: {names}.",
        '- {"mode":"final","type":"abstain"} hoặc type là number, percent, string, date, boolean, list, table với answer đúng định dạng; unanswerable dùng reason.',
        '- {"mode":"python","reason":"tool hiện có không biểu diễn được phép tính"}',
        "mode=tool phải có tool và args (object); mode=final phải có type và answer khi type cần giá trị.",
        "",
        "Cấu trúc args các tool chính:",
        "Dấu ... trong ví dụ chỉ là chỗ điền; không chép nguyên vào JSON gửi lại.",
    ]
    for spec in TOOL_REGISTRY.values():
        example = f" {spec.example}" if spec.example else ""
        required = f" Bắt buộc: {', '.join(spec.required)}." if spec.required else ""
        lines.append(f"- `{spec.name}`: {spec.description}{required}{example}")
    lines.extend((
        "",
        "Quy tắc bắt buộc:",
        "1. BÁN CHẠY NHẤT / BÁN NHIỀU NHẤT (Rulebook §3): dùng revenue_clean mode=rank với metric sum số lượng theo đơn vị cơ bản (number_kind=qty), loại cả đơn huỷ/trả. Nếu cột lượng nguồn chưa quy đổi, truyền metric.unit_conversion: với bảng quy đổi dùng rules_table, product_column, unit_column, rule_product_column, rule_unit_column, factor_column, base_unit_column; với quy tắc trong README dùng source='readme', product_column, unit_column. Nếu cột đã là Số lượng lẻ/quy đổi, không truyền unit_conversion. Không dùng doanh thu trừ khi hỏi rõ 'doanh thu cao nhất'.",
        "2. BẢNG CÔNG NỢ / TOP KHÁCH NỢ: Cột 1 LUÔN LẤY TÊN KHÁCH HÀNG (từ cột Tên/Đối tác/Bên mua), chỉ dùng mã khách nếu hoàn toàn không có cột tên.",
        "3. GIÁ NHẬP BÌNH QUÂN: dùng weighted_avg với [đơn giá, số lượng nhập] sau khi loại phiếu huỷ; không lấy trung bình cộng các đơn giá.",
        "4. Chỉ dùng tên bảng/cột có trong danh mục. Không bịa đặt.",
        "5. Sau kết quả tool: đọc trường value, không lấy số trong evidence làm đáp án. Nếu value là object, chọn đúng trường được hỏi: lot_inventory_as_of có lots/quantity/cost; phone_debt_as_of có outstanding/outstanding_orders/overdue_periods/overdue_amount. Chỉ trả mode=final khi value đủ bằng chứng; nếu tool báo suggested_type=unanswerable thì không tự đoán số.",
        "6. TOP khách/mặt hàng/nhân viên theo doanh thu (§1, §3): dùng revenue_clean mode=rank với entity_col, amount_col, status_col, order_id_col và return_table nếu có. Tool rank chỉ cộng các dòng được chọn; không tự loại đơn huỷ/trả hàng.",
        "7. JOIN có khóa ghép (ví dụ sản phẩm + đơn vị): truyền left_on và right_on là hai danh sách cột theo cùng thứ tự; chỉ join khi bộ khóa bảng tra cứu duy nhất, xem evidence matched/unmatched trước khi tính.",
        "8. MÓN + TOPPING ghi chung ô (khi README xác nhận): revenue_clean mode=rank cho item nhận topping_split gồm product_column, quantity_column, amount_column. Tool tách topping thành mặt hàng riêng sau khi loại đơn huỷ/trả, bảo toàn tiền dòng; không tự tách ở bảng không có quy ước này.",
        "9. TỒN LÔ / CÔNG NỢ ĐIỆN THOẠI TẠI NGÀY HỎI: dùng lot_inventory_as_of hoặc phone_debt_as_of. Nếu không có bảng chuẩn hóa, lấy tên cột thật qua catalog/column_mapping rồi truyền đủ các cột mapping; đừng tự dùng tên cột của cửa hàng khác.",
        "10. Chỉ trả JSON thuần, không giải thích và không dùng khối ```json. filters phải ở cấp args.filters, KHÔNG đặt trong prep. Tên cột phải là tên trần đúng danh mục (ví dụ MaHangHoa), KHÔNG thêm tiền tố bảng như chi_tiet_nhap.MaHangHoa.",
        "11. Khi cần dữ liệu từ nhiều bảng, không chỉ liệt kê chúng trong tables. Dùng bảng giao dịch chính trong tables và args.join={table,left_on,right_on,columns}; có thể dùng danh sách tối đa 3 join. Ví dụ chi tiết nhập join phiếu nhập theo MaPhieuNhap để lấy ngày, rồi join sản phẩm theo MaHangHoa để lấy tên.",
        "12. Câu hỏi N ngày gần nhất phải dùng period={kind:'last_n_days',n:N,as_of_date:'YYYY-MM-DD'}, không tự đếm from/to. So sánh số đơn giữa ca dùng revenue_clean mode=compare_percent, metric_mode=order_count, cùng period và variants=[{shift:{kind:'afternoon'}},{shift:{kind:'morning'}}].",
        "13. debt_flow luôn truyền đủ order_id_col, payment_order_id_col, order_date_col, payment_date_col, order_total_col, payment_amount_col. Công nợ 'tính đến' dùng period kind=as_of, không dùng this_month.",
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
