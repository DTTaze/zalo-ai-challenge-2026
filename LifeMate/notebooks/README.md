# Hướng Dẫn Sử Dụng Bộ Notebooks LifeMate ZAC 2026 (Chỉ Dùng Colab & Kaggle)

Toàn bộ các notebook trong thư mục này được xây dựng **100% dành cho môi trường Cloud (Google Colab hoặc Kaggle)**, không sử dụng hay phụ thuộc vào bất kỳ cấu hình máy local nào.

---

## 📌 Bảng Tra Cứu Toàn Bộ Notebooks (Phân Theo Phiên Bản & Nền Tảng)

Mọi notebook đều được đặt tên rõ ràng theo quy chuẩn:  
`[Số thứ tự]_[Nhiệm vụ]_[Phiên bản]_[Chi tiết kỹ thuật]_[Nền tảng].ipynb`

### 1. 📊 Đánh Giá Offline (Offline Holdout Evaluator)
| Tên File Notebook | Phiên bản | Nền tảng | Kỹ thuật cốt lõi |
| :--- | :---: | :---: | :--- |
| [**`00_evaluator_v2_latest_cloud.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/00_evaluator_v2_latest_cloud.ipynb) | **v2 (MỚI NHẤT)** | **Colab & Kaggle** | Tự động nhận diện Colab/Kaggle, tính điểm chuẩn 100% theo quy chế BTC (`state_hash`, Token-F1 > 0.6) trên tập train holdout. |

---

### 2. 🎙️ Nhận Dạng Giọng Nói (ASR Pipeline)
| Tên File Notebook | Phiên bản | Nền tảng | Mô hình | Mục đích & Trạng thái |
| :--- | :---: | :---: | :---: | :--- |
| [**`02_asr_inference_v2_latest_turbo_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb) | **v2 (MỚI NHẤT)** | **Google Colab** | `whisper-large-v3-turbo` (~800M) | **Khuyến nghị dùng:** Độ chính xác cao, xử lý tốt tiếng Việt 3 miền, tên riêng, số tiền, xuất kết quả trực tiếp về Google Drive. |
| [**`02_asr_inference_v2_latest_turbo_kaggle.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v2_latest_turbo_kaggle.ipynb) | **v2 (MỚI NHẤT)** | **Kaggle** | `whisper-large-v3-turbo` (~800M) | Bản chạy trên GPU Kaggle (2x T4 hoặc P100), xuất file kết quả ra `/kaggle/working/`. |
| [`02_asr_inference_v1_baseline_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v1_baseline_colab.ipynb) | **v1 (Baseline cũ)** | **Google Colab** | `whisper-small` (~240M) | Bản baseline ban đầu (đã dùng để tạo file ASR `ASR-001`). |
| [`02_asr_inference_v1_baseline_kaggle.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v1_baseline_kaggle.ipynb) | **v1 (Baseline cũ)** | **Kaggle** | `whisper-small` (~240M) | Bản baseline trên Kaggle. |
| [`01_asr_train_v1_kaggle.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/01_asr_train_v1_kaggle.ipynb) | **v1 (Huấn luyện)** | **Kaggle** | Whisper Small/Medium | Huấn luyện tinh chỉnh ASR trên tập `train.jsonl` (2x T4 GPU, FP16). |

---

### 3. 🤖 Trợ Lý Thông Minh (Agent Pipeline)
| Tên File Notebook | Phiên bản | Nền tảng | Kỹ thuật cốt lõi | Mục đích & Trạng thái |
| :--- | :---: | :---: | :---: | :--- |
| [**`04_agent_inference_v2_latest_react_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb) | **v2 (MỚI NHẤT)** | **Google Colab** | **Multi-Step Interactive ReAct** | **Khuyến nghị dùng:** Vòng lặp tương tác từng bước với `ToolEnv`, nhận Observation để lấy ID thật (**Read-before-Write**), sửa lỗi bịa ID của bản cũ. Tự động lưu về Google Drive. |
| [**`04_agent_inference_v2_latest_react_kaggle.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v2_latest_react_kaggle.ipynb) | **v2 (MỚI NHẤT)** | **Kaggle** | **Multi-Step Interactive ReAct** | Vòng lặp ReAct tương tác tối ưu cho 2x T4 trên Kaggle. Xuất file nộp bài ra `/kaggle/working/submission_react.jsonl`. |
| [`04_agent_inference_v1_baseline_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v1_baseline_colab.ipynb) | **v1 (Baseline cũ)** | **Google Colab** | Single-Shot Generation | Bản baseline cũ (đã dùng để tạo file nộp `SUB-001`, đạt 6.29 điểm). |
| [`04_agent_inference_v1_baseline_kaggle.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v1_baseline_kaggle.ipynb) | **v1 (Baseline cũ)** | **Kaggle** | Single-Shot Generation | Bản baseline trên Kaggle. |
| [`03_agent_train_v1_kaggle.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/03_agent_train_v1_kaggle.ipynb) | **v1 (Huấn luyện)** | **Kaggle** | PEFT LoRA (Qwen 2.5 3B) | Huấn luyện Agent trên tập `train.jsonl` (2x T4 GPU, SFTTrainer). |

---

> [!TIP]
> **Bộ Notebook Chạy Nhanh Cho Lần Nộp Tiếp Theo (Khuyến nghị trên Colab):**
> 1. Chạy [**`02_asr_inference_v2_latest_turbo_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb) để nhận dạng âm thanh với Whisper Turbo.
> 2. Chạy [**`04_agent_inference_v2_latest_react_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb) để chạy Agent ReAct đa bước và tự động xuất ra file nộp bài chuẩn.
