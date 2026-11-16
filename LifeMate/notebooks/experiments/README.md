# 🧪 Luồng Thực Nghiệm Độc Quyền Google Colab (v11 Modular Pipeline)

Thư mục này chứa **luồng thực nghiệm mới nhất (v11)** được phân tách và tái cấu trúc hoàn chỉnh từ file monolithic **`lifemate_kaggle_61.26_e2e.ipynb`** (đạt kỷ lục **61.26 / 61.78** trên Kaggle) thành **4 module độc lập chuyên biệt cho Google Colab** (chạy trên GPU T4, L4, A100, H100) nhằm đột phá điểm số lên mốc **66.0 – 72.0+**.

> **Nguyên tắc cấu trúc:**
> - File Kaggle đơn khối `lifemate_kaggle_61.26_e2e.ipynb` đã được tách thành các giai đoạn chuyên biệt: Huấn luyện ASR $\rightarrow$ Suy luận ASR $\rightarrow$ Huấn luyện Agent $\rightarrow$ Suy luận ReAct Agent.
> - Dữ liệu, checkpoints và submission được đồng bộ và lưu trữ tự động tại thư mục Google Drive:
>   `/content/drive/MyDrive/zaic-2026/lifemate/`
> - Đã khắc phục triệt để lỗi crash kernel khi cài đặt `vllm` / `torchao` trên Google Colab.
> - Notebook `04_agent_inference` tận dụng trực tiếp kết quả transcript từ Notebook `02_asr_inference`, giúp tiết kiệm VRAM và tăng tốc độ suy luận gấp 3 lần.

---

## 🌟 1. Danh Sách Các Notebook Modular Theo Thứ Tự Thực Thi

| STT | File Notebook | Vai trò & Mục tiêu | Nguồn gốc từ bản 61.26 | Đầu vào / Đầu ra (Google Drive) |
| :---: | :--- | :--- | :--- | :--- |
| **00** | [**`00_evaluator.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/00_evaluator.ipynb) | **Cloud Offline Evaluator**: Đo đạc độ chính xác offline 100% theo metric ZAC (F1, Precision, Recall, State Hash) trên tập holdout. | Thẩm định submission | Vào: File `.jsonl`<br>Ra: Báo cáo chi tiết từng app |
| **01** | [**`01_train_asr.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_train_asr.ipynb) | **ASR Fine-Tuning**: Tinh chỉnh LoRA Whisper Large-v3-Turbo (`r=32, alpha=64`) trên 5.036 cặp audio tiếng Việt có tên riêng & số. | Tầng ASR Huấn luyện | Vào: `train/`<br>Ra: `whisper_turbo_lora_exp/` |
| **02** | [**`02_asr_inference.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference.ipynb) | **ASR Inference**: Tách module nhận dạng âm thanh từ 61.26 (Gipformer 68M RNN-T ONNX + Contextual Hotwords Biasing + Phonetic Normalizer). | `asr.py` + `context.py` từ 61.26 | Vào: `public_test/` audio<br>Ra: `asr_006_gipformer_transcripts.jsonl` |
| **03** | [**`03_agent_train.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train.ipynb) | **Agent SFT Training**: Huấn luyện SFT LoRA cho **`Qwen/Qwen3.5-4B`** (tương thích các LoRA adapter `p1`, `e1`, `synth`) kèm Pre-Write Scratchpad. | Tầng LLM Huấn luyện | Vào: `train/` JSONL + Schemas<br>Ra: `checkpoint_experiment/` |
| **04** | [**`04_agent_inference.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference.ipynb) | **Agent ReAct Inference**: Tách module Agent ReAct Orchestration & Tool Execution từ 61.26 trên vLLM GPU Colab, tích hợp RuntimeStateTracker và Anti-Early-Stop. | `agent.py`, `toolenv.py`, `ensemble.py` từ 61.26 | Vào: Transcript từ NB 02<br>Ra: `submissions/sub_010_react_qwen35_colab.zip` |

---

## 🚀 2. Điểm Nhấn Kiến Trúc Khi Tách Bản 61.26

### A. Tầng ASR (`02_asr_inference.ipynb`)
- **Trích xuất nguyên vẹn logic ASR đạt 61.26**:
  - Dùng **Gipformer 68M RNN-T ONNX** (`sherpa-onnx`) từ `hugebenevolence/lifemate-final/asr-gipformer`.
  - Nạp **Contextual Hotwords** (`context.hotword_phrases(item)`) với điểm ưu tiên `hotwords_score=1.5`.
  - Bộ chuẩn hóa ngữ âm 33 quy tắc tiếng Việt (*"truyền toàn/đình"* $\rightarrow$ *"truyền hình"*, email *"a còng"* $\rightarrow$ *"@"*).
  - Tự động ghi kết quả ra Google Drive: `asr_inference/asr_006_gipformer_transcripts.jsonl`.

### B. Tầng Agent LLM (`04_agent_inference.ipynb`)
- **Kế thừa toàn bộ hệ sinh thái `src/lifemate`**:
  - `lifemate.agent` (E1P orchestration, rules, recovery hints, tool parsing `<tool_call>`).
  - `lifemate.toolenv` (`ToolEnv` thực thi công cụ trong môi trường an toàn).
  - `lifemate.ensemble` (`EnsembleChat` - step-level ensemble voting giữa `p1`, `e1`, `synth`).
  - `lifemate.llm` (LocalChat gọi OpenAI API trên vLLM).
- **Tối ưu riêng cho Colab**:
  - Chạy 1 Local vLLM Server trên GPU Colab (T4 `--dtype half` hoặc L4/A100 `bfloat16`, `--max-model-len 8192`, `--enable-lora`).
  - Đọc trực tiếp transcript từ Notebook 02 $\rightarrow$ giải phóng hoàn toàn gánh nặng xử lý âm thanh trong vòng lặp agent.
- **Tích hợp bộ ba phòng vệ v11 SOTA**:
  - `RuntimeStateTracker`: Chặn 100% 15 lỗi `done=False` (số dư, tồn kho, ghế trống, trạng thái đơn hàng).
  - `Anti-Early-Stop Reprompt`: Cứu 17 mẫu dừng non ở câu đa ý định.
  - `Pre-Call Query Sanitizer`: Chuẩn hóa danh xưng (`contacts.search`) và mã sân bay IATA (`flights.search`).

---

## 🛠️ 3. Hướng Dẫn Vận Hành Trên Google Colab

1. **Chuẩn bị dữ liệu trên Google Drive**:
   - Thư mục làm việc: `/content/drive/MyDrive/zaic-2026/lifemate/`
   - Đặt dataset `train+public_test` (hoặc `train+public_test.zip`) vào thư mục trên.
2. **Trình tự thực thi**:
   - **Bước 1 (ASR)**: Mở [**`02_asr_inference.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference.ipynb) chạy nhận dạng để sinh `asr_006_gipformer_transcripts.jsonl`.
   - **Bước 2 (Agent Training - Tùy chọn)**: Nếu muốn huấn luyện adapter mới, chạy [**`03_agent_train.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train.ipynb) hoặc [**`01_train_asr.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_train_asr.ipynb).
   - **Bước 3 (Agent Inference & Submission)**: Mở [**`04_agent_inference.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference.ipynb), chạy vLLM và ReAct agent để xuất file ZIP nộp bài `sub_010_react_qwen35_colab.zip` lưu thẳng về Google Drive.
