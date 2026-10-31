# GENERALIZATION RISK REGISTER (P1 LIFEMATE)

**Document Code**: P1-GEN-RISK-01  
**Target**: Risk Tracking and Generalization Assurance for Text-to-Tool Agent  

---

## 1. DANH MỤC CÁC RỦI RO TỔNG QUÁT HÓA (RISK REGISTER)

| ID | Khu vực / Module | Mô tả rủi ro | Mức độ rủi ro | Bằng chứng mã nguồn | Biện pháp giảm thiểu tổng quát | Trạng thái |
|---|---|---|---|---|---|---|
| **RSK-01** | `vietnamese_normalizer.py` | **Hardcoded Device IDs**: Dictionary tĩnh `ROOM_DEVICE_MAP` map phòng thành ID cố định (`fan_office`, `light_kitchen`...). | **CRITICAL** (Overfitting) | L22–37: Gán cố định 14 cặp thiết bị - phòng. Sẽ lỗi ngay lập tức trên môi trường có định danh khác. | Xóa bỏ dict tĩnh. Triển khai Grounded Device Resolver đọc runtime thiết bị từ `smart_home.get_status` hoặc profile. | **ĐANG SỬA (PHASE 2)** |
| **RSK-02** | `out_of_scope_policy.py` & `controller.py` | **Test-Specific OOS Blacklist**: Danh sách cụm từ cấm khớp từng chữ với HOLDOUT_30, 33, 49, 50 ("sàn hose", "vé xem cgv", "sáng tác một bài thơ"). | **HIGH** (Overfitting) | `out_of_scope_policy.py:44-50`, `controller.py:281-286` | Thay cơ chế blacklist cụm từ bằng đối chiếu semantic intent với danh sách runtime tools được cấp (`allowed_tools`). | **ĐANG SỬA (PHASE 2)** |
| **RSK-03** | `context_builder.py` | **Keyword Domain Filter**: Bảng từ khóa lọc schema cố định (`keywords_domain_map`). Rủi ro cắt nhầm tool (đã từng cắt mất `banking.get_balance` ở HOLDOUT_06). | **HIGH** (Fragility) | L34–53: 18 domain với danh sách từ khóa cố định. Bỏ sót từ đồng nghĩa hoặc câu có ngữ cảnh chéo. | Chỉ lọc khi số tools thực sự vượt ngưỡng an toàn token; ưu tiên metadata mô tả capabilities của Tool catalog. | **ĐANG SỬA (PHASE 2)** |
| **RSK-04** | `action_safety_policy.py` | **Global Negation Scope Trap**: Phát hiện từ khóa hủy ("à thôi", "thôi khỏi") khiến hủy toàn bộ phiên làm việc, không hỗ trợ câu tương phản phức. | **MEDIUM** (Semantic gap) | L118–120: Match cancellation regex lập tức trả về `is_cancelled=True` cho toàn bộ tool. | Giới hạn phạm vi hủy trong mệnh đề cụ thể; cho phép tiếp tục thực thi các hành động không bị cấm trong câu phức. | **ĐANG SỬA (PHASE 2)** |
| **RSK-05** | `controller.py` | **Conjunction-based Multi-step Heuristic**: Dùng liên từ `[" và ", " rồi ", " sau đó "]` để ép phải có ít nhất 2 tool calls. | **MEDIUM** (False positive) | L249–256: Ép `len(executed_calls) < 2` thành `UNRESOLVED` nếu query chứa từ " và ". | Phân tích subgoals dựa trên số thực thể / hành động độc lập, không chỉ đếm ký tự " và ". | **ĐANG SỬA (PHASE 2)** |
| **RSK-06** | `eval_holdout_runner.py` | **Evaluation Leak / Diagnostic Set Overuse**: Sử dụng tập 50 holdout cases làm đích tối ưu liên tục trong nhiều chu kỳ phát triển. | **HIGH** (Methodology) | Tập 50 ca đã được phân tích lỗi qua nhiều bản báo cáo, không còn mang tính chất blind test độc lập. | Đóng băng tập 50 ca thành Development Diagnostic Set. Tạo bộ Metamorphic / Blind Test Set mới để nghiệm thu. | **ĐANG THEO DÕI** |

---

## 2. NGUYÊN TẮC KIỂM TRA ĐỘ BỀN VỮNG (GENERALIZATION CRITERIA)

Một thay đổi trong P1 chỉ được coi là thành công khi:
1. Vượt qua bộ test cũ mà **không sử dụng bất kỳ từ khóa đặc thù nào của câu hỏi**.
2. Vượt qua bộ test hoán đổi định danh (ID thiết bị thay đổi hoàn toàn).
3. Vượt qua câu hỏi với cấu trúc từ vựng mới (Paraphrase) và bẫy từ khóa (Keyword Traps).
4. Giữ nguyên 100% tính chính xác của State Hash dựa trên phản hồi thực tế từ `ToolEnv`.

