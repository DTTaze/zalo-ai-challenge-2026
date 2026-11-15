# 🏆 Flow Notebook Tốt Nhất Hiện Tại (Best Submission Flow - Score: 61.78000) 🏆

Thư mục này lưu trữ **luồng notebook tốt nhất** đã tạo ra kết quả nộp bài có điểm số kỷ lục cao nhất hiện tại trên Public Leaderboard (**Public Score: 61.78000 - Submission `SUB-009`**).

> **Nguyên tắc bảo vệ:** Thư mục này là phiên bản ổn định (Stable Snapshot). Không thực hiện sửa đổi thử nghiệm trực tiếp tại đây. Mọi thử nghiệm mới phải được tiến hành tại thư mục [`LifeMate/notebooks/experiments/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments).

---

## 🌟 1. Flagship End-to-End Notebook: [`lifemate-zac-2026.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/lifemate-zac-2026.ipynb) (KỶ LỤC: 61.78000) 🏆

Notebook độc lập, tự chủ 100%, chạy trực tiếp từ đầu đến cuối trên **Kaggle (2x GPU Tesla T4)** hoặc **Google Colab**:
- **Mã UUID Submission ZAC:** `7b07edfe-563e-47d9-a309-bdf6e8cd6f77.jsonl`
- **Thời gian nộp:** `15/11/2026 05:52:53`
- **Người thực hiện:** **Phan Tuấn Quốc Anh**
- **Public Score:** <span style="color: #2e7d32; font-size: 1.3em; font-weight: bold;">61.78000</span> (Track SLM, Public Repo)
- **Tầng ASR:** `Gipformer 68M RNN-T` ONNX chạy trực tiếp trên **CPU** đa luồng (`sherpa-onnx`, 4 threads), giải mã âm thanh nhanh, không tiêu hao GPU VRAM, không bị trôi vị trí (zero positional drift).
- **Tầng LLM:** `Qwen/Qwen3.5-4B` Base Model + LoRA Adapter `p1` (từ `hugebenevolence/lifemate-final`).
- **Tầng Serving:** Máy chủ **vLLM** cục bộ (HTTP Loopback) tương thích Tesla T4 FP16 (`--dtype half --enforce-eager`), kích hoạt Dual-GPU sharding (2 vLLM servers chạy song song trên 2 GPU T4) xử lý 634 mẫu chỉ trong ~15–18 phút.
- **Tầng Agent:** **E1P ReAct Orchestration** (`lifemate.agent`):
  - Lịch sử hội thoại có cấu trúc chỉ đọc (`structured_history`).
  - Lịch tham chiếu ngày trong tuần (`date_reference`).
  - Bản dịch và mô tả công cụ tiếng Việt cho toàn bộ app cài đặt.
  - Bộ kiểm soát thực thi chặt chẽ: `env.validate()`, kiểm tra ràng buộc khóa ngoại `x-ref`, chống gọi lệnh lặp lại (`dedup_calls`), giới hạn gọi lệnh đọc rỗng (`retry_cap=2`), và cơ chế phục hồi gợi ý ngữ cảnh khi tìm kiếm rỗng.

---

## 📌 2. Danh Mục 5 Notebooks Thành Phần Trong Luồng Modular Reference (Tái Hiện & Huấn Luyện)

| STT | File Notebook | Vai trò trong Flow | Mô hình & Cấu hình cốt lõi |
| :---: | :--- | :---: | :--- |
| **00** | [**`00_evaluator_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/00_evaluator_best.ipynb) | **Offline Evaluator** | Đo đạc chính xác 100% theo metric BTC (F1, Precision, Recall, State Hash) trên tập holdout, nạp đủ 2 catalog (`train` + `public_test`), kèm phân tích hành vi `analyze_behavior_profile` và per-app breakdown. |
| **01** | [**`01_asr_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/01_asr_train_best.ipynb) | **ASR Fine-Tuning** | Tinh chỉnh LoRA cho `openai/whisper-large-v3-turbo` (`r=32`, `alpha=64` trên `q,k,v,out,fc1,fc2`), chuẩn hóa cắt token `50258` trước Loss, bật **SpecAugment** (`mask_time_prob=0.05`, `mask_feature_prob=0.04`), cosine LR + auto BF16/FP16 trên 5.036 cặp audio. |
| **02** | [**`02_asr_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/02_asr_inference_best.ipynb) | **ASR Inference** | Suy luận sạch `openai/whisper-large-v3-turbo` (loại bỏ `prompt_ids` tránh lệch vị trí decoder), Beam Search tất định (`num_beams=3`) + Hậu xử lý ngữ âm & từ điển miền (`'hãy lịch'` $\rightarrow$ `'hủy lịch'`, email `'a còng'`, địa danh) cho 634 câu chính và 1.299 lượt `history` user turns, xuất `asr_005_whisper_turbo_experiment.jsonl`. |
| **03** | [**`03_agent_train_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/03_agent_train_best.ipynb) | **Agent SFT Training** | **Multi-Turn ReAct SFT LoRA (Full BF16 + Liger-Kernel)**: `Qwen/Qwen3-4B-Instruct-2507`, `MAX_SEQ_LENGTH=6144`: bỏ 2x upsample `sys.ask_missing_info` (thay bằng +150 `read -> write` đa bước), nâng cấp `"thought"` đối chiếu giá trị Observation, sửa 100% schema giả lập & mở rộng 27 kịch bản Cross-App + Unseen (`216` mẫu). Xuất `checkpoint_best`. |
| **04** | [**`04_agent_inference_best.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/04_agent_inference_best.ipynb) | **Agent ReAct Inference** | Nạp `Qwen3-4B-Instruct-2507` + LoRA adapter + `ASR-005`, tương tác `ToolEnv` (`MAX_REACT_STEPS=10`, `MAX_NEW_TOKENS=320`, `enable_thinking=False`) với **Strict Schema Whitelist**, **Argument Normalizer** (IATA, `user_profile.city`, email), **`RuntimeStateTracker` v2**, giới hạn lặp `read <= 2` và chống dừng non. Từng lập kỷ lục **42.94000** điểm (`SUB-008`). |

---

## 🚀 Quy Trình Tái Hiện Pipeline Kỷ Lục 61.78000 Điểm Trên Kaggle (2x GPU T4)

```mermaid
flowchart TD
    Dataset["1. Gắn Dataset dangthtai/zaic-2026-datasets-lifemate<br/>(Chứa public_test.jsonl + audio + catalog)"] --> Setup["2. Mở notebooks/best/lifemate-zac-2026.ipynb<br/>(Cấu hình 2x GPU Tesla T4, Internet ON, DRY_RUN=False)"]
    Setup --> Download["3. Tải Checkpoint Trọng Số:<br/>- ASR: Gipformer 68M ONNX (CPU)<br/>- LLM Base: Qwen/Qwen3.5-4B<br/>- LoRA: hugebenevolence/lifemate-final (llm-lora-p1)"]
    Download --> VLLM["4. Khởi chạy 2 vLLM Server Song Song<br/>- Port 8000: GPU 0 (Tesla T4 FP16)<br/>- Port 8001: GPU 1 (Tesla T4 FP16)"]
    VLLM --> Inference["5. Suy Luận E1P ReAct Sharded (ThreadPool)<br/>- Gipformer nhận dạng audio trên CPU<br/>- Agent tương tác ToolEnv qua vLLM<br/>- Guardrails x-ref + retry_cap=2"]
    Inference --> Submission["6. Đóng gói file nộp bài:<br/>submission.jsonl (634 mẫu chuẩn)<br/>🏆 Public Leaderboard Score: 61.78000"]
```

1. **Bước 1**: Tạo một Kaggle Notebook mới, gắn dataset `dangthtai/zaic-2026-datasets-lifemate`.
2. **Bước 2**: Import file [`LifeMate/notebooks/best/lifemate-zac-2026.ipynb`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best/lifemate-zac-2026.ipynb).
3. **Bước 3**: Chọn **Settings > Accelerator > GPU T4 x2** và bật **Internet On**.
4. **Bước 4**: Kiểm tra biến cấu hình `DRY_RUN = False` tại Cell 4.
5. **Bước 5**: Bấm **Run All**. Toàn bộ 634 mẫu được hoàn thành trong vòng ~15–18 phút và file `submission.jsonl` được đóng gói sẵn trong `lifemate_submission_61.78.zip`.
