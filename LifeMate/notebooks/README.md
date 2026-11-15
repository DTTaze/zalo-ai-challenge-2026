# Cấu Trúc Notebooks LifeMate ZAC 2026 (Kaggle 2x T4 / Colab GPU L4 / A100)

Thư mục `LifeMate/notebooks/` được tổ chức tinh gọn thành **chính xác 2 thư mục**:

```
LifeMate/notebooks/
├── best/                  # 🏆 Chứa flow notebook tạo ra submission có điểm cao nhất (61.78000)
├── experiments/           # 🧪 Chứa thực nghiệm đang thực hiện (duy nhất 1 flow tại một thời điểm)
├── lifemate-zac-2026.ipynb# 🌟 Flagship End-to-End Notebook Kaggle 2x T4 đạt kỷ lục 61.78000
├── COLAB_PATHS.md         # 🗺️ Quy chuẩn đường dẫn Google Drive đồng bộ Colab
└── README.md              # 📖 Hướng dẫn tổng quan và cơ chế luân chuyển flow
```

---

## 📌 1. Thư Mục [`best/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best) — Lưu Trữ Flow Điểm Cao Nhất (Score: 61.78000) 🏆

Chứa **flow hoàn chỉnh** của các notebook đã tạo ra submission có điểm số cao nhất hiện tại trên Public Leaderboard (**Submission `SUB-009` - 61.78000 điểm**):

- [**`lifemate-zac-2026.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/lifemate-zac-2026.ipynb): **Flagship End-to-End Pipeline**: Tự động cài đặt thư viện (`vllm`, `sherpa-onnx`), cấu hình sharded dual-GPU T4, tải mô hình ASR Gipformer 68M ONNX (CPU) + Qwen3.5-4B LoRA `p1` (vLLM local server), chạy trọn vẹn E1P ReAct Agent Loop trên 634 mẫu `public_test` đạt **61.78000** điểm.
- [**`00_evaluator_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/00_evaluator_best.ipynb): Đánh giá offline holdout chuẩn metric BTC, kèm `analyze_behavior_profile` và per-app breakdown.
- [**`01_asr_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/01_asr_train_best.ipynb): Tinh chỉnh LoRA Whisper Large-v3-Turbo (`r=32`, `alpha=64` trên `q,k,v,out,fc1,fc2`), chuẩn hóa cắt token `50258` trước khi tính Loss, bật SpecAugment (`mask_time_prob=0.05`, `mask_feature_prob=0.04`).
- [**`02_asr_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb): Suy luận ASR sạch (bỏ `prompt_ids` tránh lệch vị trí decoder), Beam Search tất định (`num_beams=3`) + Hậu xử lý ngữ âm/email/địa danh cho 634 mẫu + 1.299 lượt `history` user turns (`ASR-005`).
- [**`03_agent_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb): Huấn luyện Multi-Turn ReAct SFT LoRA BF16 trên **`Qwen/Qwen3-4B-Instruct-2507`** (`Liger-Kernel`, `MAX_SEQ_LENGTH=6144`), bỏ 2x upsample `sys.ask_missing_info` (+150 `read -> write` đa bước), Concise `"thought"` Reasoning và Augmentation cho Cross-App + Unseen Apps (`216` mẫu). Xuất `checkpoint_best`.
- [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb): Suy luận ReAct (`MAX_REACT_STEPS=10`, `MAX_NEW_TOKENS=320`, `enable_thinking=False`) kèm **Strict Schema Whitelist**, **Argument Normalizer** (IATA, `user_profile.city`, email), **`RuntimeStateTracker` v2**, chặn lặp `read <= 2` và chống dừng non, từng đạt **42.94000** điểm (`SUB-008`).

---

## 📌 2. Thư Mục [`experiments/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments) — Chứa Thực Nghiệm Đang Thực Hiện (1 Flow Duy Nhất)

Chứa **duy nhất 1 flow thực nghiệm đang phát triển** tại bất kỳ thời điểm nào:

- [**`00_evaluator_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/00_evaluator_experiment.ipynb)
- [**`01_asr_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_asr_train_experiment.ipynb)
- [**`02_asr_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference_experiment.ipynb)
- [**`03_agent_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train_experiment.ipynb)
- [**`04_agent_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference_experiment.ipynb)

---

## 🔄 Cơ Chế Luân Chuyển Flow (Promotion Workflow)

```mermaid
flowchart LR
    Exp["1. Thư mục experiments/<br/>(Phát triển ý tưởng mới, train & test)"] --> Eval["2. Tạo file nộp bài &<br/>Nộp lên BTC ZAC"]
    Eval --> Check{"Public Score > 61.78000?"}
    Check -- Có --> Promote["3. Thăng cấp (Promote):<br/>Sao chép toàn bộ flow experiments/<br/>sang best/ làm kỷ lục mới"]
    Check -- Không --> Analyze["4. Ghi nhận nhật ký SUBMISSION_LOG.md<br/>& Tiếp tục tinh chỉnh trong experiments/"]
```

1. Mọi cải tiến kỹ thuật chỉ được thực hiện bên trong thư mục `experiments/`.
2. Khi thực nghiệm đạt điểm số Public Leaderboard cao hơn kỷ lục hiện tại (> **61.78000**), toàn bộ flow trong `experiments/` hoặc file notebook độc lập tương ứng sẽ được cập nhật sang thư mục `best/`.
3. Nhờ đó, thư mục `best/` luôn được bảo vệ an toàn và sẵn sàng tái hiện kết quả cao nhất bất kỳ lúc nào.
