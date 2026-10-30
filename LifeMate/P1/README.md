# P1 — Text-to-Tool Agent

Module P1 chịu trách nhiệm chuyển đổi yêu cầu ngôn ngữ tự nhiên từ người dùng thành chuỗi lệnh gọi công cụ (Function Calls / Tool Calls) chính xác và có thứ tự hợp lý.

---

## 1. Mục tiêu giai đoạn P1
- Nhận diện đúng ý định người dùng (Intent Detection).
- Lựa chọn đúng công cụ tương ứng từ Tool Catalog (Tool Selection).
- Điền đúng và đủ các tham số (Parameter Extraction & Validation).
- Hỗ trợ Multi-step Reasoning (gọi tool đọc trước -> lấy dữ liệu -> gọi tool ghi).

---

## 2. Phạm vi giai đoạn P1.1 (Scope of P1.1)
Trong bước P1.1 ban đầu:
- **Baseline Prompting & Schema Feeding:** Thiết kế prompt đưa danh mục schema công cụ và ngữ cảnh vào LLM.
- **Single-turn & Single-tool Calls:** Đảm bảo LLM gọi đúng các lệnh đơn giản (ví dụ: bật đèn, xem thời tiết).
- **Tuân thủ Tool Gateway:** Kết nối với `ToolGatewayProtocol` (`shared/tool_gateway.py`), không tương tác trực tiếp với mock environment file.
- **Chưa bao gồm:** Xử lý hội thoại đa vòng phức tạp hay xử lý âm thanh (thuộc P2, P3).

---

## 3. Tài liệu tham khảo bắt buộc trước khi code P1
- `AGENTS.md`: Các quy định làm việc và giới hạn an toàn.
- `docs/ARCHITECTURE.md`: Kiến trúc tổng quan hệ thống.
- `docs/P0_HANDOFF.md`: Bàn giao khả năng của P0 và các ràng buộc đã test.
- `docs/TOOL_GATEWAY_CONTRACT.md`: Chuẩn Interface giao tiếp.
- `P0/docs/tool_catalog.md`: Chi tiết 181 tools thực tế.

