import json
import re
from pathlib import Path
from collections import Counter, defaultdict

train_p = Path('datasets/train/questions.jsonl')
pub_p = Path('datasets/public_test/questions.jsonl')

records = []
for p in [train_p, pub_p]:
    if p.exists():
        for line in p.read_text(encoding='utf-8').splitlines():
            if line.strip():
                obj = json.loads(line)
                obj['split'] = p.parent.name
                records.append(obj)

print(f"Total questions loaded: {len(records)}")

# 1. Linguistic & Lexical Analysis
# Find all words, especially tokens with numbers, strange punctuation, teencode, dialect
token_counts = Counter()
bigram_counts = Counter()
trigram_counts = Counter()

# Common standard stop words in Vietnamese to filter out noise
STD_WORDS = set("""
và có là của cho trong một các những để với này khi đó mà người từ tại như ra vào được nói về
nhiều ngày tháng năm cửa hàng tiệm quán bao nhiêu mấy gì thế nào sao ở đâu ai tổng cộng
hóa đơn chi tiết sản phẩm khách hàng nhân viên tiền doanh thu số lượng đơn hàng
""".split())

for r in records:
    q = r['question'].strip()
    # clean punctuation except slash in dates
    words = re.findall(r'[a-zà-ỹ0-9_/]+', q.lower())
    for w in words:
        token_counts[w] += 1
    for i in range(len(words)-1):
        bigram_counts[f"{words[i]} {words[i+1]}"] += 1
    for i in range(len(words)-2):
        trigram_counts[f"{words[i]} {words[i+1]} {words[i+2]}"] += 1

# 2. Pattern & Intent Categorization
intents = defaultdict(list)
difficulty_tags = defaultdict(list)

for r in records:
    q = r['question']
    q_low = q.lower()
    qid = r['id']
    bid = r['business_id']

    # Intent tagging
    if any(k in q_low for k in ["bán chạy", "ban chay", "bán nhiều nhất", "ban nhieu nhat", "top"]):
        intents["rank_best_seller"].append((qid, q))
    elif any(k in q_low for k in ["nợ", "cong no", "công nợ", "thiếu", "dư nợ", "ghi nợ", "trả nợ"]):
        intents["debt"].append((qid, q))
    elif any(k in q_low for k in ["tăng hay giảm", "tang hay giam", "thay đổi bao nhiêu", "so với", "so cung ky", "chênh"]):
        intents["compare_ratio"].append((qid, q))
    elif any(k in q_low for k in ["tỉ lệ", "ti le", "phần trăm", "phan tram", "%", "chiếm"]):
        intents["percentage"].append((qid, q))
    elif any(k in q_low for k in ["bình quân", "binh quan", "trung bình", "trung binh"]):
        intents["average"].append((qid, q))
    elif any(k in q_low for k in ["ngày nào", "ngay nao", "hôm nào", "thời điểm nào"]):
        intents["peak_or_date"].append((qid, q))
    elif any(k in q_low for k in ["doanh thu", "dthu", "tiền", "thu về", "bán được"]):
        intents["revenue"].append((qid, q))
    elif any(k in q_low for k in ["bao nhiêu đơn", "mấy đơn", "số đơn", "order", "bill"]):
        intents["order_count"].append((qid, q))
    elif any(k in q_low for k in ["tồn kho", "hết hàng", "gần hết hạn", "hạn dùng", "lô"]):
        intents["inventory"].append((qid, q))
    elif any(k in q_low for k in ["lãi gộp", "lợi nhuận", "gross profit"]):
        intents["profit"].append((qid, q))
    else:
        intents["other"].append((qid, q))

    # Difficulty tagging
    # Tag 1: Teencode / Dialect / Extreme Slang
    if re.search(r"\b(cko|wán|mik|dzạ|kác|kó|nhìu|nhứt|zô|trog|ktra|jum|jùm|rứa|mô|mần|ni|tê|z|hok|hem|khum|bít|hén|hen)\b", q_low):
        difficulty_tags["slang_teencode"].append((qid, q))

    # Tag 2: Relative time anchors (hôm nay, hôm qua, tuần trước, quý này...)
    if re.search(r"\b(hôm nay|hnay|hôm qua|hqua|hôm ni|bữa ni|bữa qua|tuần trước|tuan roi|tháng này|tháng trước|từ đầu năm|từ đầu tháng)\b", q_low):
        difficulty_tags["relative_time"].append((qid, q))

    # Tag 3: Multi-condition filters (shift morning/afternoon, specific product, status, channel...)
    filter_count = 0
    if any(k in q_low for k in ["ca sáng", "ca chiều", "sáng", "chiều"]): filter_count += 1
    if any(k in q_low for k in ["chuyển khoản", "tiền mặt", "ck", "tm", "cod"]): filter_count += 1
    if any(k in q_low for k in ["kê đơn", "không kê đơn", "hủy", "hoàn"]): filter_count += 1
    if any(k in q_low for k in ["điện thoại", "trực tiếp", "online", "giao hàng"]): filter_count += 1
    if filter_count >= 2:
        difficulty_tags["multi_condition_filters"].append((qid, q))

    # Tag 4: Negative / Unanswerable queries (hỏi người khen, hỏi việc không ghi nhận...)
    if any(k in q_low for k in ["khen", "chê", "thích nhất", "hài lòng", "đánh giá", "lý do"]):
        difficulty_tags["potential_unanswerable"].append((qid, q))

    # Tag 5: Unit conversion / Multiple units (thùng vs chai, vỉ vs viên, kg vs gói)
    if any(k in q_low for k in ["thùng", "hộp", "vỉ", "viên", "kg", "gói", "lon", "ly", "cái", "chai"]):
        difficulty_tags["unit_conversion"].append((qid, q))

print("\n=== INTENT DISTRIBUTION ===")
for k, v in sorted(intents.items(), key=lambda x: len(x[1]), reverse=True):
    print(f"  {k:20s}: {len(v):4d} questions ({len(v)/len(records)*100:.1f}%)")

print("\n=== DIFFICULTY & TRAP TAGS ===")
for k, v in sorted(difficulty_tags.items(), key=lambda x: len(x[1]), reverse=True):
    print(f"  {k:25s}: {len(v):4d} questions ({len(v)/len(records)*100:.1f}%)")

print("\n=== SAMPLE INTENTS & TRICKY QUESTIONS ===")
for tag in ["slang_teencode", "relative_time", "multi_condition_filters", "potential_unanswerable", "unit_conversion"]:
    print(f"\n--- Tag: {tag} (showing 3 samples) ---")
    for qid, q in difficulty_tags[tag][:3]:
        print(f"  [{qid}] {q}")

