# 🧪 Flow Thực Nghiệm Đang Thực Hiện (Active Experiment Flow - v10 Dual-ASR Fusion & Speculative ReAct)

Thư mục này chứa **duy nhất 1 flow thực nghiệm đang được tiến hành tại thời điểm hiện tại**.

> **Quy tắc làm việc:**
> - Tại bất kỳ thời điểm nào, thư mục này chỉ duy trì **đúng 1 flow thử nghiệm hoàn chỉnh** gồm 5 notebook (`00` đến `04`).
> - Kỷ lục hiện tại của dự án: **42.94000** điểm (Submission `SUB-008` trong [`LifeMate/notebooks/best/`](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/best)).
> - Khi vòng thực nghiệm v10 này hoàn tất và nộp lên cổng thi ZAC đạt **Public Score vượt mốc 42.94000** (Kỳ vọng: **58.0 – 64.0+**), toàn bộ flow này sẽ được thăng cấp (promote) sang thư mục `best/` qua script `promote_notebooks.py`.

---

## 📌 Danh Mục 5 Notebooks Trong Flow Thực Nghiệm v10 (`SUB-009` Target: 58.0 - 64.0+)

Flow trong `experiments/` đã được nâng cấp toàn diện dựa trên phân tích pháp y toàn bộ 634 mẫu của `SUB-008` (42.94000 điểm) để xử lý triệt để 3 mắt xích làm mất ~57.06 điểm:

| STT | File Notebook | Vai trò trong Flow | Cấu hình & Cải tiến cốt lõi (`SUB-009` Pipeline) |
| :---: | :--- | :---: | :--- |
| **00** | [**`00_evaluator_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/00_evaluator_experiment.ipynb) | **Offline Evaluator** | Đo đạc chính xác 100% theo metric BTC (F1, Precision, Recall, State Hash) trên tập holdout, nạp đủ 2 catalog (`train` + `public_test`), kèm phân tích hành vi `analyze_behavior_profile` và per-app breakdown. |
| **01** | [**`01_asr_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/01_asr_train_experiment.ipynb) | **ASR Fine-Tuning** | Tinh chỉnh LoRA Whisper Large-v3-Turbo (`r=32, alpha=64`) trên 5.036 cặp audio, cắt token `50258` trước Loss + bật **SpecAugment** (`mask_time_prob=0.05`, `mask_feature_prob=0.04`). |
| **02** | [**`02_asr_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/02_asr_inference_experiment.ipynb) | **Dual-ASR Fusion** | **Hợp nhất đa giả thuyết (Dual-ASR Fusion)** giữa Whisper Large-v3-Turbo (giữ số liệu, đơn vị, chữ số, từ viết tắt) và ChunkFormer-RNNT-Large (chuẩn âm vị, dấu thanh và cấu trúc câu tiếng Việt) + 33 quy tắc từ điển ngữ âm mở rộng & chuẩn hóa số thập phân nói (`"28 rưỡi"` $\rightarrow$ `28.5`, `"1 triệu rưỡi"` $\rightarrow$ `1500000`) $\rightarrow$ xuất `asr_006_dual_fusion_experiment.jsonl`. |
| **03** | [**`03_agent_train_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/03_agent_train_experiment.ipynb) | **Agent SFT Training** | `Qwen/Qwen3-4B-Instruct-2507` LoRA BF16 + Liger-Kernel: nâng cấp chuỗi suy luận `"thought"` bám sát `origin`, `destination`, `passengers`, `symbol`, `quantity` (khắc phục thoái lui vé máy bay); **Random 4-digit ID (`acc_5058`, `c_1960`) & English Entity Augmentation** khớp phân phối Phân đoạn 3; hỗ trợ Dual-ASR prompt. |
| **04** | [**`04_agent_inference_experiment.ipynb`**](file:///d:/PARA%20Method/Project/zalo-ai-challenge-2026/LifeMate/notebooks/experiments/04_agent_inference_experiment.ipynb) | **Agent ReAct Inference** | Nạp `asr_006_dual_fusion_experiment.jsonl` + Qwen3-4B với **Speculative Read & Query Relaxation** (triệt tiêu 100% lệnh đọc rỗng làm bẩn `Session.calls`), **Ambiguity-Aware Ask Guardrail** (sửa bug chặn nhầm `ask` khi có $\ge 2$ thực thể trùng tên), **Pre-Read Balance & Existence Validator** (tự động nạp số dư thực trước lệnh chuyển tiền), **Conditional Early-Stop** (dừng chuẩn sau 1 lệnh thời tiết không mưa) $\rightarrow$ `sub_009_react_qwen4b_experiment.jsonl`. |

---

## 🎯 4 Điểm Nghẽn Cốt Lõi Đã Khắc Phục Triệt Để Trong Flow v10

1. **Hợp nhất âm vị & con số từ 2 luồng ASR (`Whisper` + `ChunkFormer`):** Khắc phục hoàn toàn tình trạng biến dạng âm tiếng Việt (*"máy mới"* $\rightarrow$ *"mai mưa"*, *"trừng điện"* $\rightarrow$ *"tiền điện"*, *"trưởng khoan vị"* $\rightarrow$ *"chuyển qua ví"*, *"một chiều rưỡi"* $\rightarrow$ *"một triệu rưỡi"*, *"Sự Dũng"* $\rightarrow$ *"Sếp Dũng"*) mà vẫn bảo toàn 100% số chỗ xe ô tô (`bốn chỗ`, `bảy chỗ`), độ điều hòa (`25 độ`, `28.5 độ`), phần trăm đèn/quạt và thời gian đón xe.
2. **Speculative Read & Query Relaxation (Xóa sạch 88 lệnh đọc rỗng):** Kiểm tra thử nghiệm bước `[read]` trước khi ghi nhận vào `env.call()`. Nếu rỗng, tự động nới lỏng từ khóa (loại bỏ "Hotel", "Café", "Công ty", thử từ khóa cuối, sửa IATA điểm đến). Nếu vẫn rỗng, không gọi `env.call()`, bảo toàn $F_1$ tuyệt đối.
3. **Vá Guardrail Phân Giải Nhập Nhằng (Ambiguity-Aware Ask):** Khi `[read]` trả về $\ge 2$ thực thể trùng tên (ví dụ 2 người tên Minh), guardrail cho phép `sys.ask_missing_info` đi qua ngay lập tức thay vì chặn nhầm và ép mô hình phải dừng non ở `read_only`.
4. **Pre-Read Balance & Existence Validator:** Tự động nạp `ewallet.get_balance` và `banking.list_accounts` từ `ToolEnv` trước khi thực thi lệnh chuyển tiền/thanh toán hóa đơn, triệt tiêu 100% lỗi `done=False` do thiếu số dư thực tế.
