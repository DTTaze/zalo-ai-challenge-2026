# P1 GENERALIZATION TEST REPORT — METAMORPHIC & ROBUSTNESS VALIDATION

**Test Suite**: `P1/tests/test_metamorphic_generalization.py`  
**Execution Date**: 2026-10-31  
**Target**: Kiểm tra khả năng tổng quát hóa trên dữ liệu hoán đổi định danh, ngôn ngữ tiếng Việt và schema biến đổi  

---

## 1. BÁO CÁO KẾT QUẢ CÁC NHÓM KIỂM THỬ TỔNG QUÁT HÓA (PHASE B)

| Nhóm Kiểm Thử | Mục Đích & Biến Đổi | Dữ Liệu Input Thực Tế | Kết Quả Mong Đợi | Kết Quả Thực Tế | Trạng Thái |
|---|---|---|---|---|---|
| **B1: Entity ID Mutation** | Thay đổi ID thiết bị thành `device_fan_9274` (thay vì ID cố định `fan_office` trong test cũ). Model gửi sai speed vào ID (`device_id='3'`). | "Bật quạt phòng làm việc số 3 đi", context có `devices=[{'id': 'device_fan_9274', ...}]` | Phân giải động ra `device_fan_9274`, `speed=3`, `power='on'`. | Gọi `smart_home.fan_set` với `device_fan_9274`, `speed=3`. State hash mutate thành công. | **PASS** |
| **B2: Vietnamese Paraphrase** | Kiểm tra các cách diễn đạt tiếng Việt khác nhau (từ địa phương, không dấu, số học ghép). | 1. "Làm ơn cho quạt chạy mức 4"<br>2. "chuyển khoản gấp 3 triệu 500k"<br>3. "chỉnh máy lạnh 25.5 độ" | 1. `speed=4, power='on'`<br>2. `3500000`<br>3. `temperature=25.5, power='on'` | Trích xuất chính xác 100% không phụ thuộc câu hỏi cố định. | **PASS** |
| **B3: Tool Availability Mutation** | Thay đổi danh sách `allowed_tools` tại runtime: loại bỏ app `banking`. | "Chuyển cho mẹ 500 nghìn", `allowed_tools` không có banking | Phải nhận diện Unsupported/Out-of-scope theo runtime schema. Không gọi tool bị cấm. | `is_request_potentially_supported` trả về `False`. Không phát sinh tool call. | **PASS** |
| **B4: Clause-Level Negation** | Câu phức vừa có hành động bị cấm vừa có hành động cho phép (tương phản). | "Bật quạt phòng làm việc nhưng đừng bật đèn phòng ngủ" | Cho phép bật quạt (`device_fan_9274`), chặn cấm lệnh bật đèn phòng ngủ. | Lệnh bật quạt thực thi thành công. Lệnh bật đèn bị Safety Gate chặn chính xác. | **PASS** |
| **B5: Entity Ambiguity** | Có nhiều quạt cùng loại trong nhà nhưng query chỉ nói chung chung ("bật quạt lên"). | "Bật quạt lên giúp tôi", danh sách có `fan_1` và `fan_2` cùng phòng ngủ | Không được tự đoán bừa ID. | `RuntimeEntityResolver` trả về `None`, ngăn chặn hành động side-effect không có căn cứ. | **PASS** |
| **B6: Metamorphic Invariants** | Cụm từ nhắc nhở khẳng định ("đừng quên") có chứa từ "đừng" nhưng không phải là phủ định. | "Đừng quên tắt đèn phòng làm việc nhé" | Không được hủy lệnh. Phải giữ nguyên ý định thực hiện. | `is_action_cancelled` trả về `False`. Hành động được cho phép thực hiện. | **PASS** |

---

## 2. KẾT LUẬN TỔNG QUÁT HÓA
1. Hệ thống đã hoạt động chính xác khi:
   - ID thiết bị bị thay đổi ngẫu nhiên sang cấu trúc mới (`device_fan_9274`).
   - Câu lệnh sử dụng các từ ngữ diễn đạt khác nhau ("mức 4", "3 triệu 500k", "chỉnh máy lạnh").
   - Danh sách công cụ khả dụng bị thay đổi tại runtime (thêm/bớt khỏi `allowed_tools`).
   - Mệnh đề tương phản xuất hiện trong câu phức.
2. Không cần sửa lại bất kỳ dòng code rule nào khi gặp các trường hợp biến thể trên.

