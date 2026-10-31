# P1 REGRESSION ANALYSIS — BÁO CÁO PHÂN TÍCH HỒI QUY

**Scope**: Toàn bộ hệ thống LifeMate sau đợt Refactor chống Hardcode  
**Date**: 2026-10-31  

---

## 1. KẾT QUẢ KIỂM THỬ HỒI QUY TOÀN DIỆN (REGRESSION TEST SUITE)

Đã chạy lại 100% test suites có sẵn trong repo:

### 1.1. Module P0 (Hạ tầng, Adapter, Gateway, State Replay)
- **Lệnh**: `pytest P0/tests`
- **Kết quả**: **21 passed / 21 items (100%)** trong 0.46 giây.
- **Chi tiết**:
  - `P0/tests/test_robustness.py`: 7 passed
  - `P0/tests/test_sdk_integration.py`: 1 passed
  - `P0/tests/test_sdk_smoke.py`: 5 passed
  - `P0/tests/test_state_replay.py`: 4 passed
  - `P0/tests/test_tool_read_write.py`: 4 passed
- **Đánh giá**: Không có bất kỳ tác động tiêu cực nào lên hợp đồng P0 và ToolGateway.

### 1.2. Module P1 (Agent Loop, Safety, Normalizer, Parsers, Edge Cases, E2E)
- **Lệnh**: `pytest P1/tests`
- **Kết quả**: **187 passed / 187 items (100%)** trong 4.56 giây.
- **Chi tiết**:
  - `P1/tests/test_action_safety.py`: 20 passed
  - `P1/tests/test_agent_loop.py`: 20 passed
  - `P1/tests/test_contract.py`: 2 passed
  - `P1/tests/test_e2e.py`: 20 passed
  - `P1/tests/test_edge_cases.py`: 20 passed
  - `P1/tests/test_gateway.py`: 12 passed
  - `P1/tests/test_llm.py`: 14 passed
  - `P1/tests/test_metamorphic_generalization.py`: 7 passed
  - `P1/tests/test_official_metric.py`: 5 passed
  - `P1/tests/test_parser_validator.py`: 18 passed
  - `P1/tests/test_prompt.py`: 5 passed
  - `P1/tests/test_real_model_fixes.py`: 16 passed
  - `P1/tests/test_robustness.py`: 25 passed
  - `P1/tests/test_vietnamese_normalizer.py`: 3 passed

---

## 2. PHÂN TÍCH CÁC TRƯỜNG HỢP TIẾP TỤC KHÓ KHĂN (LIMITATIONS & RESIDUAL CHALLENGES)

Báo cáo trung thực các vấn đề cố hữu của mô hình ngôn ngữ nhỏ (<5B) khi chạy thực tế trên GPU hạn chế (RTX 2050 4GB):
1. **Multi-step Reasoning của Qwen2.5-1.5B**:
   - Khi thực hiện tác vụ 2 bước dạng READ -> WRITE (như tìm liên hệ trong danh bạ rồi gọi điện), mô hình nền 1.5B đôi khi có xu hướng sinh câu văn tự nhiên xác nhận kết quả bước 1 mà quên sinh tiếp `<tool_call>` cho bước 2. Bộ đệm Task Ledger của Controller đã phát hiện và gán đúng trạng thái `UNRESOLVED` (không ngụy tạo `SUCCESS`).
2. **Ảo giác Device ID khi không có tool READ trước**:
   - Nếu người dùng yêu cầu "Bật đèn bếp" nhưng ngữ cảnh không truyền danh sách thiết bị và agent không gọi `smart_home.get_status`, các mô hình nhỏ có thể tự bịa ID dạng chuỗi ngẫu nhiên. Action Safety Gate của P1 đã chặn đứng các hành động này với trạng thái `STOPPED`, bảo toàn state hash nguyên vẹn.
3. **Độ trễ và nguy cơ Timeout với mô hình 4B**:
   - Qwen3-4B có chất lượng lập luận đa bước tốt hơn (40% vs 0%), nhưng tốc độ sinh token chậm hơn 2.5 lần so với 1.5B trên card 4GB VRAM. Các tác vụ cần 3-4 turns suy luận có thể chạm ngưỡng an toàn 30 giây của cuộc thi.

