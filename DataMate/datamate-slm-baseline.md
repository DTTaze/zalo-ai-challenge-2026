# DataMate — Kế hoạch triển khai Baseline SLM Offline (≤15B)

## Mục tiêu
Thay thế backend thử nghiệm ChatGPT Web (`PA = 0.29` trên Public LB) bằng **SLM ≤15B chạy hoàn toàn offline trên vLLM** đóng gói trong Docker chuẩn BTC (`vllm/vllm-openai:v0.10.1.1`), khắc phục các lỗi pipeline làm mất điểm oan, kết hợp **gia cố Agent (Hướng 1)** và **Fine-tune / Chưng cất LoRA (Hướng 2)**, chạy hết Private Test trong **< 6 giờ trên 2 × RTX 5090** và đảm bảo $|\Delta\text{PA}| \le 0.03$.

---

## 1. Hiện trạng & Tài nguyên Nhóm (Cập nhật 07/11)

| Hạng mục | Chi tiết |
|---|---|
| **Điểm Public LB hiện tại** | **0.290** (ChatGPT Web 6-sol reasoning High, 1000 câu: 90 `abstain`, 26 `unanswerable`, ~600 đúng, ~310 sai) |
| **Nguyên nhân điểm 0.29** | (1) Cắt cụt `README` ở 1600 ký tự làm mất mục *Quy ước & Quy đổi ĐVT* ở cuối file; (2) Xếp hạng cả `khách lẻ`/`kl`; (3) Nhầm `table` vs `list`; (4) Chưa dùng 3,000 câu `train` làm few-shot/router; (5) Trộn 3 phiên bản code khi resume |
| **Nhân sự DataMate** | **3 thành viên** (chia 3 nhánh song song: Pipeline/Data, Agent/vLLM/Docker, SFT/Distillation) |
| **GPU sẵn có** | • **Cloud:** Colab Pro (A100/L4) + Kaggle (2×T4 32GB)<br>• **Local:** 1 × RTX 3060 Ti (12GB VRAM — test được 8B/14B AWQ 4-bit), 1 × RTX 5060 Ti (6GB — cùng kiến trúc Blackwell sm_120 để test CUDA 12.8), 1 × RTX 3050 Ti (4GB — chạy CPU/DuckDB/test) |
| **Mốc thời gian cứng** | • **16/11 23:59:** Hạn chót nộp Docker image (`.tar.gz` + `.md5` qua Google Drive)<br>• **20/11 – 23/11:** Chạy & nộp kết quả Private Test |

---

## 2. Quy chuẩn Bắt buộc từ Docker Guideline của BTC (`docs/zac2026_DataMate_docker_guideline_final.pdf`)

1. **Base Image khuyến nghị:** `vllm/vllm-openai:v0.10.1.1` (PyTorch `2.7.1+cu128`, vLLM `0.10.1.1`, hỗ trợ sẵn RTX 5090 Blackwell `sm_120`). Thời gian khởi tạo Qwen3-14B mẫu trên máy BTC: ~2 phút (`128,155 ms`).
2. **Workaround bắt buộc cho 2 × RTX 5090 của BTC (không có P2P):**
   - `ENTRYPOINT []`
   - `ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PIP_NO_CACHE_DIR=1 NCCL_P2P_DISABLE=1`
   - `RUN pip install --no-cache-dir --no-deps nvidia-nccl-cu12==2.27.7` (sửa lỗi treo khởi tạo 2 GPU của NCCL 2.26.2).
   - Lệnh BTC chạy chấm điểm:
     ```bash
     docker run --rm --gpus '"device=0,1"' --network none --shm-size=16g \
       --entrypoint bash -v /path/to/test:/data:ro -v /path/to/output:/result \
       zaic2026_datamate_<team_name>:final /code/predict.sh
     ```
3. **Cấu trúc thư mục cố định trong container (`/code/`):**
   - `/code/predict.sh` (chạy không tham số: `bash /code/predict.sh`)
   - `/code/README.md`, `/code/requirements.txt`, `/code/src/`, `/code/models/`
   - `/code/training_code/` (bắt buộc chứa code train/sinh dữ liệu, `train.sh`, `configs/`, `data/`, `logs/`, `checkpoints/`, `data_manifest.json` kèm SHA-256).
4. **Giới hạn dung lượng ảnh:** File `.tar` chưa nén tối đa **100 GB** (bản mẫu Qwen3-14B nặng ~50.6 GB `.tar` / ~34.4 GB `.tar.gz`).
5. **Schema bắt buộc của `/result/logs/` (Mục 3.3 Guideline — Cần sửa ngay trong code hiện tại):**
   - `id`: mã câu hỏi
   - `answer`: object đáp án cuối (hiện code đang ghi tên trường là `final_answer` → **phải có `answer`**)
   - `elapsed_ms`: số nguyên mili-giây từ lúc bắt đầu xử lý câu hỏi đến khi ra đáp án (hiện code đang ghi `elapsed_time` tính bằng giây)
   - `thinking`: nguyên văn chuỗi suy luận (`<think>...</think>` hoặc `reasoning_content`, không được cắt cụt; nếu gọi nhiều lượt thì lưu `list[str]`; nếu tắt thinking thì ghi `null`)
   - `code`: code Python thực tế đã chạy (hoặc `src/...::func` + `inputs` khi chạy tool định sẵn)
   - `output`: kết quả trả về hoặc `stdout`.

---

## 3. Lựa chọn Model SLM (Tổng tham số ≤ 15B)

> Không dùng thêm model embedding/reranker để dành trọn ngân sách 15B cho 1 SLM chính; phần khớp tên mặt hàng/khách hàng tiếp tục dùng `rapidfuzz` + từ điển chuẩn hoá.

| Model ứng viên | Tham số | Vai trò | Nơi chạy thử |
|---|---|---|---|
| **Qwen3-14B** (FP8 / AWQ hoặc BF16 `tp=2`) | 14.8B | **Ứng viên số 1** (BTC dùng chính model này làm ví dụ chuẩn trong Docker Guideline) | Colab Pro (A100/L4), Kaggle (2×T4), hoặc RTX 3060 Ti 12GB (bản AWQ 4-bit) |
| **Qwen2.5-Coder-14B-Instruct** | 14.7B | Đối chứng nhánh viết code Python (`code` mode) | Colab Pro / Kaggle |
| **Qwen3-8B** | 8.2B | Phương án tốc độ cao / chạy vừa 1 GPU 12GB–16GB dễ dàng | RTX 3060 Ti 12GB / Kaggle |

---

## 4. Phân công 8 Task (Cho 3 Thành viên: TV1, TV2, TV3)

- [ ] **T0 — Benchmark 100 câu Train & Sửa lỗi gốc Pipeline** *(TV1 — Hôm nay 07/11)*
  - Chạy `train_chatgpt_100.jsonl` (`--limit 100 --stratified`), chấm bằng `run.py score` để lấy bảng lỗi chi tiết theo từng `type` và `business`.
  - Sửa `profiler.py` & `tool_agent.py`: khử lặp mô tả cột giữa các file cùng cấu trúc và **luôn giữ trọn phần `## Quy ước` / `Quy đổi đơn vị`** ở cuối `README.md`.
  - Sửa `query_tools.py` & `sanitizer.py`: tự động loại `khách lẻ`/`kl`/`vãng lai`/`Phí phục vụ` khi xếp hạng khách/mặt hàng; thêm bộ phân loại `type` tiền định (`table` chỉ khi hỏi danh sách khách nợ kèm số tiền nợ; câu hỏi 2 số đo song song → `list`).
  - Chuẩn hoá log trong `agent.py` & `tool_agent.py` đúng Mục 3.3 Docker Guideline (`id`, `answer`, `elapsed_ms`, `thinking`, `code`, `output`).
  → **Verify:** `pytest` pass + chạy lại các câu sai trong `train_chatgpt_100` thấy PA tăng rõ rệt, 0 lỗi sai `type`.

- [ ] **T1 — Chia tập Dev chuẩn Leave-Business-Out & Few-shot Retriever** *(TV1 — 07–08/11)*
  - Tách 6 business đại diện đủ ngành trong `datasets/train` (~600 câu) làm `dev_holdout`, 24 business còn lại (~2,400 câu) làm `train_sft` + kho few-shot (tìm 3 câu mẫu gần nhất bằng `rapidfuzz` để mớm đúng `type` và cách tính).
  → **Verify:** Có file danh sách ID cố định cho `dev_holdout` và `train_sft`, tuyệt đối không rò rỉ dữ liệu.

- [ ] **T2 — Xây dựng Backend `local_vllm` chuẩn OpenAI** *(TV2 — 07–08/11)*
  - Thêm `src/providers/local_openai.py` kế thừa giao thức `LanguageModelClient`, kết nối `http://127.0.0.1:8000/v1`, trích xuất trọn vẹn `reasoning_content` / `<think>` vào trường `thinking` của log, hỗ trợ `guided_json` / `response_format` và `seed`.
  - Bỏ giới hạn cắt lịch sử 12,800 ký tự của Groq khi chạy `local_vllm` (context 32k).
  → **Verify:** Test local trên máy RTX 3060 Ti 12GB (với Qwen3-8B/14B-AWQ) và trên Colab/Kaggle chạy thông suốt 10 câu.

- [ ] **T3 — Benchmark Zero-shot SLM trên tập Dev** *(TV2 — 08–09/11)*
  - Đánh giá `Qwen3-14B` và `Qwen2.5-Coder-14B-Instruct` ở cả 2 chế độ (`tools` và `code`) trên 100–200 câu `dev_holdout` trên Kaggle 2×T4 / Colab Pro.
  → **Verify:** Bảng so sánh PA, tỉ lệ `correct / wrong / abstain`, latency trung bình/câu → Chốt kiến trúc model chính.

- [ ] **T4 — Gia cố Agent cho SLM (Hướng 1)** *(TV1 + TV2 — 09–12/11)*
  - Ép schema JSON bằng `guided_json` của vLLM cho bước lập kế hoạch tool.
  - Bổ sung view đơn hàng chuẩn hoá theo Rulebook §1 (đã `ffill` theo mã đơn, đã loại cả đơn có dòng trả hàng/huỷ) để SLM không phải tự đoán điều kiện lọc chuỗi mỗi lượt.
  - Thêm cơ chế **Self-Verification & Abstain Gate**: nếu code/tool giữa 2 lượt thử ra kết quả mâu thuẫn hoặc không khớp kiểu dữ liệu kỳ vọng → trả `abstain` (0 điểm) thay vì đoán mò (-1 điểm).
  → **Verify:** PA trên `dev_holdout` tăng tối thiểu +0.15 so với T3, tỉ lệ `wrong` dưới 15%.

- [ ] **T5 — Chưng cất & Fine-tune LoRA Qwen3-14B (Hướng 2, chạy song song T4)** *(TV3 — 08–12/11)*
  - Dùng dữ liệu `train_sft` (2,400 câu có sẵn đáp án chuẩn `answers.jsonl`): chạy sinh trace bằng teacher (`gpt-oss-120b` / script giải chuẩn) và **chỉ giữ các trace thực thi ra đáp án khớp 100% với `answers.jsonl`** (Rejection Sampling).
  - Fine-tune Qwen3-14B bằng Unsloth QLoRA trên Colab Pro / Kaggle, lưu toàn bộ script, config, log và `data_manifest.json` (kèm SHA-256) vào `/code/training_code/` đúng Mục 8 Guideline.
  - Merge adapter hoặc đóng gói kèm base model, so sánh PA trên `dev_holdout` với bản không SFT của T4.
  → **Verify:** Điểm PA trên `dev_holdout` của bản SFT > bản base; thư mục `training_code/` đầy đủ chứng cứ xác minh.

- [ ] **T6 — Kiểm soát Thời gian (< 6h) & Tính Tái lập (|ΔPA| ≤ 0.03)** *(TV2 — 12–13/11)*
  - Cố định `temperature=0`, `seed=42`, giới hạn `max_tokens` của phần `<think>` để tránh suy luận lan man.
  - Thêm bộ đếm thời gian tổng trong `BatchPipeline`: ghi `submission.jsonl` ngay sau mỗi câu; nếu tổng thời gian vượt 5h20p thì chuyển sang chế độ 1-turn nhanh, vượt 5h45p thì ghi `abstain` cho các câu còn lại để bảo toàn điểm.
  → **Verify:** Chạy 2 lần độc lập trên cùng tập câu hỏi, kiểm tra $|\text{PA}_1 - \text{PA}_2| \le 0.03$.

- [ ] **T7 — Đóng gói Docker `/code/` & Kiểm thử Offline** *(TV2 + TV3 — 13–15/11)*
  - Viết `Dockerfile` dựa trên `vllm/vllm-openai:v0.10.1.1` theo đúng mẫu trang 8 của Guideline (có `nvidia-nccl-cu12==2.27.7`, `NCCL_P2P_DISABLE=1`, `HF_HUB_OFFLINE=1`).
  - Cập nhật `/code/predict.sh`: khởi động vLLM (`--tensor-parallel-size 2` hoặc 2 instance data-parallel trên 2 GPU) → đợi healthcheck → chạy `python3 /code/run.py predict --backend local_vllm --data-dir /data --output /result/submission.jsonl --logs-dir /result/logs --fill-abstain`.
  → **Verify:** Chạy lệnh kiểm tra Mục 10 Guideline (`--network none --shm-size=16g --entrypoint bash`), kiểm tra dung lượng `.tar` ≤ 100GB và schema `/result/logs/`.

- [ ] **T8 — Chạy Full Public Test bằng SLM, Xuất `.tar.gz` + `.md5` & Nộp bài** *(Cả nhóm — 15–16/11)*
  - Chạy Docker SLM trên toàn bộ 1,000 câu `public_test`, nộp lên Public LB để xác nhận điểm thực tế của SLM.
  - Xuất ảnh bằng `set -o pipefail; docker save ... | pigz -p 8 > zaic2026_datamate_<team_name>.tar.gz`, đo byte `.tar` bằng `pigz -dc ... | wc -c`, tạo `.md5`, upload Google Drive và tải lại kiểm tra `md5sum -c` trên máy khác trước 23:59 ngày 16/11.

---

## Done When
- [ ] Đã có báo cáo lỗi thực nghiệm từ `train_chatgpt_100.jsonl` và sửa xong các lỗi cắt README / lọc khách lẻ / sai `type` / sai schema log.
- [ ] Docker image `zaic2026_datamate_<team_name>:final` chạy thành công với `--network none --shm-size=16g --entrypoint bash ... /code/predict.sh`.
- [ ] Mỗi câu hỏi đều có bản ghi hợp lệ trong `/result/submission.jsonl` và `/result/logs/` (đủ `id`, `answer`, `elapsed_ms`, `thinking`, `code`, `output`).
- [ ] Thời gian ước tính cho Private Test < 6 giờ, chênh lệch 2 lần chạy ≤ 0.03 PA, dung lượng `.tar` ≤ 100 GB.
