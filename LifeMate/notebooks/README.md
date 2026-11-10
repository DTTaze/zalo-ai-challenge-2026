# Hướng Dẫn Sử Dụng Bộ Notebooks LifeMate ZAC 2026 (Google Colab GPU L4)

Toàn bộ các notebook trong thư mục này được xây dựng và tối ưu hóa **100% dành cho môi trường Google Colab (đặc biệt tối ưu cho GPU NVIDIA L4 24GB VRAM)**, đồng bộ trực tiếp với Google Drive tại đường dẫn `/content/drive/MyDrive/zaic-2026/lifemate/`.

---

## 📌 Bảng Tra Cứu Toàn Bộ Pipeline Notebooks Colab

### 1. 📊 Đánh Giá Offline (Offline Holdout Evaluator)
| Tên File Notebook | Phiên bản | Nền tảng | Kỹ thuật cốt lõi |
| :--- | :---: | :---: | :--- |
| [**`00_evaluator_v2_latest_cloud.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/00_evaluator_v2_latest_cloud.ipynb) | **v2 (MỚI NHẤT)** | **Google Colab** | Tính điểm chuẩn 100% theo quy chế BTC (`state_hash`, Token-F1 > 0.6) trên tập train holdout. |

---

### 2. 🎙️ Tầng Nhận Dạng Giọng Nói (ASR Pipeline)
| Tên File Notebook | Phiên bản | Loại | Mô hình | Mục đích & Trạng thái |
| :--- | :---: | :---: | :---: | :--- |
| [**`01_asr_train_v2_turbo_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/01_asr_train_v2_turbo_colab.ipynb) | **v2 (MỚI)** | **Training** | `whisper-large-v3-turbo` LoRA | **Tùy chọn:** Tinh chỉnh nhanh LoRA trên 1.545 file âm thanh của `train.jsonl` (~12-15 phút trên GPU L4) để sửa triệt để 25% méo âm giọng miền và từ chuyên ngành. Tự động lưu checkpoint `whisper_turbo_lora` vào Google Drive. |
| [**`02_asr_inference_v2_latest_turbo_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb) | **v2 (MỚI NHẤT)** | **Inference** | `whisper-large-v3-turbo` | **Khuyến nghị dùng:** Tự động nạp LoRA Adapter (nếu đã train) hoặc chạy Pretrained Turbo, tích hợp bộ lọc xóa ảo giác YouTube, tự động lưu kết quả vào Drive (`asr_predictions_turbo.jsonl`). |
| [`02_asr_inference_v1_baseline_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v1_baseline_colab.ipynb) | **v1 (Baseline cũ)** | **Inference** | `whisper-small` (~240M) | Bản baseline ban đầu (đã dùng tạo `ASR-001`). |

---

### 3. 🤖 Tầng Trợ Lý Thông Minh (Agent Pipeline)
| Tên File Notebook | Phiên bản | Loại | Kỹ thuật cốt lõi | Mục đích & Trạng thái |
| :--- | :---: | :---: | :---: | :--- |
| [**`03_agent_train_v2_react_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb) | **v2 (MỚI)** | **Training** | **Multi-Turn ReAct SFT LoRA (BFloat16)** | **BẮT BUỘC ĐỂ ĐẠT 55+ ĐIỂM:** Huấn luyện SFT LoRA cho `Qwen/Qwen2.5-3B-Instruct` từ 1.545 chuỗi `label.tool_calls` và `label.tool_results` của `train.jsonl` (~5.086 bước ReAct). Tích hợp **Schema Shuffling** để tổng quát hóa sang 11 Unseen Apps trên `public_test`. Tự động lưu `checkpoint_best` vào Drive sau ~15-20 phút chạy trên GPU L4. |
| [**`04_agent_inference_v2_latest_react_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb) | **v2 (MỚI NHẤT)** | **Inference** | **ReAct Loop + Guardrail + LoRA Loader** | **Khuyến nghị dùng:** Tự động nạp LoRA `checkpoint_best` từ Google Drive, tương tác từng bước với `zaic_tools.ToolEnv`, khôi phục UTF-8 tiếng Việt sạch 100%, bảo vệ điểm số bằng cơ chế Guardrail hợp lý. Xuất file nộp chuẩn trực tiếp về Google Drive. |
| [`04_agent_inference_v1_baseline_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v1_baseline_colab.ipynb) | **v1 (Baseline cũ)** | **Inference** | Single-Shot Generation | Bản baseline cũ (đã dùng tạo `SUB-001`). |

---

## 🚀 Quy Trình Thực Thi Khuyến Nghị (Để Đạt Vùng Điểm 55+)

```mermaid
flowchart LR
    A["03_agent_train_v2_react_colab.ipynb<br/>(Train LoRA Agent ~15 phút trên L4)"] --> B["Lưu checkpoint_best<br/>về Google Drive"]
    B --> C["04_agent_inference_v2_latest_react_colab.ipynb<br/>(Chạy suy luận ReAct với LoRA)"]
    C --> D["File nộp bài:<br/>submission_react_v4_react_sft.jsonl"]
```

1. **Bước 1 (Huấn luyện Agent - ~15 phút):** Mở và chạy toàn bộ notebook [**`03_agent_train_v2_react_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb) trên Colab GPU L4. Trọng số LoRA sẽ được tự động lưu vào `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best`.
2. **Bước 2 (Suy luận ReAct - ~25 phút):** Mở notebook [**`04_agent_inference_v2_latest_react_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb), chạy toàn bộ cells. Notebook sẽ tự động nạp LoRA `checkpoint_best` và sinh file nộp bài `submission_react_v4_react_sft.jsonl` trực tiếp về Google Drive.
3. **Bước 3 (Nộp bài):** Tải file `submission_react_v4_react_sft.jsonl` từ Google Drive và nộp lên cổng thi Zalo AI Challenge.
