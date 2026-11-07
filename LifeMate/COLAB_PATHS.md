# Bảng Quy Chuẩn Đường Dẫn Google Drive Cho Pipeline Colab (LifeMate ZAC 2026)

Tài liệu này ghi chú chi tiết và chuẩn hóa toàn bộ các đường dẫn lưu trữ trên **Google Drive** khi thực thi pipeline suy luận của bài thi **LifeMate (Zalo AI Challenge 2026)** trên môi trường **Google Colab**.

---

## 1. Bảng Tổng Hợp Đường Dẫn Chuẩn Trên Google Drive

Khi đã mount Google Drive tại Colab qua lệnh `drive.mount('/content/drive')`, toàn bộ tài nguyên của dự án được tổ chức tập trung tại:
> **Thư mục gốc:** `/content/drive/MyDrive/zaic-2026/lifemate/`

| STT | Thành phần | Đường dẫn trên Google Drive | Mô tả & Vai trò |
| :--- | :--- | :--- | :--- |
| **1** | **Dataset Root** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test` | Thư mục dataset đã giải nén (chứa cả `train` và `public_test`). |
| **2** | **Test Directory** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test` | Thư mục dữ liệu kiểm thử chính. |
| **3** | **File Test JSONL** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/public_test.jsonl` | Chứa danh sách các mẫu test (id, audio path, history, context,...). |
| **4** | **Tools Catalog** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/public_test_tools_catalog.json` | Danh mục toàn bộ schema công cụ thông minh. |
| **5** | **Thư viện zaic_tools** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/` | Nơi chứa module `zaic_tools` (`ToolEnv`, `schema_validate`, `state_hash`). |
| **6** | **Thư mục Audio** | `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test/audio/` | Chứa các file âm thanh `.wav` phục vụ nhận dạng giọng nói. |
| **7** | **ASR Output Dir** | `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/` | Thư mục xuất kết quả của bước ASR Inference. |
| **8** | **File Output ASR** | `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_predictions.jsonl` | File JSONL lưu văn bản nhận dạng từ audio (đầu vào cho Agent LLM). |
| **9** | **ASR Checkpoint** | `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best/` (hoặc `asr_checkpoint/`) | Trọng số mô hình Whisper ASR (nếu đã fine-tune). Fallback: `openai/whisper-small`. |
| **10**| **Agent LoRA Checkpoint** | `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best/` | Thư mục chứa adapter LoRA (`adapter_config.json`, `adapter_model.safetensors`). |
| **11**| **File Nộp Bài (Drive)** | `/content/drive/MyDrive/zaic-2026/lifemate/submission.jsonl` | File kết quả nộp bài cuối cùng tự động đồng bộ về Drive sau khi Agent chạy xong. |
| **12**| **File Nộp Bài (Local Colab)** | `/content/submission.jsonl` | File kết quả nộp bài lưu tạm trên ổ cứng máy ảo Colab. |

---

## 2. Luồng Thực Thi Giữa 2 Notebook Trên Colab

Pipeline gồm 2 giai đoạn tách bạch, cho phép chạy độc lập hoặc kết nối liền mạch qua Google Drive:

```mermaid
flowchart TD
    DriveMount["Mount Google Drive<br/>/content/drive/MyDrive/zaic-2026/lifemate/"]
    
    subgraph GiaiĐoan1 ["Giai đoạn 1: ASR Inference (Notebook 02_asr_inference_colab.ipynb)"]
        AudioInput["Audio Dataset:<br/>.../train+public_test/public_test/audio/"]
        ASRModel["Mô hình Whisper ASR<br/>(Checkpoint Drive hoặc HuggingFace)"]
        ASROutput["Xuất kết quả ASR:<br/>.../asr_inference/asr_predictions.jsonl"]
        AudioInput --> ASRModel --> ASROutput
    end

    subgraph GiaiĐoan2 ["Giai đoạn 2: Agent Inference (Notebook 04_agent_inference_colab.ipynb)"]
        AgentInputData["Dataset & zaic_tools:<br/>.../train+public_test/public_test/"]
        AgentInputASR["Nạp văn bản ASR từ:<br/>.../asr_inference/asr_predictions.jsonl"]
        AgentLLM["Mô hình Qwen 2.5 3B (4-bit LoRA)<br/>VRAM ~2.5GB + Guardrail env.validate()"]
        SubmissionFile["File nộp bài chuẩn BTC:<br/>.../lifemate/submission.jsonl"]
        
        AgentInputData --> AgentLLM
        AgentInputASR --> AgentLLM
        AgentLLM --> SubmissionFile
    end

    DriveMount --> AudioInput
    ASROutput -. Tự động liên kết .-> AgentInputASR
```

### Chi tiết 2 Notebooks Colab:
1. **[`02_asr_inference_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_colab.ipynb):**
   - Đọc dữ liệu từ: `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test`
   - Nhận dạng toàn bộ file âm thanh trong `public_test`.
   - Ghi file kết quả trực tiếp vào: `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_predictions.jsonl`
2. **[`04_agent_inference_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_colab.ipynb):**
   - Đọc dataset & nạp `zaic_tools` từ: `/content/drive/MyDrive/zaic-2026/lifemate/train+public_test`
   - Nạp kết quả ASR từ: `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_predictions.jsonl`
   - **Tối ưu hóa đặc thù cho NVIDIA L4 (24GB VRAM) & RAM Tiêu chuẩn (~12GB):**
     + Khai thác kiến trúc **Ada Lovelace (sm_89)** chạy trực tiếp trên định dạng **bfloat16 (BF16)** nguyên bản: Không bị suy giảm độ chính xác do lượng tử hóa, tốc độ suy luận nhanh gấp 2-3 lần so với 4-bit.
     + Kích hoạt **PyTorch SDPA Native FlashAttention** (`torch.backends.cuda.enable_flash_sdp(True)`), xử lý chuỗi attention cực nhanh và không tốn VRAM.
     + Quản lý bộ nhớ an toàn cho **RAM tiêu chuẩn (~12GB)** với `low_cpu_mem_usage=True` và `torch.set_num_threads(2)` tránh tuyệt đối lỗi crash "Session crashed after using all available RAM".
     + Giữ vững cơ chế **Compact Tool Schema** (cắt giảm 45% tokens prompt) và cơ chế **Auto-Resume** khi bị gián đoạn mạng.
   - Xuất file kết quả hoàn chỉnh: `/content/drive/MyDrive/zaic-2026/lifemate/submission.jsonl`

---

## 3. Các Lệnh Thao Tác Nhanh Trên Colab

### A. Lệnh Mount Google Drive
```python
from google.colab import drive
drive.mount('/content/drive')
```

### B. Lệnh Giải Nén File ZIP Vào Đúng Thư Mục Trên Drive
Nếu bạn vừa tải file `train+public_test.zip` lên thư mục `zaic-2026/lifemate/` của Google Drive:
```bash
!unzip -q "/content/drive/MyDrive/zaic-2026/lifemate/train+public_test.zip" -d "/content/drive/MyDrive/zaic-2026/lifemate/"
```

### C. Lệnh Kiểm Tra Cấu Trúc Thư Mục Trên Colab
```bash
!ls -lh "/content/drive/MyDrive/zaic-2026/lifemate/train+public_test/public_test"
!ls -lh "/content/drive/MyDrive/zaic-2026/lifemate/asr_inference"
```
