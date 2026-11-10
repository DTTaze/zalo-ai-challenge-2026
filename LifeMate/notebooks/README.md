# 🏆 Bộ Notebooks Tốt Nhất Hiện Tại (LifeMate Best Notebooks - Score: 17.74000)

Toàn bộ các notebook trong thư mục này đại diện cho **Pipeline đạt điểm số cao nhất hiện tại (Public Score: 17.74000 - Submission `SUB-004`)** của đội thi tại **Zalo AI Challenge 2026 (Track: LifeMate)**.

Các notebook được tối ưu hóa 100% dành cho môi trường **Google Colab (đặc biệt tối ưu cho GPU NVIDIA L4 24GB VRAM / A100)**, đồng bộ trực tiếp với Google Drive tại:
> `/content/drive/MyDrive/zaic-2026/lifemate/`

---

## 📌 Danh Mục Notebooks Tốt Nhất Hiện Tại (Current Best)

| STT | Tên File Notebook | Vai trò | Mô hình / Kỹ thuật chính | Trạng thái & Thành tích |
| :---: | :--- | :---: | :--- | :--- |
| **00** | [**`00_evaluator_best_cloud.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/00_evaluator_best_cloud.ipynb) | **Offline Evaluator** | Đo Token-F1 (>0.6) và `state_hash` chuẩn BTC | Công cụ thẩm định tin cậy trước khi nộp |
| **01** | [**`01_asr_train_best_turbo.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/01_asr_train_best_turbo.ipynb) | **ASR Fine-Tuning** | `whisper-large-v3-turbo` LoRA (BFloat16) | Tinh chỉnh trên 1.545 audio train |
| **02** | [**`02_asr_inference_best_turbo.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/02_asr_inference_best_turbo.ipynb) | **ASR Inference** | `whisper-large-v3-turbo` + Hallucination Filter | Xuất `asr_002_whisper_large_v3_turbo.jsonl` |
| **03** | [**`03_agent_train_best_react_sft.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/03_agent_train_best_react_sft.ipynb) | **Agent SFT Training** | **Multi-Turn ReAct SFT LoRA (Full BF16)** | **Đã tạo ra model 17.74000 điểm** (Lưu `checkpoint_best`) |
| **04** | [**`04_agent_inference_best_react_sft.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_best_react_sft.ipynb) | **Agent Inference** | **Interactive ReAct Loop + Guardrail + LoRA** | **Đạt 17.74000 điểm** (Xuất `submission_react_v4_react_sft.jsonl`) |

---

## 🧪 Thư Mục Thử Nghiệm Tiếp Theo

Tất cả các ý tưởng mới (phiên bản v5+, thử nghiệm kiến trúc mới, data augmentation, loss masking) được cách ly và phát triển tại thư mục:
> 📂 [**`LifeMate/notebooks/experiments/`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments)
> - Đọc hướng dẫn chi tiết tại [**`experiments/README.md`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/README.md).

---

## 🚀 Quy Trình Tái Hiện Kết Quả 17.74000 Điểm

```mermaid
flowchart LR
    A["03_agent_train_best_react_sft.ipynb<br/>(Train LoRA Agent ~8-15 phút trên L4/A100)"] --> B["Lưu checkpoint_best<br/>về Google Drive"]
    B --> C["04_agent_inference_best_react_sft.ipynb<br/>(Chạy suy luận ReAct với LoRA)"]
    C --> D["File nộp bài:<br/>submission_react_v4_react_sft.jsonl<br/>🏆 Score: 17.74000"]
```

1. **Bước 1 (Huấn luyện Agent - ~8-15 phút):** Mở notebook [**`03_agent_train_best_react_sft.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/03_agent_train_best_react_sft.ipynb) trên Colab GPU L4 / A100. Chạy toàn bộ cell. Trọng số LoRA được lưu vào `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best`.
2. **Bước 2 (Suy luận ReAct - ~25 phút):** Mở notebook [**`04_agent_inference_best_react_sft.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/04_agent_inference_best_react_sft.ipynb), chạy toàn bộ cells. Notebook tự động nạp LoRA từ Google Drive và sinh file nộp bài `submission_react_v4_react_sft.jsonl`.
3. **Bước 3 (Nộp bài):** Nộp file lên cổng ZAC và đối soát kết quả đạt **17.74000**.
