# DataMate Dataset Documentation

---

## Business Types

The data covers a wide range of Vietnamese small businesses: grocery stores, coffee and bubble-tea shops, restaurants, pharmacies, building-material stores, motorbike repair shops, mother-and-baby stores, and more.
- The **private test** includes business types that do not appear in the training or public test data.
- Each business covers 12–30 months of activity with seasonality (Tết, Mid-Autumn, public holidays, paydays, weekends) and ranges from a few hundred to about 300,000 rows.

---

## Package Structure

```text
<split>/
├── data/<business_id>/
│   ├── *.csv | *.xlsx | *.sqlite   # One or more data files
│   └── README.md                   # Business description and notes
├── rulebook.md                     # Default rules and vocabulary
├── calendar.csv                    # Solar–lunar calendar (Tết)
├── questions.jsonl                 # One question per line
└── answers.jsonl                   # Training only
```

---

## Files Description & Examples

### 1. `questions.jsonl`
Contains one question per line:

```json
{"id": "q_01234", "business_id": "biz_017", "question": "thang nay hang nao ban cham nhat, ton nhieu ma ban ko dc", "as_of_date": "2026-08-27"}
```

### 2. `answers.jsonl` (Training only)
Contains the reference answer for every training question, linked by `id`. Each line follows the submission format, plus an `alias` field listing other accepted forms of a name answer (alternative spellings found in the data and the item code).
- Unanswerable questions have `"answer": null`.
- Submissions do not need to include the `alias` field.

**Sample record in `answers.jsonl`:**
```json
{"id": "q_06de33fa21cc", "type": "string", "answer": "Xi măng Hà Tiên PCB40 bao 50kg", "alias": ["SP0001"]}
```

### 3. Business README (`data/<business_id>/README.md`)
The quality of `README.md` varies across businesses: some come with a full data dictionary, others with a few informal notes, and some with almost nothing.

### 4. Business Rules (`rulebook.md`)
Each split ships its own rulebook (`rulebook.md`), which fixes the default meaning of common terms whenever the question does not say otherwise.
- The rulebook may differ between splits, so your agent must read and apply the rulebook of the split it is answering, not a hardcoded copy of the training rulebook.
- **Typical rules:**
  - **Revenue:** Sum of line amounts after line-level discounts (order-level vouchers are not deducted), excluding VAT and delivery fees, excluding cancelled orders and orders with any returned item.
  - **“Bán chạy”:** Measured by quantity.
  - **Week:** Runs Monday through Sunday.
  - **“Tháng này”:** The month containing the as-of date, up to and including that date.
  - **Default cost:** Weighted-average purchase cost by lot.
  - **Tết window:** 23 tháng Chạp to mùng 10 (lunar calendar).

---

## Submission Format

### 1. Submission File (`submission.jsonl`)
In both rounds, upload a `submission.jsonl` file with one JSON object per line:

```json
{"id": "q_01234", "type": "string", "answer": "Sting dâu 330ml"}
{"id": "q_01235", "type": "number", "answer": 48250000}
{"id": "q_01236", "type": "percent", "answer": -12.45}
{"id": "q_01237", "type": "date", "answer": "2026-08-15"}
{"id": "q_01238", "type": "boolean", "answer": true}
{"id": "q_01239", "type": "list", "answer": ["Cà phê sữa", "Bạc xỉu", "Trà đào"]}
{"id": "q_01240", "type": "table", "answer": {"columns": ["khach_hang", "so_tien_no"], "rows": [["Chị Lan", 3200000], ["Anh Tú", 1500000]]}}
{"id": "q_01241", "type": "unanswerable", "reason": "Dữ liệu không có giá vốn nên không tính được lợi nhuận"}
{"id": "q_01242", "type": "abstain"}
```

- Questions missing from the file are scored as `abstain`.
- The `reason` field is optional.
- The number of submissions per day follows general regulations.

### 2. Docker Image Requirements
The Docker image must contain:
- Source code (training and inference).
- Model weights.
- `predict.sh` that reads the test set from `/data` and writes `/result/submission.jsonl`.
- `README`.
- **Per-question logs:** Write logs to `/result/logs/` in any format, containing at least:
  - Question ID (`id`)
  - Final answer
  - Elapsed time
  - Execution trace (e.g., generated code, execution output) showing how the answer was reached.
  - *Note:* Organizers use these logs to resolve differences between your uploaded result and their re-run (Rule 8).

---

## Data Downloads

- **Data Train:** [Download ZIP](https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/train.zip)
- **Public Test:** [Download ZIP](https://dl-challenge.zalo.ai/2026/datamate_dkewxftdzo/public_test.zip)
