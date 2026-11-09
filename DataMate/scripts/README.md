# DataMate Scripts & Utilities

Thư mục này chứa các công cụ hỗ trợ ngoại vi cho giải đấu Zalo AI Challenge 2026, tách biệt hoàn toàn khỏi pipeline inference chính nằm trong `src/`.

---

## 1. Cấu Trúc Thư Mục

```
scripts/
├── export/
│   └── export_all_to_sqlite.py    # Xuất toàn bộ dữ liệu Excel/CSV (dev_001..014) ra file SQLite
├── analysis/
│   ├── analyze_all_questions.py   # Thống kê câu hỏi, phát hiện emoji, từ lóng teencode
│   ├── deep_dataset_analysis.py   # Phân tích sâu ngữ nghĩa, từ vựng, độ phức tạp của câu hỏi
│   ├── count_businesses.py        # Đếm số lượng câu hỏi phân bổ theo từng business
│   ├── find_slash_dates.py        # Tìm kiếm các mẫu ngày viết tắt dạng MM/YY (vd: 10/26, 3/25)
│   ├── find_compare.py            # Phân tích các dạng câu hỏi so sánh
│   └── inspect_all_readmes.py     # Đọc nhanh tóm tắt README của toàn bộ business
└── tools/
    ├── merge_submission.py        # Ghép (merge) các file dự đoán patch vào submission tổng
    ├── check_prompt_length.py     # Đo lường và kiểm soát độ dài prompt cho từng business
    ├── test_prompt_budget.py      # Kiểm thử giới hạn token và ngân sách ngữ cảnh (context budget)
    ├── test_vllm_call.py          # Kiểm thử kết nối và latency của server vLLM
    ├── eval_pilot_live.py         # Đánh giá nhanh kết quả pilot trên tập test
    ├── scan_all_errors.py         # Quét và tổng hợp các câu trả lời sai / lỗi từ log chạy
    └── inspect_logs.py            # Công cụ trích xuất và phân tích log chi tiết
```

---

## 2. Hướng Dẫn Sử Dụng Nhanh

### Xuất Dữ Liệu Ra SQLite (Dùng cho DBeaver hoặc SQL analysis)
```bash
python scripts/export/export_all_to_sqlite.py
```
Kết quả sinh ra tại `DataMate/databases/public_test/*.sqlite` và `DataMate/databases/public_test_all.sqlite`.

### Phân Tích Dataset
```bash
python scripts/analysis/count_businesses.py
python scripts/analysis/find_slash_dates.py
python scripts/analysis/analyze_all_questions.py
```

### Ghép & Chuẩn Hóa File Submission
```bash
python scripts/tools/merge_submission.py --main submissions/submission_public_test_vllm.jsonl --patch submissions/submission_dev012_rerun.jsonl --output submissions/submission.jsonl
```

