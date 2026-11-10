# DataMate — Tabular QA Agent

Agent hỏi đáp tiếng Việt trên dữ liệu CSV, Excel và SQLite. Các lệnh dưới đây chạy từ thư mục `DataMate`.

## Cài đặt

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
Copy-Item .env.example .env
```

Nếu đã có `.env`, giữ cấu hình hiện tại. Có thể dùng `environment.yml` thay cho cài đặt pip thủ công.

## Đăng nhập ChatGPT Web

```powershell
python run.py login
```

Code tự tạo và dùng duy nhất profile mặc định `.chatgpt_profile_login` trong thư mục dự án. Sau khi đăng nhập và hoàn tất MFA, Chrome lưu cookies/phiên đăng nhập vào profile này. Đóng các cửa sổ dùng profile đó trước khi chạy `predict`.

Không cần tạo thư mục profile thủ công hoặc tạo profile mới cho từng lần chạy. `login` và `predict` dùng cùng mặc định. Phiên có thể hết hạn và cần đăng nhập lại. Xoá profile sẽ làm mất phiên đã lưu; không đưa profile vào Git hay chia sẻ nó.

Chỉ dùng `--browser-profile` hoặc `DATAMATE_BROWSER_PROFILE` khi thực sự muốn đổi profile. Đường dẫn tương đối được tính từ thư mục dự án, đường dẫn tuyệt đối giữ nguyên. Nếu chuyển từ cấu hình cũ `DataMate/.chatgpt_profile_login`, đổi thành `.chatgpt_profile_login` hoặc đường dẫn tuyệt đối.

## Chạy và tiếp tục checkpoint

```powershell
python run.py predict `
  --backend chatgpt_web --agent-mode tools `
  --data-dir datasets/public_test `
  --output submissions/submission.jsonl `
  --logs-dir logs/public_test --workers 8
```

Mặc định tiếp tục file kết quả hiện có. `--retry-abstain` chạy lại câu bỏ qua; `--no-resume` bắt đầu lại và xoá nội dung file output được chỉ định. Khi thay model hoặc phiên bản xử lý để benchmark, dùng output và logs mới để tránh trộn kết quả cũ.

Mỗi câu dùng chung ngân sách qua tool, lần sửa lỗi và Python fallback: tối đa 6 bước, 8 lần gọi `chat_completion` và 900 giây theo mặc định. Có thể đổi bằng `--max-question-steps`, `--max-model-calls`, `--question-timeout` hoặc biến `DATAMATE_MAX_QUESTION_STEPS`, `DATAMATE_MAX_MODEL_CALLS`, `DATAMATE_QUESTION_TIMEOUT`. Trace ghi số bước, số lần gọi và thời gian đã dùng; hết ngân sách thì trả `abstain`. Retry HTTP nội bộ của provider được giới hạn bởi thời gian toàn câu nhưng chưa được đếm riêng vào trần `chat_completion`.

Mỗi worker ChatGPT Web dùng một tab. Số worker không thể dùng trực tiếp làm cấu hình tối ưu cho inference model cục bộ. Khi gặp giới hạn hoặc yêu cầu xác minh của dịch vụ, pipeline giữ checkpoint và dừng để người dùng xử lý.

## Benchmark và chấm điểm

```powershell
python run.py predict `
  --backend groq --model "<model-id>" `
  --data-dir datasets/train --limit 100 --stratified `
  --output submissions/train_run.jsonl --logs-dir logs/train_run

python run.py score `
  --pred submissions/train_run.jsonl `
  --ref datasets/train/answers.jsonl
```

ChatGPT Web và backend API hiện tại phục vụ thử nghiệm. Chúng chưa phải giải pháp offline hợp lệ để triển khai cuộc thi. Baseline chính cần model đáp ứng giới hạn tổng tham số ≤15B và điều kiện trong `docs/rules.md`; cấu hình Groq mặc định hiện tại không đáp ứng giới hạn này. Dùng `--agent-mode tools` hoặc `--agent-mode code` trên Groq và vLLM để chọn đường agent. Refactor cấu trúc không thay thế việc xây dựng backend inference offline.

PA = (đúng − sai) / số câu. Agent thực thi thành công không đồng nghĩa đáp án đúng nghiệp vụ.

## Kiến trúc

- `run.py`: launcher, thiết lập encoding terminal.
- `src/app/`: CLI, command API, cấu hình, pipeline, backend composition, checkpoint và reporting.
- `src/agents/`: luồng tool-first, luồng Python code agent, prompt và ngân sách chung mỗi câu.
- `src/providers/`: client ChatGPT Web và Groq.
- `src/data/`: đọc split, CSV/Excel/SQLite ingestion, profiler, DuckDB store, facade query tools và parser dữ liệu bảng.
- `src/domain/`: registry/query engine/handler tool, rulebook, xử lý thời gian, chuẩn hoá đáp án và evaluator.
- `src/runtime/`: Python sandbox và quản lý trạng thái thực thi.

Các API thường dùng:

- `src.data.dataset.DatasetSplit`, `RunSelection`: chuẩn bị cùng một tập benchmark cho nhiều model.
- `src.app.commands.predict`, `score`: chạy/chấm từ Python mà không cần argparse.
- `src.app.pipeline.BatchPipeline`: inject backend hoặc checkpoint store riêng.
- `src.data.query_tools.execute_tool`: tái sử dụng query engine đã kiểm tra.

Inference biên dịch train, public và private qua cùng normalizer chung; `business_id` chỉ định vị dữ liệu và cache. Để tái xuất các SQLite public đã chuẩn hóa trước đây, dùng `scripts/export/export_refactored_sqlite.py`, nơi gọi mode `legacy_public_export` tường minh. Các cột nghiệp vụ dẫn xuất của mode cũ chưa có đủ ở đường chung; xem [trạng thái refactor](docs/datamate-code-refactor-plan.md) trước khi dựa vào chúng.

Giữ các hàm chuyển đổi, tính toán và chấm điểm thuần ở dạng hàm. Tách các thành phần có trách nhiệm và vòng đời riêng thành class; không tạo class chỉ để bọc từng hàm.

## Dữ liệu và kiểm thử

- `datasets/`, `docs/`: dữ liệu và tài liệu cuộc thi.
- `submissions/`, `logs/`: kết quả và bằng chứng chẩn đoán; giữ các lượt train/public có giá trị đối chiếu.
- `.cache/`: bundle đã biên dịch và DB, phục vụ nhiều lần chạy.
- `.chatgpt_profile_login/`: phiên đăng nhập duy nhất được giữ lại.
- `tests/`: kiểm thử hồi quy, gồm checkpoint, resume, dừng khi bị chặn và đường dẫn profile.

```powershell
python -m pytest -q
python run.py --help
```

Kiểm thử pipeline dùng backend giả, không gửi câu hỏi tới dịch vụ và không ghi vào submission thật.
