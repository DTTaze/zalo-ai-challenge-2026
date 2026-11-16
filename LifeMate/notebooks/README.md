# Cấu Trúc Notebooks LifeMate ZAC 2026 (Kaggle 2x T4 / Colab GPU L4 / A100)

Thư mục `LifeMate/notebooks/` được tổ chức tinh gọn thành **chính xác 2 thư mục**:

```
LifeMate/notebooks/
├── best/                  # 🏆 Chứa flow notebook tạo ra submission có điểm cao nhất & kiến trúc v12
│   ├── lifemate-zac-2026.ipynb # 🌟 Flagship End-to-End Notebook All-in-One (Score: 61.78000 -> Target 70+)
│   ├── 00_evaluator_best.ipynb
│   ├── 01_asr_train_best.ipynb
│   ├── 02_asr_inference_best.ipynb
│   ├── 03_agent_train_best.ipynb
│   └── 04_agent_inference_best.ipynb
├── experiments/           # 🧪 Chứa thực nghiệm v12 module rời (tương thích 100% với best)
│   ├── 00_evaluator.ipynb
│   ├── 01_train_asr.ipynb
│   ├── 02_asr_inference.ipynb
│   ├── 03_agent_train.ipynb
│   └── 04_agent_inference.ipynb
├── COLAB_PATHS.md         # 🗺️ Quy chuẩn đường dẫn Google Drive đồng bộ Colab
└── README.md              # 📖 Hướng dẫn tổng quan và cơ chế luân chuyển flow
```

---

## 🌟 Kiến Trúc Thống Nhất LifeMate v12 (Dual-ASR + Native E1P2 + 4-LoRA Active Guardrails)

Toàn bộ hệ thống từ `01 -> 04` và notebook all-in-one [`lifemate-zac-2026.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/lifemate-zac-2026.ipynb) đều sử dụng chung mã nguồn lõi tại `src/lifemate`:

1. [**`01_train_asr.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_train_asr.ipynb):
   - Huấn luyện `openai/whisper-large-v3-turbo` LoRA (`r=32, alpha=64`) trên 5.036 cặp audio `train` + `history`.
   - Hard-example oversampling 2x cho số tiền, ngày giờ, tên tiếng Anh, địa danh, mã IATA.
   - Trích xuất và xuất file `domain_lexicon.json` chuẩn 36 ứng dụng lên Google Drive.
2. [**`02_asr_inference.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference.ipynb):
   - **Dual-ASR Fusion**: Gipformer 68M RNN-T ONNX (CPU + Contextual Hotwords từ `user_profile` + `history` + catalog) kết hợp Whisper Turbo LoRA (GPU).
   - Neo số liệu & thực thể (Anchor Fusion) + Bộ chuẩn hóa 35 quy tắc ngữ âm/email/tiền tệ.
   - Xuất file chuẩn `asr_transcripts.jsonl` dùng trực tiếp cho notebook 04.
3. [**`03_agent_train.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train.ipynb):
   - Huấn luyện `Qwen/Qwen3.5-4B` LoRA (`r=32, alpha=64`) adapter **`llm-lora-p2`** theo chuẩn **Native Tool-Calling (`qwen3_coder` format)**.
   - Nạp 2.777 trajectories SFT: 1.345 Gold Train E1P2, 600 Error-Recovery (empty search retry, balance fallback), 800 Unseen Shopping (search -> add_to_cart -> checkout), 450 Multi-Intent Completion.
   - Loss Masking chỉ tính trên assistant tokens, lưu checkpoint `llm-lora-p2` vào Google Drive.
4. [**`04_agent_inference.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference.ipynb):
   - Khởi động local vLLM server nạp đồng thời **4 LoRA Adapters** (`p2:E1P2`, `p1:E1P`, `synth:E1P2`, `e1:E1`).
   - Domain-Aware Weighted Voting trên **1 `ToolEnv` duy nhất per sample**.
   - **Active Guardrails**:
     - *Pre-Call Argument Sanitizer*: Cắt danh xưng tiếng Việt (`Bác`, `Cô`, `Chú`...) trong `contacts.search(query=...)`, sửa mã IATA.
     - *Exact Catalog `RuntimeStateTracker`*: Kiểm tra số dư (`banking`, `ewallet`), tồn kho (`pantry`), số ghế (`train_bus_tickets`), trạng thái đơn (`ecommerce`), triệt tiêu toàn bộ lỗi `done=False`.
     - *1-Shot Completion Reprompt Guard*: Tự động nhắc khi model quên `checkout` sau `add_to_cart` hoặc quên gửi tin nhắn ở cuối chuỗi đa ý định.
   - Nhận trực tiếp `asr_transcripts.jsonl` từ Notebook 02, xuất `submission.jsonl`.
