import os
from pathlib import Path

sub_log_path = Path("LifeMate/SUBMISSION_LOG.md")
text = sub_log_path.read_text(encoding="utf-8")

start_idx = text.find("### So sánh định lượng toàn diện qua 9 lần nộp bài")
end_idx = text.find("\n\n---\n\n", start_idx)

new_table = """### So sánh định lượng toàn diện qua 10 lần nộp bài (Script: [`analysis/compare_all_subs.py`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/analysis/compare_all_subs.py)):

| Dạng lời giải / Chỉ số | Gold Train (N=1545) | SUB-001 (`6.29`) | SUB-002 (`8.33`) | SUB-003 (`7.71`) | SUB-004 (`17.74`) | SUB-005 (`29.04`) | SUB-006 (`34.86`) | SUB-007 (`42.06`) | SUB-008 (`42.94`) | SUB-009 (`61.78`) 🏆 | SUB-010 (`60.10`) | Đánh giá chuyển dịch `SUB-010` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`read → write`** | **47.7%** | 3.3% (21) | 34.7% (220) | 31.1% (197) | 36.8% (233) | 41.5% (263) | 46.4% (294) | 38.6% (245) | 42.1% (267) | **50.2% (318 mẫu)** | **49.7% (315 mẫu)** | Duy trì ổn định tỷ lệ tra cứu chuẩn xác |
| **`write` ngay (không `read`)** | **23.0%** | 19.9% (126) | 28.7% (182) | 27.8% (176) | 20.7% (131) | 16.1% (102) | 17.4% (110) | 16.9% (107) | 17.4% (110) | 21.0% (133) | **22.1% (140 mẫu)** | **Cực kỳ sát Ground Truth (23.0%)** |
| **`sys.ask_missing_info`** | **14.0%** | 2.4% (15) | 25.7% (163) | 33.4% (212) | 0.8% (5) | 12.5% (79) | 13.1% (83) | 20.0% (127) | 16.6% (105) | 12.9% (82) | **12.6% (80 mẫu)** | Duy trì độ chuẩn tiệm cận Train (14.0%) |
| **Chỉ `read` (Conditional No-Op)** | **8.0%** | 4.4% (28) | 9.8% (62) | 7.4% (47) | 15.0% (95) | 18.9% (120) | 13.9% (88) | 15.6% (99) | 13.4% (85) | 10.6% (67) | **10.3% (65 mẫu)** | Kiểm soát điều kiện conditional finish tốt |
| **`[]` (rỗng - Out-of-scope)** | **7.2%** | 70.0% (444) | 1.1% (7) | 0.3% (2) | 26.8% (170) | 11.0% (70) | 9.3% (59) | 8.8% (56) | 10.6% (67) | 5.4% (34) | **5.4% (34 mẫu)** | Kiểm soát câu lệnh ngoài phạm vi ổn định |
| **Trung bình call / mẫu** | **2.29** | 0.56 | 3.45 | 2.54 | 1.77 | 2.04 | 2.27 | 2.30 | 2.20 | 2.41 | **2.43** | Tiệm cận độ sâu hội thoại của Ground Truth |
| **Số mẫu kịch trần (`>=6 calls`)** | **0.6% (10)** | 0.3% (2) | 24.4% (155) | 5.5% (35) | 4.1% (26) | 0.5% (3) | 1.9% (12) | 1.7% (11) | 0.9% (6) | **1.9% (12 mẫu)** | **2.1% (13 mẫu)** | Kiểm soát vòng lặp hiệu quả (`retry_cap=2`) |"""

if start_idx != -1 and end_idx != -1:
    text = text[:start_idx] + new_table + text[end_idx:]
else:
    print(f"Warning: table indices not found ({start_idx}, {end_idx})")

section13 = """

---

## 13. Chi Tiết Lần Nộp `SUB-010` (60.10000 Điểm)

| Thuộc tính | Chi tiết |
| :--- | :--- |
| **Mã định danh nội bộ** | **`SUB-010`** |
| **File lưu trữ** | [`LifeMate/submissions/sub_010_react_qwen35_score60.10000.jsonl`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/submissions/sub_010_react_qwen35_score60.10000.jsonl) |
| **File gốc từ Colab** | `LifeMate/submissions/submission.jsonl` |
| **Mã file ZAC UUID** | `d4123ea2-aee6-4156-91b5-023acd478f06.jsonl` |
| **Đầu vào ASR sử dụng** | [**`ASR-006`** (`asr_006_gipformer_transcripts.jsonl`)](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/ASR_LOG.md#9-chi-tiết-lần-chạy-asr-006-gipformer-68m-rnn-t--contextual-hotwords--spoken-text-normalizer) |
| **Notebook thực thi** | [`LifeMate/notebooks/experiments/04_agent_inference.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference.ipynb) (kết hợp [`02_asr_inference.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference.ipynb)) |
| **Môi trường chạy** | **Google Colab 1x GPU (Tesla T4 / L4)** + **Local vLLM OpenAI API Server (port 8000)** |
| **Thời gian nộp** | `16/11/2026 13:32:05` |
| **Người thực hiện** | **Đặng Thành Tài** |
| **Mô tả phương pháp** | **`SLM`** (`Qwen/Qwen3.5-4B` Base Model + Domain-Aware Step-Level Multi-LoRA Ensemble [adapters `p1`, `e1`, `synth`] + Local vLLM Server trên 1x GPU Colab + E1P2 ReAct Orchestration + Precomputed ASR Transcripts + `RuntimeStateTracker` + Pre-call Query Sanitizer) |
| **Track thi đấu** | **LifeMate** (Voice-driven Smart Assistant / AI Agent) |
| **Public Score** | <span style="color: #2e7d32; font-size: 1.4em; font-weight: bold;">60.10000</span> / 100.0 |
| **Tính hợp lệ** | **100% hợp lệ** (`634` dòng, `1.542` tool calls, `634/634` state_hash đầy đủ, `0` lỗi schema qua `zaic_tools.ToolEnv.validate`) |

---

### Kiến Trúc Pipeline Thực Thi `SUB-010` (Google Colab 1x GPU + Precomputed ASR + Local vLLM):

```mermaid
flowchart TD
    AudioInput["1. Audio (.wav) & Context<br/>(public_test.jsonl)"] --> Notebook02["2. Notebook 02: ASR Module Riêng Biệt (CPU)<br/>- Gipformer 68M RNN-T ONNX (sherpa-onnx, 4 threads)<br/>- Contextual Hotwords Biasing (hotword_phrases, score=1.5)<br/>- Spoken Text Normalizer: email @, phone, datetime<br/>- Xuất: asr_006_gipformer_transcripts.jsonl"]
    Notebook02 --> DriveASR["3. Lưu trữ Google Drive<br/>asr_006_gipformer_transcripts.jsonl<br/>(1.268 lượt nhận dạng hoàn chỉnh)"]
    DriveASR --> Notebook04["4. Notebook 04: Agent Inference (GPU Colab)<br/>- Nạp asr_dict trực tiếp vào memory<br/>- Zero GPU VRAM cho ASR, nhường trọn cho LLM"]
    Notebook04 --> LocalVLLM["5. Local vLLM OpenAI Server (Port 8000)<br/>- Base: Qwen/Qwen3.5-4B (max-model-len 16384)<br/>- --enable-lora (max-lora-rank 32, max-loras 3)<br/>- LoRA Adapters: lifemate (p1), lifemate_e1, lifemate_synth"]
    LocalVLLM --> EnsembleVoting["6. Domain-Aware Step-Level LoRA Ensemble<br/>- EnsembleChat bỏ phiếu từng bước trên 1 ToolEnv<br/>- Tie-breaker p1 + tăng trọng số synth cho Unseen Apps<br/>- RuntimeStateTracker kiểm tra số dư, kho, vé xe, đơn hàng"]
    EnsembleVoting --> ToolEnv["7. Môi trường thực thi zaic_tools.ToolEnv<br/>- Cập nhật state & trích xuất state_hash chuẩn"]
    ToolEnv --> OutputSub["8. File nộp bài: SUB-010<br/>(sub_010_react_qwen35_score60.10000.jsonl)<br/>🎯 Public Score: 60.10000"]
```

---

### So Sánh Chi Tiết Phân Phối Hành Vi Giữa `SUB-009` (61.78000) và `SUB-010` (60.10000):

| Phân loại lời giải / Chỉ số | Gold Train (N=1545) | SUB-009 (`61.78000`) 🏆 | SUB-010 (`60.10000`) | Nhận xét chuyển dịch `SUB-010` |
| :--- | :---: | :---: | :---: | :--- |
| **`read → write`** | **47.7%** | **50.2% (318 mẫu)** | **49.7% (315 mẫu)** | Duy trì ổn định tỷ lệ tra cứu dữ liệu trước khi thực thi |
| **`write` ngay (không `read`)** | **23.0%** | **21.0% (133 mẫu)** | **22.1% (140 mẫu)** | **Tiệm cận lý tưởng Ground Train (23.0%)** |
| **`sys.ask_missing_info`** | **14.0%** | **12.9% (82 mẫu)** | **12.6% (80 mẫu)** | Giữ vững tỷ lệ hỏi lại chuẩn xác, không bị lạm dụng |
| **Chỉ `read` (Conditional No-Op)** | **8.0%** | **10.6% (67 mẫu)** | **10.3% (65 mẫu)** | Kiểm soát conditional no-op và điều kiện dừng tốt |
| **`[]` (rỗng - Out-of-scope)** | **7.2%** | **5.4% (34 mẫu)** | **5.4% (34 mẫu)** | Giữ nguyên 34 mẫu out-of-scope trả về rỗng chính xác |
| **Trung bình call / mẫu** | **2.29** | **2.41** | **2.43** | Độ sâu hội thoại ReAct khớp sát chuẩn Ground Truth |
| **Số mẫu kịch trần (`>=6 calls`)** | **0.6% (10)** | **1.9% (12 mẫu)** | **2.1% (13 mẫu)** | Khống chế vòng lặp rất tốt nhờ chốt chặn `retry_cap=2` |

---

### Phân Tích Kỹ Thuật & Đánh Giá Kết Quả `SUB-010` (60.10000):

1. **Thành tựu lớn: Chạy thành công toàn bộ Pipeline End-to-End trên 1x GPU Google Colab:**
   - Trong lần nộp `SUB-009`, pipeline đòi hỏi cấu hình phần cứng Kaggle 2x GPU Tesla T4 chia tải song song sharded vLLM.
   - Ở `SUB-010`, nhóm đã tối ưu hóa kiến trúc module hóa: chạy nhận dạng ASR trước trên CPU (Notebook 02), sau đó đưa toàn bộ 1.268 lượt nhận dạng vào bộ nhớ đệm `asr_dict`, giúp Notebook 04 chạy mượt mà trên 1 GPU Colab duy nhất (T4/L4) qua Local vLLM Server với độ ổn định 100%, không bị tràn VRAM, thời gian trung bình chỉ **6.469ms/mẫu**.
2. **Triển khai Domain-Aware Step-Level Multi-LoRA Ensemble (3 Adapters):**
   - Nạp đồng thời 3 LoRA adapters (`p1`, `e1`, `synth`) vào cùng 1 tiến trình vLLM qua tham số `--lora-modules`.
   - Cơ chế `EnsembleChat` bỏ phiếu theo từng bước suy luận, đảm bảo tính nhất quán trên 1 đối tượng `ToolEnv` duy nhất mà không phân nhánh môi trường.
3. **Phân tích nguyên nhân chênh lệch 1.68 điểm so với `SUB-009` (60.10000 vs 61.78000):**
   - Replay đối chiếu trực tiếp giữa `SUB-009` và `SUB-010` cho thấy có **224/634 mẫu có `state_hash` khác nhau** và **363/634 mẫu có `tool_calls` khác nhau**.
   - Tại `SUB-009`, mô hình chạy LoRA `p1` thuần túy (`ENABLE_ENSEMBLE = False`).
   - Tại `SUB-010`, do bật `ENABLE_ENSEMBLE = True`, việc kết hợp cả 3 LoRA (`p1`, `e1`, `synth`) với cơ chế bỏ phiếu đa số đôi khi để adapter `e1` hoặc `synth` làm đổi hướng tool call ở các mẫu mà `p1` vốn đã đưa ra dự đoán chuẩn xác nhất.
   - Thêm vào đó, hàm tiền xử lý `normalize_asr` ở Notebook 02 đã sửa một số chuỗi ký tự nói, tạo ra văn bản hơi khác một chút so với transcript trực tiếp của `SUB-009`.
4. **Định hướng tối ưu tiếp theo (bứt phá lên 66.0 – 72.0+ điểm):**
   - Tinh chỉnh cơ chế bỏ phiếu (weighted voting): gán trọng số ưu tiên vượt trội cho `p1` (hoặc `p2`), chỉ kích hoạt `synth` khi phát hiện các app thuộc danh sách 11 Unseen Apps.
   - Tích hợp LoRA adapter `p2` mới huấn luyện từ Notebook `03_agent_train.ipynb` để cải thiện khả năng bám sát ngữ cảnh và phục hồi lỗi sau các lượt đọc rỗng.
"""

text = text + section13
sub_log_path.write_text(text, encoding="utf-8")
print("SUBMISSION_LOG.md updated successfully!")
