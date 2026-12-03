# Zalo AI Challenge 2026 — Team `makeptitgreatagain`

Repository lưu trữ toàn bộ mã nguồn, dữ liệu huấn luyện, notebook nghiên cứu và giải pháp hoàn chỉnh (Final Solution) của đội thi **makeptitgreatagain** tham dự **Zalo AI Challenge 2026**.

---

## 🏆 Giới thiệu Tổng quan (Overview)

Cuộc thi gồm hai track nghiên cứu và ứng dụng AI chuyên sâu:
1. **LifeMate (Voice Agent & Multimodal Assistant)**: Xây dựng trợ lý ảo thông minh tương tác bằng giọng nói (Voice-first Agent) có khả năng nghe hiểu tiếng Việt qua ASR, suy luận và gọi công cụ (Tool Calling / Function Calling) thông qua LLM hoàn toàn **offline (`--network none`)**.
2. **DataMate (Tabular QA Agent)**: Agent hỏi đáp tiếng Việt trên dữ liệu dạng bảng (CSV, Excel, SQLite) hỗ trợ tool-first agent, Python code agent, DuckDB store và đánh giá theo chỉ số PA (`PA = (đúng − sai) / số câu`).

---

## 📁 Cấu trúc Thư mục Dự án (Project Structure)

```text
zalo-ai-challenge-2026/
├── DataMate/                     # Mã nguồn, mô hình và pipeline cho track DataMate
│   ├── agent_runner/             # Runner thực thi agent độc lập
│   ├── datasets/                 # Dữ liệu train, public_test (bị gitignore)
│   ├── docker/                   # Cấu hình Docker bổ sung
│   ├── docs/                     # Quy định và tài liệu kỹ thuật DataMate
│   ├── notebooks/                # Notebook thử nghiệm
│   ├── scripts/                  # Script tiện ích (export SQLite, ...)
│   ├── src/                      # Package Python chính (app, agents, providers, data, domain, runtime)
│   ├── tests/                    # Kiểm thử hồi quy (pytest)
│   ├── training_code/            # Mã nguồn huấn luyện
│   ├── Dockerfile                # Cấu hình container cho DataMate
│   ├── predict.sh                # Entrypoint suy luận
│   ├── run.py                    # CLI launcher (login, predict, score)
│   ├── requirements.txt          # Thư viện phụ thuộc pip
│   ├── environment.yml           # Môi trường Conda
│   ├── pyproject.toml            # Cấu hình project Python
│   └── README.md                 # Tài liệu chi tiết track DataMate
├── LifeMate/                     # Toàn bộ pipeline và đóng gói nộp bài track LifeMate
│   ├── datasets/                 # Tập dữ liệu mẫu và benchmark
│   ├── docs/                     # Tài liệu quy định và đặc tả từ BTC
│   ├── notebooks/                # Các notebook nghiên cứu và huấn luyện (ASR, LLM, LoRA)
│   ├── scripts/                  # Scripts tiện ích và công cụ tự động hóa
│   ├── src/                      # Package Python cốt lõi của track LifeMate
│   │   └── lifemate/             # Module Agent E1P2, ASR Gipformer, ToolEnv, Docker Inference
│   ├── training_code/            # Mã nguồn huấn luyện offline & tạo data_manifest.json
│   ├── Dockerfile                # Dockerfile kế thừa vllm/vllm-openai:v0.10.1.1
│   ├── predict.sh                # Entrypoint suy luận offline (tự khởi động vLLM + Agent loop)
│   ├── requirements.txt          # Thư viện phụ thuộc (sherpa-onnx, soundfile, pydantic, psutil)
│   ├── README.md                 # Báo cáo kỹ thuật chi tiết giải pháp LifeMate
│   ├── submission_info.txt       # Thông số MD5, byte size và link Drive nộp bài
│   └── SUBMISSION_LOG.md         # Nhật ký chi tiết các lần nộp và tối ưu hóa
├── .gitignore                    # Cấu hình bỏ qua tệp tạm và dữ liệu nặng
└── README.md                     # Tài liệu tổng quan dự án
```

---

## 🚀 Track LifeMate: Final Solution Architecture

### 1. Kiến trúc Hệ thống (Pipeline)
* **ASR (Speech-to-Text)**: **Gipformer 68M ONNX** tối ưu hóa suy luận CPU đa luồng qua `sherpa-onnx`, đảm bảo nhận dạng giọng nói tiếng Việt chuẩn xác và độ trễ cực thấp (< 0.5s/audio).
* **LLM Engine**: **Qwen3.5-4B** kết hợp adapter tinh chỉnh **LoRA** (`llm-lora-p1`).
* **Serving Engine**: Khởi chạy local **vLLM OpenAI API Server** với cờ `--enable-lora`, giới hạn context $\le 16\text{K}$ tokens.
* **Quy chuẩn cuộc thi**:
  * Tổng tham số pipeline: ~4.1B tham số (tuân thủ nghiêm ngặt giới hạn < 6B tổng và < 5B LLM).
  * Chạy **100% offline**, không kết nối internet, tương tác với môi trường thông qua duy nhất giao diện `zaic_tools.ToolEnv`.

### 2. Thông tin Nộp bài Chính thức (Submission Deliverables)
* **Tên đội**: `makeptitgreatagain`
* **Mã Checksum MD5**: `1f1300e61f0a9ef0a06440ebbd797a8e`
* **Kích thước Uncompressed Tar**: `18557048345` Bytes
* **File nén Docker**: `zaic2026_lifemate_makeptitgreatagain.tar.gz` (~17.3 GB)
* **Thư mục lưu trữ Public**: [Google Drive Folder](https://drive.google.com/drive/folders/1saebUEghxTH2tOsZGLlkH34jU2ECibWO)
* **Tệp Docker Image Direct Link**: [Google Drive File](https://drive.google.com/file/d/17WE0oJgLJCNBHwbokyFcG_Ws4SQ11NDR/view?usp=drivesdk)

---

## 🛠️ Hướng dẫn Tái hiện / Chạy Thực nghiệm

### 1. Nạp và Chạy Docker Container (Offline Inference)
```bash
# 1. Tải và load Docker image từ file nén
docker load -i zaic2026_lifemate_makeptitgreatagain.tar.gz

# 2. Chạy suy luận offline theo chuẩn BTC (mount dữ liệu private_test và thư mục kết quả)
docker run --rm --gpus all --network none \
  -v /path/to/private_test:/data:ro \
  -v /path/to/result:/result \
  zaic2026_lifemate_makeptitgreatagain:final
```
Kết quả suy luận sẽ được tự động xuất tại `/result/submission.jsonl`.

---

## 📊 Track DataMate: Tabular QA Agent

### 1. Kiến trúc Module (`DataMate/src/`)
* `app/`: CLI, command API (`predict`, `score`), cấu hình, pipeline (`BatchPipeline`), checkpoint và reporting.
* `agents/`: Luồng tool-first, luồng Python code agent (`--agent-mode tools` / `code`), prompt và ngân sách chung mỗi câu.
* `providers/`: Client kết nối backend thử nghiệm (ChatGPT Web, Groq).
* `data/`: Đọc split, CSV/Excel/SQLite ingestion, profiler, DuckDB store và query tools.
* `domain/`: Registry/query engine/handler tool, rulebook, xử lý thời gian, chuẩn hoá đáp án và evaluator.
* `runtime/`: Python sandbox và quản lý trạng thái thực thi.

### 2. Cài đặt & Chạy thử nghiệm (từ thư mục `DataMate/`)
```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
Copy-Item .env.example .env

# Kiểm thử hồi quy
python -m pytest -q

# Chạy benchmark & chấm điểm (ví dụ backend Groq)
python run.py predict --backend groq --model "<model-id>" --data-dir datasets/train --limit 100 --stratified --output submissions/train_run.jsonl --logs-dir logs/train_run
python run.py score --pred submissions/train_run.jsonl --ref datasets/train/answers.jsonl
```
Chi tiết đầy đủ xem tại [DataMate/README.md](DataMate/README.md) và [LifeMate/README.md](LifeMate/README.md).

---

## 👥 Thành viên Đội thi (Team Members)
* Đội thi: **makeptitgreatagain**
* Đại diện kỹ thuật: Đặng Thành Tài (`dangthanhtai.contact@gmail.com` / `n23dccn120@student.ptithcm.edu.vn`)
