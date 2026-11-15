# 🧪 Luồng Thực Nghiệm Độc Quyền Google Colab (v11 Modular Pipeline)

Thư mục này chứa **luồng thực nghiệm mới nhất (v11)** được cấu trúc theo dạng **Module độc lập chuyên biệt cho Google Colab** (chạy trên GPU T4, L4, A100, H100) nhằm đột phá điểm số từ kỷ lục **61.78000** (`SUB-009`) lên mốc **66.0 – 72.0+**.

> **Nguyên tắc cấu trúc:**
> - Toàn bộ các notebook Kaggle cồng kềnh trước đây đã được dọn sạch khỏi `experiments/` để tối ưu cho luồng làm việc trên Google Colab + Google Drive.
> - Dữ liệu, checkpoints và submission được đồng bộ và lưu trữ tự động tại thư mục Google Drive:
>   `/content/drive/MyDrive/zaic-2026/lifemate/`
> - Đã khắc phục triệt để lỗi crash kernel khi cài đặt `vllm` / `torchao` trên Google Colab.

---

## 🌟 1. Danh Sách Các Notebook Modular Theo Thứ Tự Thực Thi

| STT | File Notebook | Vai trò & Mục tiêu | Đầu vào (Google Drive) | Đầu ra (Google Drive) | GPU khuyến nghị |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **00** | [**`00_evaluator.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/00_evaluator.ipynb) | **Cloud Offline Evaluator**: Đo đạc độ chính xác offline 100% theo metric ZAC (F1, Precision, Recall, State Hash, Step Loss) trên tập holdout. | File nộp bài `.jsonl` + Catalog | Báo cáo chi tiết & Phân tích lỗi theo từng app | Mọi loại GPU / CPU |
| **01** | [**`01_train_asr.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_train_asr.ipynb) | **ASR Fine-Tuning**: Tinh chỉnh LoRA Whisper Large-v3-Turbo (`r=32, alpha=64`) trên 5.036 cặp audio tiếng Việt có tên riêng & số. | `train+public_test/train/` (Audio + Text) | Checkpoint LoRA tại `whisper_turbo_lora_exp/` | T4 (16GB) hoặc L4 / A100 (~15 phút) |
| **02** | [**`02_asr_inference.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference.ipynb) | **ASR Inference**: Nhận dạng âm thanh tập test với Whisper Large-v3-Turbo + Hotwords contextual biasing + Khử trôi vị trí (positional drift). | `public_test/` audio + Checkpoint LoRA (nếu có) | `asr_inference/asr_006_dual_fusion_experiment.jsonl` | T4 hoặc L4 (~8–10 phút cho 634 audio) |
| **03** | [**`03_agent_train.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train.ipynb) | **Agent SFT Training**: Huấn luyện SFT LoRA cho **Qwen3.5-4B** (kế thừa từ kỷ lục SUB-009) kèm Pre-Write Micro-Scratchpad & Synthetic 11 Unseen Apps. | `train/` JSONL + Tool Schemas | Checkpoint LoRA tại `checkpoint_experiment/` | L4 hoặc A100 (BF16 native) hoặc T4 (QLoRA 4-bit) |
| **04** | [**`04_agent_inference.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference.ipynb) | **Agent ReAct Inference**: Chạy suy luận sinh tool calls hoàn chỉnh, tích hợp bộ ba phòng vệ tối cao: RuntimeStateTracker, Anti-Early-Stop và Query Sanitizer. | `asr_006_dual_fusion_experiment.jsonl` + Checkpoint LoRA | `submissions/sub_010_react_qwen35_colab.zip` | T4, L4 hoặc A100 (~12–15 phút) |

---

## 🚀 2. Điểm Nhấn Kiến Trúc & Cải Tiến v11 Trong Các Notebook

### A. Tầng ASR (`01_train_asr.ipynb` & `02_asr_inference.ipynb`)
1. **Whisper Large-v3-Turbo LoRA**:
   - Sử dụng mô hình nhận dạng giọng nói 809M tham số tối ưu tốc độ và chất lượng tiếng Việt vượt trội.
   - LoRA target các module `q_proj`, `v_proj` giúp hội tụ cực nhanh sau 3 epochs mà không làm suy giảm ngữ nghĩa gốc.
2. **Hotwords Contextual Biasing & 33 Phonetic Rules**:
   - Tự động nạp tên riêng và thực thể từ ngữ cảnh hội thoại vào stream giải mã (`hotwords_score=1.5`).
   - Khử triệt để lỗi sai âm đặc trưng (*"truyền toàn/đình"* $\rightarrow$ *"truyền hình"*, email *"a còng"* $\rightarrow$ *"@"*).

### B. Tầng Agent LLM (`03_agent_train.ipynb` & `04_agent_inference.ipynb`)
1. **Nền Tảng Base Model SOTA**:
   - Ưu tiên hàng đầu `Qwen/Qwen3.5-4B` — nền tảng cốt lõi đã đưa SUB-009 bứt phá từ 42.94 lên 61.78 điểm.
   - Tự động fallback linh hoạt sang `Qwen/Qwen2.5-3B-Instruct` hoặc `Qwen/Qwen2.5-7B-Instruct` khi cần.
2. **`RuntimeStateTracker` (Chặn 100% 15 lệnh `done=False`)**:
   - Theo dõi số dư ví, tài khoản ngân hàng, tồn kho tủ lạnh (`pantry`), ghế xe buýt/tàu (`train_bus_tickets`), trạng thái đơn hàng (`ecommerce`), kênh truyền hình khả dụng (`tv.guide`).
   - Kiểm tra trực tiếp trước khi gọi `env.call()`, đảm bảo không bao giờ bị trừ điểm lãng phí vì gọi hàm không đủ điều kiện thực thi.
3. **`Anti-Early-Stop & Fake-Narration Reprompt`**:
   - Tự động phát hiện khi mô hình dừng non sau câu lệnh tra cứu ở các mẫu đa ý định (cứu 17 mẫu test).
   - Buộc mô hình tiếp tục suy luận và xuất `<tool_call>` thay vì chỉ mô tả suông hành động.
4. **`Pre-Call Query Sanitizer`**:
   - Chuẩn hóa danh xưng tiếng Việt ở `contacts.search` (bác, chú, cô, dì, bạn, anh, em...).
   - Ánh xạ trực tiếp tên địa danh sang mã sân bay IATA trong `flights.search`.

---

## 🛠️ 3. Hướng Dẫn Vận Hành Trên Google Colab

1. **Chuẩn bị dữ liệu trên Google Drive**:
   - Đảm bảo Google Drive của bạn có thư mục:
     `/content/drive/MyDrive/zaic-2026/lifemate/`
   - Đặt dataset cuộc thi `train+public_test.zip` (hoặc thư mục đã giải nén) vào đây.
2. **Trình tự thực thi**:
   - **Bước 1**: Mở và chạy `01_train_asr.ipynb` nếu muốn tinh chỉnh ASR LoRA (hoặc dùng checkpoint có sẵn).
   - **Bước 2**: Chạy `02_asr_inference.ipynb` để sinh ra file transcript `asr_006_dual_fusion_experiment.jsonl`.
   - **Bước 3**: Chạy `03_agent_train.ipynb` để huấn luyện LoRA cho Qwen3.5-4B.
   - **Bước 4**: Chạy `04_agent_inference.ipynb` để chạy ReAct agent kết hợp ASR transcript và lưu file ZIP nộp bài vào Google Drive `submissions/`.
   - **Bước 5**: Dùng `00_evaluator.ipynb` để đánh giá cục bộ nếu chạy trên tập train holdout.

> [!TIP]
> Tất cả các notebook đều được cấu hình cơ chế tự động giải phóng VRAM (`torch.cuda.empty_cache()`, `gc.collect()`), tự động phát hiện GPU (T4 / L4 / A100) để chọn dtype (`bfloat16` hoặc `float16`), và tự động sao lưu kết quả về Google Drive, bảo toàn 100% tiến trình ngay cả khi mất kết nối trình duyệt.
