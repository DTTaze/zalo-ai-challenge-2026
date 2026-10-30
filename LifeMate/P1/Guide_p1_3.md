# TASK P1.3 — Context Builder + Tool-Aware Prompt

P1.2 đã chạy model thật và sinh được văn bản tiếng Việt. Tuy nhiên, khi người dùng yêu cầu bật đèn, mô hình trả lời rằng không có khả năng thao tác thiết bị.

Hãy triển khai P1.3 theo checklist và tập trung khắc phục vấn đề mô hình chưa nhận diện được khả năng sử dụng tools.

## Yêu cầu

1. Audit cách `LocalLLMBackend` xây dựng input bằng `tokenizer.apply_chat_template`.
2. Xác minh danh sách tool schemas được truyền đến mô hình, không chỉ được nhận ở Python interface rồi bị bỏ qua.
3. Xây dựng System Prompt xác định LifeMate là agent lựa chọn hành động trên các công cụ được cung cấp.
4. Context Builder phải đưa vào model đúng user context, conversation history và available tools.
5. Chỉ sử dụng tool names và argument schemas thực tế từ P0.
6. Chuẩn hóa cách biểu diễn tool calls theo template tương thích Qwen3-4B-Instruct-2507.
7. Phân biệt yêu cầu thực thi tool, yêu cầu thiếu thông tin và yêu cầu không có ứng dụng hỗ trợ.
8. Giữ nguyên cơ chế inference offline, deterministic và giới hạn 16K tokens.
9. Không triển khai AgentController hay thực thi hành động thật trong P1.3.
10. Không sửa P0 hoặc Gateway đã PASS.

## Kiểm thử

- Khi có tool bật đèn phù hợp, model phải sinh được lời gọi tool đúng schema.
- Khi không có tool phù hợp, model không được bịa tool.
- Khi thiếu thông tin, model phải biểu diễn yêu cầu bổ sung thông tin theo protocol đã thiết kế và schema khả dụng.
- Khi có nhiều tool, model phải chọn đúng công cụ.
- Kiểm tra raw prompt thực tế có chứa tool definitions.
- Kiểm tra kết quả từ mô hình thật trên GPU, không chỉ dùng MockLLM.

## Báo cáo

Xuất raw model output, parsed tool-call candidate, tool name validity, argument validity, token count, latency và PASS/FAIL của từng trường hợp.

Dừng sau P1.3. Không tự chuyển sang P1.4.