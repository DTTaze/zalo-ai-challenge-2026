Máy phát triển đã xác nhận CUDA=True, GPU NVIDIA GeForce RTX 2050, PyTorch CUDA 12.6.

Hãy bổ sung kiểm thử GPU thực tế cho P1.2:
1. Kiểm tra VRAM khả dụng.
2. Ưu tiên chạy LLM trên CUDA, không tự động chuyển sang CPU khi cấu hình yêu cầu GPU.
3. Đề xuất checkpoint Qwen3 phù hợp với VRAM thực tế và quy định cuộc thi.
4. Ưu tiên quantization 4-bit khi cần.
5. Chạy smoke test với model thật và báo cáo generation latency, tokens/s, peak VRAM.
6. Không sửa P0, Gateway hoặc các unit tests đã PASS.
7. Nếu chưa có checkpoint, hướng dẫn tải model từ nguồn chính thức và kiểm tra dung lượng trước khi tải.

Chỉ nghiệm thu GPU inference khi có log chứng minh model đã sinh output bằng CUDA.