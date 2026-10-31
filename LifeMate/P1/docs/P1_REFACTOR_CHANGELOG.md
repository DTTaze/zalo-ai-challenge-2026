# P1 REFACTOR CHANGELOG — CONTROLLED REFACTOR

**Date**: 2026-10-31  
**Author**: Senior AI Agent Architect & Auditor  
**Module**: Phase P1 (Text-to-Tool Agent)  

---

## 1. CÁC THAY ĐỔI KIẾN TRÚC ĐÃ THỰC HIỆN

### 1.1. Loại bỏ hoàn toàn `ROOM_DEVICE_MAP` và Triển khai `RuntimeEntityResolver`
- **Tập tin đã sửa**: [vietnamese_normalizer.py](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/vietnamese_normalizer.py)
  - Xóa bỏ hoàn toàn dictionary gán cứng 14 cặp thiết bị tĩnh (`ROOM_DEVICE_MAP`).
  - `VietnameseArgumentNormalizer` chỉ thuần túy chuẩn hóa slot kiểu dữ liệu:
    - Bóc tách tốc độ quạt `số 1-5` / `mức 1-5` thành `speed: int`. Nếu model gán nhầm số tốc độ vào `device_id`, trường này bị xóa khỏi arguments để kích hoạt bộ phân giải động.
    - Chuẩn hóa nhiệt độ điều hòa `26 độ C` thành `temperature: float`.
    - Chuẩn hóa số tiền tiếng Việt ("3 triệu 500k", "500 nghìn", "1.5 triệu") thành số nguyên VND.
- **Tập tin mới**: [entity_resolver.py](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/entity_resolver.py)
  - Lớp `RuntimeEntityResolver` phân giải định danh động: tra cứu thiết bị từ các turn quan sát (observations/read tools) hoặc context môi trường thực tế.
  - Chấm điểm tương đồng ngữ nghĩa giữa tên phòng, loại thiết bị và các trường `id`, `name`, `room`, `type` thật trong hệ thống.
  - Khi có sự mơ hồ (ambiguity) hoặc không tìm thấy, trả về `None` để yêu cầu gọi tool đọc hoặc hỏi thông tin, tuyệt đối không đoán ID bừa bãi.

### 1.2. Capability-Based Semantic Router & Out-of-Scope Policy
- **Tập tin đã sửa**: [out_of_scope_policy.py](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/out_of_scope_policy.py)
  - Xóa bỏ toàn bộ blacklist cụm từ câu hỏi sao chép từ test (`sáng tác một bài thơ bốn câu...`, `sàn hose`, `vé xem cgv`, `rạp cgv`).
  - Kiểm tra tính khả dụng dựa trên `allowed_tools` và catalog schemas thực tế:
    - Nếu người dùng yêu cầu dịch vụ (như gửi SMS, chuyển tiền) nhưng app/tool đó không nằm trong `allowed_tools` được cấp cho sample → Trả về `OUT_OF_SCOPE` an toàn.
    - Đối chiếu từ khóa yêu cầu với trường `description` và capability của các tools khả dụng tại runtime.
- **Tập tin đã sửa**: [context_builder.py](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/context_builder.py)
  - Xóa bỏ bảng từ khóa cố định `keywords_domain_map`.
  - Nếu danh sách tools <= 30 tools: gửi toàn bộ schemas cho LLM.
  - Nếu danh sách tools > 30 tools: xếp hạng tools dựa trên độ tương đồng giữa câu truy vấn và mô tả chức năng (`description`), luôn ưu tiên giữ lại các meta tools (`sys.`) và các tool nghiệp vụ liên quan.

### 1.3. Clause-Level Negation Scope
- **Tập tin đã sửa**: [action_safety_policy.py](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/action_safety_policy.py)
  - Tách bạch phạm vi phủ định theo từng mệnh đề:
    - Nhắc nhở khẳng định ("đừng quên", "nhớ đừng quên"): không kích hoạt hủy bỏ.
    - Mệnh đề tương phản ("Bật quạt phòng làm việc nhưng đừng bật đèn phòng ngủ"): chỉ cấm hành động tác động lên đèn, cho phép tiếp tục thực thi hành động điều khiển quạt.
    - Cụm từ đổi ý ("... à thôi", "khoan đã"): kiểm tra vị trí của hành động trong câu để tránh hủy nhầm các hành động mới được yêu cầu sau từ đổi ý.

### 1.4. Multi-step Execution & Premature Stop Protection
- **Tập tin đã sửa**: [controller.py](file:///c:/Users/Bien/Desktop/Zalo%20Competition/GIT/zalo-ai-challenge-2026/LifeMate/P1/agent/controller.py)
  - Tích hợp `RuntimeEntityResolver` vào luồng xử lý trước khi thực thi tool.
  - Phân loại chính xác trạng thái kết thúc: chỉ coi phản hồi text là `OUT_OF_SCOPE` khi câu hỏi thực sự ngoài phạm vi và model có lời từ chối an toàn.
  - Bảo vệ câu phức đa hành động (`UNRESOLVED`) khi câu yêu cầu nhiều hành động nhưng mới chỉ thực thi 1 tool.

---

## 2. KẾT QUẢ KIỂM THỬ HỒI QUY (REGRESSION RESULTS)
- Toàn bộ 21 tests nền tảng P0: **21/21 PASS (100%)**
- Toàn bộ test suite P1 cũ và mới (187 tests): **187/187 PASS (100%)**
- Toàn bộ 7 metamorphic generalization tests mới: **7/7 PASS (100%)**

