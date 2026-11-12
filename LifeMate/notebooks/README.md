# Cấu Trúc Notebooks LifeMate ZAC 2026 (Google Colab GPU L4 / A100)

Thư mục `LifeMate/notebooks/` được tổ chức tinh gọn thành **chính xác 2 thư mục**:

```
LifeMate/notebooks/
├── best/                  # 🏆 Chứa flow notebook tạo ra submission có điểm cao nhất (42.06000)
├── experiments/           # 🧪 Chứa thực nghiệm đang thực hiện (duy nhất 1 flow tại một thời điểm)
├── COLAB_PATHS.md         # 🗺️ Quy chuẩn đường dẫn Google Drive đồng bộ Colab
└── README.md              # 📖 Hướng dẫn tổng quan và cơ chế luân chuyển flow
```

---

## 📌 1. Thư Mục [`best/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best) — Lưu Trữ Flow Điểm Cao Nhất (Score: 42.06000)

Chứa **1 flow hoàn chỉnh** của các notebook đã tạo ra submission có điểm số cao nhất hiện tại trên Public Leaderboard (**Submission `SUB-007` - 42.06000 điểm**):

- [**`00_evaluator_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/00_evaluator_best.ipynb): Đánh giá offline holdout chuẩn metric BTC, kèm per-app analysis.
- [**`01_asr_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/01_asr_train_best.ipynb): Tinh chỉnh LoRA Whisper Large-v3-Turbo (`r=32`, `alpha=64` trên `q,k,v,out,fc1,fc2`), chuẩn hóa cắt token `50258` trước khi tính Loss + cosine LR.
- [**`02_asr_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb): Suy luận ASR sạch (bỏ `prompt_ids` tránh lệch vị trí decoder), greedy decoding + anti-loop fallback cho 634 mẫu + 1.299 lượt `history` user turns (`ASR-004`).
- [**`03_agent_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb): Huấn luyện Multi-Turn ReAct SFT LoRA BF16 trên **`Qwen/Qwen3-4B-Instruct-2507`** (`Liger-Kernel`, `MAX_SEQ_LENGTH=6144`), Lossless Compact Schema, lịch 21 ngày (`-1` đến `+14` ngày), Concise `"thought"` Reasoning và Augmentation cho 11 Unseen Apps (`2.008` mẫu). Xuất `checkpoint_best`.
- [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb): Suy luận ReAct (`MAX_REACT_STEPS=10`, `MAX_NEW_TOKENS=320`, `enable_thinking=False`) kèm Strict Table-Scoped Guardrail (bỏ `_all_` bypass ở `x-ref`) + `RuntimeStateTracker` pre-execution validator, tạo submission đạt **42.06000** điểm.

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
    Eval --> Check{"Public Score > 42.06000?"}
    Check -- Có --> Promote["3. Thăng cấp (Promote):<br/>Sao chép toàn bộ flow experiments/<br/>sang best/ làm kỷ lục mới"]
    Check -- Không --> Analyze["4. Ghi nhận nhật ký SUBMISSION_LOG.md<br/>& Tiếp tục tinh chỉnh trong experiments/"]
```

1. Mọi cải tiến kỹ thuật chỉ được thực hiện bên trong thư mục `experiments/`.
2. Khi thực nghiệm đạt điểm số Public Leaderboard cao hơn kỷ lục hiện tại, toàn bộ flow trong `experiments/` sẽ được cập nhật sang thư mục `best/`.
3. Nhờ đó, thư mục `best/` luôn được bảo vệ an toàn và sẵn sàng tái hiện kết quả cao nhất bất kỳ lúc nào.
