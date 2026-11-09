# Hướng Dẫn Sử Dụng Bộ Notebooks LifeMate ZAC 2026 (Chỉ Dùng Google Colab)

Toàn bộ các notebook trong thư mục này được xây dựng và tối ưu hóa **100% dành cho môi trường Google Colab (đặc biệt tối ưu cho GPU NVIDIA L4 24GB VRAM)**.

---

## 📌 Bảng Tra Cứu Toàn Bộ Notebooks Colab

### 1. 📊 Đánh Giá Offline (Offline Holdout Evaluator)
| Tên File Notebook | Phiên bản | Nền tảng | Kỹ thuật cốt lõi |
| :--- | :---: | :---: | :--- |
| [**`00_evaluator_v2_latest_cloud.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/00_evaluator_v2_latest_cloud.ipynb) | **v2 (MỚI NHẤT)** | **Google Colab** | Tính điểm chuẩn 100% theo quy chế BTC (`state_hash`, Token-F1 > 0.6) trên tập train holdout. |

---

### 2. 🎙️ Nhận Dạng Giọng Nói (ASR Pipeline)
| Tên File Notebook | Phiên bản | Nền tảng | Mô hình | Mục đích & Trạng thái |
| :--- | :---: | :---: | :---: | :--- |
| [**`02_asr_inference_v2_latest_turbo_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb) | **v2 (MỚI NHẤT)** | **Google Colab** | `whisper-large-v3-turbo` (~800M) | **Khuyến nghị dùng:** Độ chính xác cao, xử lý tốt tiếng Việt 3 miền, tên riêng, số tiền, xuất kết quả trực tiếp về Google Drive. |
| [`02_asr_inference_v1_baseline_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v1_baseline_colab.ipynb) | **v1 (Baseline cũ)** | **Google Colab** | `whisper-small` (~240M) | Bản baseline ban đầu (đã dùng để tạo file ASR `ASR-001`). |

---

### 3. 🤖 Trợ Lý Thông Minh (Agent Pipeline)
| Tên File Notebook | Phiên bản | Nền tảng | Kỹ thuật cốt lõi | Mục đích & Trạng thái |
| :--- | :---: | :---: | :---: | :--- |
| [**`04_agent_inference_v2_latest_react_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb) | **v2 (MỚI NHẤT)** | **Google Colab (GPU L4)** | **Multi-Step ReAct + 3 Chốt chặn Guardrail** | **Khuyến nghị dùng:** Tối ưu riêng cho GPU L4 (Native BF16, PyTorch SDPA Flash Attention), tích hợp 3 chốt chặn: dừng sau `sys.ask_missing_info`, chặn bịa ID (Read-before-Write) và chống gọi lệnh lặp. Tự động lưu về Google Drive. |
| [`04_agent_inference_v1_baseline_colab.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v1_baseline_colab.ipynb) | **v1 (Baseline cũ)** | **Google Colab** | Single-Shot Generation | Bản baseline cũ (đã dùng để tạo file nộp `SUB-001`). |

---

> [!TIP]
> **Bộ Notebook Chạy Nhanh Cho Lần Nộp Tiếp Theo (Khuyến nghị trên Colab):**
> 1. Chạy [**`02_asr_inference_v2_latest_turbo_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_v2_latest_turbo_colab.ipynb) để nhận dạng âm thanh với Whisper Turbo.
> 2. Chạy [**`04_agent_inference_v2_latest_react_colab.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_v2_latest_react_colab.ipynb) để chạy Agent ReAct đa bước và tự động xuất ra file nộp bài chuẩn.
