# Validation nhỏ trên train

Pilot đã khóa gồm 120 câu, bốn câu mỗi shop. Trong đó 36 câu thuộc các shop giữ riêng: 24 câu `heldout_family` và 12 câu `heldout_shop`, phủ chín shop. Danh sách câu vào inference không chứa đáp án; bộ chấm đọc `answers.jsonl` sau khi chạy.

Khi model offline đã phục vụ ở endpoint vLLM và `/v1/models` liệt kê đúng model ID, chạy 12 câu trải đều chín shop:

```powershell
python -m scripts.benchmark.run_train_benchmark --name heldout_12 --model Qwen/Qwen2.5-14B-Instruct-AWQ --cohort heldout --limit 12
```

Bỏ `--limit` để chạy đủ 36 câu heldout. Mỗi run lưu `questions.jsonl`, `questions.ids`, metadata hash code/dữ liệu và báo cáo PA. Dùng tên run mới cho lần chạy kế tiếp. Tập này giữ riêng shop/họ schema sau khi đã khảo sát toàn bộ train, nên chưa đại diện cho schema hoàn toàn chưa từng thấy. Không dùng kết quả heldout để chỉnh quy tắc rồi báo lại cùng tập như đánh giá độc lập.
