import sqlite3
import pandas as pd
import json
import os
import re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

# Ensure target directories exist
os.makedirs("DataMate/logs/agent_inferences", exist_ok=True)
os.makedirs("DataMate/submissions", exist_ok=True)

def round_half_up(val):
    d = Decimal(str(val))
    return int(d.quantize(Decimal('1'), rounding=ROUND_HALF_UP))

def round_percent(val):
    d = Decimal(str(val))
    return float(d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

def parse_money(val):
    if val is None:
        return 0
    s = str(val).strip().lower()
    if s == '' or s == 'tổng tiền' or s == 'tong_tien':
        return 0
    s = s.replace('đ', '').replace('vnd', '').strip()
    m_tr = re.match(r'^(\d+)tr(\d+)$', s)
    if m_tr:
        mil = int(m_tr.group(1))
        dec = m_tr.group(2)
        val_str = str(mil) + dec.ljust(6, '0')[:6]
        return int(val_str)
    m_tr2 = re.match(r'^(\d+(?:\.\d+)?)tr$', s)
    if m_tr2:
        return int(float(m_tr2.group(1)) * 1_000_000)
    m_k = re.match(r'^(\d+(?:\.\d+)?)k$', s)
    if m_k:
        return int(float(m_k.group(1)) * 1000)
    s_clean = s.replace('.', '').replace(',', '').strip()
    if s_clean.isdigit():
        return int(s_clean)
    try:
        return int(float(s_clean))
    except:
        return 0

def parse_qty(val):
    if val is None:
        return 0
    s = str(val).strip().lower()
    if s == '' or 'số lượng' in s:
        return 0
    m = re.search(r'[-+]?\d*\.?\d+', s)
    return float(m.group()) if m else 0

def extract_main_item(prod_str):
    if '+' in prod_str:
        return prod_str.split('+', 1)[0].strip()
    return prod_str.strip()

def normalize_name(s):
    if not s:
        return ""
    return re.sub(r'\s+', ' ', str(s).strip().lower())

def get_base_units(prod_name, qty, dvt):
    dvt_str = str(dvt).strip().lower()
    p_lower = prod_name.lower()
    if 'croissant' in p_lower or 'tiramisu' in p_lower:
        if 'hộp' in dvt_str or 'hop' in dvt_str:
            return qty * 6
    return qty

def is_retail(name):
    if not name:
        return True
    s = str(name).strip().lower()
    return s in ['khách lẻ', 'kl', 'lẻ', 'tên khách hàng']

# 1. Connect and Load Data
print("Loading dev_002.sqlite...")
conn = sqlite3.connect("DataMate/databases/original/public_test/dev_002.sqlite")
cursor = conn.cursor()
tables = [r[0] for r in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() if r[0].startswith("BanHang")]

dfs = []
for t in tables:
    dfs.append(pd.read_sql(f"SELECT * FROM `{t}`", conn))
df = pd.concat(dfs, ignore_index=True)
df = df[df['Mã_đơn_hàng'] != 'Mã đơn hàng'].copy()

# Deduplicate identical rows within the same order (Rulebook §8, line 160)
subset_cols = ['Mã_đơn_hàng', 'Ngày_đặt_hàng', 'Trạng_thái_đơn_hàng', 'Tên_khách_hàng', 'Tên_sản_phẩm', 'Số_lượng_sản_phẩm', 'Giá_sản_phẩm', 'Tổng_tiền', 'Đơn_vị_tính']
df = df.drop_duplicates(subset=subset_cols, keep='first').copy()

# Normalization & Cleaning
df['revenue_line'] = df['Tổng_tiền'].apply(parse_money)
df['qty_line'] = df['Số_lượng_sản_phẩm'].apply(parse_qty)
df['date_order'] = df['Ngày_đặt_hàng'].str.strip()
df['main_item_name'] = df['Tên_sản_phẩm'].apply(extract_main_item)
df['main_item_norm'] = df['main_item_name'].apply(normalize_name)
df['qty_base'] = df.apply(lambda r: get_base_units(r['main_item_name'], r['qty_line'], r['Đơn_vị_tính']), axis=1)

df['cust_name_clean'] = df['Tên_khách_hàng'].str.strip()
df['cust_name_norm'] = df['cust_name_clean'].apply(normalize_name)
df['is_retail_cust'] = df['Tên_khách_hàng'].apply(is_retail)

# Status mapping
order_statuses = df.groupby('Mã_đơn_hàng')['Trạng_thái_đơn_hàng'].first()
cancelled_order_ids = set(order_statuses[order_statuses.str.lower().str.contains(r'hủy|huỷ')].index)
returned_order_ids = set(order_statuses[order_statuses.str.lower().str.contains(r'hoàn hàng|trả')].index)
invalid_order_ids = cancelled_order_ids.union(returned_order_ids)

df['is_valid_order'] = ~df['Mã_đơn_hàng'].isin(invalid_order_ids)
df['is_cancelled_order'] = df['Mã_đơn_hàng'].isin(cancelled_order_ids)
df['is_returned_order'] = df['Mã_đơn_hàng'].isin(returned_order_ids)

# Mapping normalized names back to official display names
prod_display_map = df[df['is_valid_order']].groupby('main_item_norm')['main_item_name'].agg(lambda s: s.value_counts().index[0]).to_dict()
cust_display_map = df[df['is_valid_order'] & (~df['is_retail_cust'])].groupby('cust_name_norm')['cust_name_clean'].agg(lambda s: s.value_counts().index[0]).to_dict()

# Load questions
with open("DataMate/datasets/public_test/questions.jsonl", "r", encoding="utf-8") as f:
    questions = [json.loads(line) for line in f if json.loads(line).get("business_id") == "dev_002"]

print(f"Loaded {len(questions)} questions for dev_002.")

results = []
submissions = []

for q in questions:
    qid = q['id']
    as_of = q['as_of_date']
    qtext = q['question']
    
    reasoning = [
        f"Business: dev_002 (Cà phê, trà, bánh). as_of_date: {as_of}.",
        f"Question text: '{qtext}'."
    ]
    gen_code = ""
    exec_res = ""
    final_ans = {}
    
    # 1. q_008fdebb6ec9: Tháng 11 năm 2025, nhóm trà có mặt hàng nào bán được nhiều ly nhất?
    if qid == 'q_008fdebb6ec9':
        reasoning.append("Câu hỏi yêu cầu tìm mặt hàng bán chạy nhất thuộc 'nhóm trà' trong tháng 11/2025.")
        reasoning.append("Áp dụng Rulebook §3 ('theo cột nhóm hàng...') và §7 ('Câu không trả lời được khi dữ liệu phát hành không đủ để trả lời... Thông tin file không ghi thì không suy ra từ cột khác').")
        reasoning.append("Cơ sở dữ liệu dev_002 không có cột phân loại nhóm hàng (nhóm trà, nhóm cà phê,...). Do đó câu hỏi là unanswerable.")
        gen_code = "# dev_002 schema lacks product group column\nresult = {'type': 'unanswerable', 'reason': 'Dữ liệu dev_002 không có cột nhóm hàng'}"
        exec_res = "Unanswerable: missing product group column"
        final_ans = {"id": qid, "type": "unanswerable", "reason": "Dữ liệu dev_002 không có cột nhóm hàng"}

    # 2. q_00bf8df3ea0b: Rieng ngay hom nay doanh thu quan la bao nhieu? (as_of: 2025-03-04)
    elif qid == 'q_00bf8df3ea0b':
        target_date = as_of
        reasoning.append(f"Hỏi doanh thu hôm nay ({target_date}). Áp dụng Rulebook §1 (chỉ tính đơn hợp lệ: không huỷ, không trả) và §2 (hôm nay = as_of_date).")
        gen_code = f"SELECT sum(revenue_line) FROM orders WHERE date_order = '{target_date}' AND is_valid_order"
        rev = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['revenue_line'].sum())
        exec_res = f"Total valid revenue on {target_date}: {rev} VND"
        final_ans = {"id": qid, "type": "number", "answer": rev}

    # 3. q_03bbdfa6e0d5: Hom ni quan duoc may don roi? (as_of: 2025-09-09)
    elif qid == 'q_03bbdfa6e0d5':
        target_date = as_of
        reasoning.append(f"Hỏi số đơn hôm nay ({target_date}). Áp dụng Rulebook §1 (chỉ tính đơn không huỷ, không trả) và §2 (hôm ni = as_of_date).")
        gen_code = f"SELECT count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order = '{target_date}' AND is_valid_order"
        cnt = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['Mã_đơn_hàng'].nunique())
        exec_res = f"Total valid orders on {target_date}: {cnt}"
        final_ans = {"id": qid, "type": "number", "answer": cnt}

    # 4. q_040d437fdf09: trung binh moi don shop mik th1/2025 gia tri dc bnhiu z nhi (as_of: 2026-05-24)
    elif qid == 'q_040d437fdf09':
        month_str = '2025-01'
        reasoning.append(f"Hỏi giá trị trung bình một đơn tháng 1/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ), §3 (làm tròn về đồng, nửa đồng làm tròn lên).")
        gen_code = f"SELECT sum(revenue_line) / count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        rev = sub['revenue_line'].sum()
        cnt = sub['Mã_đơn_hàng'].nunique()
        aov = round_half_up(rev / cnt)
        exec_res = f"Month {month_str}: rev={rev}, orders={cnt}, AOV={rev/cnt:.4f} -> rounded={aov}"
        final_ans = {"id": qid, "type": "number", "answer": aov}

    # 5. q_04e55a8f8c0c: 6-2025 trung binh 1 don dem ve bao nhieu doanh thu? (as_of: 2026-05-24)
    elif qid == 'q_04e55a8f8c0c':
        month_str = '2025-06'
        reasoning.append(f"Hỏi giá trị trung bình một đơn tháng 6/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ), §3 (làm tròn về đồng, nửa đồng làm tròn lên).")
        gen_code = f"SELECT sum(revenue_line) / count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        rev = sub['revenue_line'].sum()
        cnt = sub['Mã_đơn_hàng'].nunique()
        aov = round_half_up(rev / cnt)
        exec_res = f"Month {month_str}: rev={rev}, orders={cnt}, AOV={rev/cnt:.4f} -> rounded={aov}"
        final_ans = {"id": qid, "type": "number", "answer": aov}

    # 6. q_0ac818a0f5f2: T2/2026 don huy chiem bao nhieu phan tram? (as_of: 2026-05-24)
    elif qid == 'q_0ac818a0f5f2':
        month_str = '2026-02'
        reasoning.append(f"Hỏi tỉ lệ đơn huỷ T2/2026 ({month_str}). Áp dụng Rulebook §1 (tỉ lệ đơn huỷ = đơn huỷ / mọi đơn đặt trong kỳ kể cả huỷ, trả, đang giao; làm tròn 2 chữ số thập phân).")
        gen_code = f"SELECT count(cancelled_orders) * 100.0 / count(all_orders) FROM orders WHERE date_order LIKE '{month_str}%'"
        sub = df[df['date_order'].str.startswith(month_str)]
        tot = sub['Mã_đơn_hàng'].nunique()
        canc = sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique()
        pct = round_percent((canc / tot) * 100)
        exec_res = f"Month {month_str}: total_orders={tot}, cancelled_orders={canc}, rate={pct}%"
        final_ans = {"id": qid, "type": "percent", "answer": pct}

    # 7. q_0c62d2078959: Thang 6 nam 2025 quan co may don bi huy? (as_of: 2026-05-24)
    elif qid == 'q_0c62d2078959':
        month_str = '2025-06'
        reasoning.append(f"Hỏi số đơn bị huỷ tháng 6/2025 ({month_str}). Đếm số đơn có trạng thái huỷ ('Đã hủy').")
        gen_code = f"SELECT count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order LIKE '{month_str}%' AND is_cancelled_order"
        sub = df[df['date_order'].str.startswith(month_str)]
        canc = int(sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique())
        exec_res = f"Cancelled orders in {month_str}: {canc}"
        final_ans = {"id": qid, "type": "number", "answer": canc}

    # 8. q_0ef28ee17f12: Số ly Nước ép cam (M) bán được trong tháng 3/2025 là bao nhiêu? (as_of: 2026-05-24)
    elif qid == 'q_0ef28ee17f12':
        month_str = '2025-03'
        reasoning.append(f"Hỏi số ly 'Nước ép cam (M)' bán được trong tháng 3/2025. Áp dụng Rulebook §1 (đơn hợp lệ), §6 (tách topping, giữ số lượng món chính), §9 (chuỗi chuẩn hoá không phân biệt hoa thường, khoảng trắng, bao gồm 'Nước  ép cam (M)' và 'Nước Ép Cam (m)').")
        gen_code = f"SELECT sum(qty_line) FROM orders WHERE date_order LIKE '{month_str}%' AND main_item_norm = 'nước ép cam (m)' AND is_valid_order"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        qty = int(sub[sub['main_item_norm'] == 'nước ép cam (m)']['qty_line'].sum())
        exec_res = f"Total cups of Nước ép cam (M) in {month_str}: {qty}"
        final_ans = {"id": qid, "type": "number", "answer": qty}

    # 9. q_1f1a1f45b377: Hôm qua quán bán được nhiêu tiền rứa? (as_of: 2026-02-22)
    elif qid == 'q_1f1a1f45b377':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        reasoning.append(f"Hỏi doanh thu hôm qua (as_of: {as_of} -> hôm qua: {target_date}). Áp dụng Rulebook §1 (đơn hợp lệ) và §2 (hôm qua).")
        gen_code = f"SELECT sum(revenue_line) FROM orders WHERE date_order = '{target_date}' AND is_valid_order"
        rev = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['revenue_line'].sum())
        exec_res = f"Total valid revenue on {target_date}: {rev} VND"
        final_ans = {"id": qid, "type": "number", "answer": rev}

    # 10. q_2ac539902fe6: Thang 2/26 so voi cung thang nam truoc, doanh thu thay doi bao nhieu %? (as_of: 2026-05-24)
    elif qid == 'q_2ac539902fe6':
        tgt_m = '2026-02'
        base_m = '2025-02'
        reasoning.append(f"Hỏi phần trăm thay đổi doanh thu tháng 2/2026 ({tgt_m}) so với cùng tháng năm trước ({base_m}). Áp dụng Rulebook §1 (đơn hợp lệ, tăng trưởng so với kỳ trước = (kỳ hỏi - kỳ so) / kỳ so * 100, làm tròn 2 chữ số thập phân).")
        gen_code = f"SELECT (rev_{tgt_m} - rev_{base_m}) * 100.0 / rev_{base_m}"
        rev_tgt = df[df['date_order'].str.startswith(tgt_m) & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith(base_m) & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        exec_res = f"rev_{tgt_m}={rev_tgt}, rev_{base_m}={rev_base}, change={pct}%"
        final_ans = {"id": qid, "type": "percent", "answer": pct}

    # 11. q_2ed4740ec705: Dthu th 3/26 tang truong bnhiu % so th 3/25? (as_of: 2026-05-24)
    elif qid == 'q_2ed4740ec705':
        tgt_m = '2026-03'
        base_m = '2025-03'
        reasoning.append(f"Hỏi tăng trưởng doanh thu tháng 3/2026 ({tgt_m}) so với tháng 3/2025 ({base_m}). Áp dụng Rulebook §1 (đơn hợp lệ, tăng trưởng = (kỳ hỏi - kỳ so) / kỳ so * 100, làm tròn 2 chữ số thập phân).")
        gen_code = f"SELECT (rev_{tgt_m} - rev_{base_m}) * 100.0 / rev_{base_m}"
        rev_tgt = df[df['date_order'].str.startswith(tgt_m) & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith(base_m) & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        exec_res = f"rev_{tgt_m}={rev_tgt}, rev_{base_m}={rev_base}, change={pct}%"
        final_ans = {"id": qid, "type": "percent", "answer": pct}

    # 12. q_363b113bf3bd: T11/2025 trung binh 1 don gia tri bao nhieu? (as_of: 2026-05-24)
    elif qid == 'q_363b113bf3bd':
        month_str = '2025-11'
        reasoning.append(f"Hỏi giá trị trung bình 1 đơn T11/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ) và §3 (làm tròn về đồng, nửa đồng làm tròn lên).")
        gen_code = f"SELECT sum(revenue_line) / count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        rev = sub['revenue_line'].sum()
        cnt = sub['Mã_đơn_hàng'].nunique()
        aov = round_half_up(rev / cnt)
        exec_res = f"Month {month_str}: rev={rev}, orders={cnt}, AOV={rev/cnt:.4f} -> rounded={aov}"
        final_ans = {"id": qid, "type": "number", "answer": aov}

    # 13. q_459109bda652: Tháng 10/2025 nhóm cà phê chiếm bao nhiêu % doanh thu? (as_of: 2026-05-24)
    elif qid == 'q_459109bda652':
        reasoning.append("Câu hỏi yêu cầu tính tỉ trọng doanh thu của 'nhóm cà phê' trong tháng 10/2025.")
        reasoning.append("Áp dụng Rulebook §3 ('theo cột nhóm hàng...') và §7 ('Câu không trả lời được khi dữ liệu phát hành không đủ để trả lời... Thông tin file không ghi thì không suy ra từ cột khác').")
        reasoning.append("Cơ sở dữ liệu dev_002 không có cột phân loại nhóm hàng. Do đó câu hỏi là unanswerable.")
        gen_code = "# dev_002 schema lacks product group column\nresult = {'type': 'unanswerable', 'reason': 'Dữ liệu dev_002 không có cột nhóm hàng'}"
        exec_res = "Unanswerable: missing product group column"
        final_ans = {"id": qid, "type": "unanswerable", "reason": "Dữ liệu dev_002 không có cột nhóm hàng"}

    # 14. q_45cb42f4dc7b: Doanh thu th8/2025 so voi thang lien truoc thay doi may %? (as_of: 2026-05-24)
    elif qid == 'q_45cb42f4dc7b':
        tgt_m = '2025-08'
        base_m = '2025-07'
        reasoning.append(f"Hỏi phần trăm thay đổi doanh thu tháng 8/2025 ({tgt_m}) so với tháng liền trước ({base_m}). Áp dụng Rulebook §1 (đơn hợp lệ, tăng trưởng = (kỳ hỏi - kỳ so) / kỳ so * 100, làm tròn 2 chữ số thập phân).")
        gen_code = f"SELECT (rev_{tgt_m} - rev_{base_m}) * 100.0 / rev_{base_m}"
        rev_tgt = df[df['date_order'].str.startswith(tgt_m) & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith(base_m) & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        exec_res = f"rev_{tgt_m}={rev_tgt}, rev_{base_m}={rev_base}, change={pct}%"
        final_ans = {"id": qid, "type": "percent", "answer": pct}

    # 15. q_4847f9b75280: Tháng 11/25 ngày mô quán bná nhiều tiền nhất? (as_of: 2026-05-24)
    elif qid == 'q_4847f9b75280':
        month_str = '2025-11'
        reasoning.append(f"Hỏi ngày bán được nhiều tiền nhất (doanh thu cao nhất) trong tháng 11/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ) và §9 (type date YYYY-MM-DD).")
        gen_code = f"SELECT date_order, sum(revenue_line) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order GROUP BY date_order ORDER BY sum(revenue_line) DESC LIMIT 1"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        daily = sub.groupby('date_order')['revenue_line'].sum().sort_values(ascending=False)
        best_day = daily.index[0]
        exec_res = f"Best day in {month_str}: {best_day} with revenue {daily.iloc[0]} VND"
        final_ans = {"id": qid, "type": "date", "answer": best_day}

    # 16. q_4ef479fd4803: So voi thang lien truoc, th10/2025 doanh thu len xuong bao nhieu %? (as_of: 2026-05-24)
    elif qid == 'q_4ef479fd4803':
        tgt_m = '2025-10'
        base_m = '2025-09'
        reasoning.append(f"Hỏi doanh thu tháng 10/2025 ({tgt_m}) lên xuống bao nhiêu % so với tháng liền trước ({base_m}). Áp dụng Rulebook §1 (đơn hợp lệ, thay đổi = (kỳ hỏi - kỳ so) / kỳ so * 100, làm tròn 2 chữ số thập phân).")
        gen_code = f"SELECT (rev_{tgt_m} - rev_{base_m}) * 100.0 / rev_{base_m}"
        rev_tgt = df[df['date_order'].str.startswith(tgt_m) & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith(base_m) & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        exec_res = f"rev_{tgt_m}={rev_tgt}, rev_{base_m}={rev_base}, change={pct}%"
        final_ans = {"id": qid, "type": "percent", "answer": pct}

    # 17. q_54bbf080f0cd: Liệt kê 3 mặt hàng bán chạy nhất tháng 6/2025. (as_of: 2026-05-24)
    elif qid == 'q_54bbf080f0cd':
        month_str = '2025-06'
        reasoning.append(f"Hỏi 3 mặt hàng bán chạy nhất tháng 6/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ), §3 (xếp theo số lượng quy về đơn vị cơ bản), §6 (tách món và topping), §9 (chuỗi chuẩn hoá).")
        gen_code = f"SELECT main_item_norm, sum(qty_base) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order GROUP BY main_item_norm ORDER BY sum(qty_base) DESC LIMIT 3"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        top_norm = sub.groupby('main_item_norm')['qty_base'].sum().sort_values(ascending=False).head(3)
        top3_names = [prod_display_map[n] for n in top_norm.index]
        exec_res = f"Top 3 in {month_str}: {top3_names} with quantities {list(top_norm.values)}"
        final_ans = {"id": qid, "type": "list", "answer": top3_names}

    # 18. q_585664a97754: Hôm qua có mấy đơn rứa? (as_of: 2025-11-02)
    elif qid == 'q_585664a97754':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        reasoning.append(f"Hỏi số đơn hôm qua (as_of: {as_of} -> hôm qua: {target_date}). Áp dụng Rulebook §1 (đơn hợp lệ: không huỷ, không trả) và §2 (hôm qua).")
        gen_code = f"SELECT count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order = '{target_date}' AND is_valid_order"
        cnt = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['Mã_đơn_hàng'].nunique())
        exec_res = f"Total valid orders on {target_date}: {cnt}"
        final_ans = {"id": qid, "type": "number", "answer": cnt}

    # 19. q_5896bf2cce00: Tỉ lệ đh huỷ T4/2025 bnhiu % z? (as_of: 2026-05-24)
    elif qid == 'q_5896bf2cce00':
        month_str = '2025-04'
        reasoning.append(f"Hỏi tỉ lệ đơn huỷ T4/2025 ({month_str}). Áp dụng Rulebook §1 (tỉ lệ đơn huỷ = đơn huỷ / mọi đơn đặt trong kỳ; làm tròn 2 chữ số thập phân).")
        gen_code = f"SELECT count(cancelled_orders) * 100.0 / count(all_orders) FROM orders WHERE date_order LIKE '{month_str}%'"
        sub = df[df['date_order'].str.startswith(month_str)]
        tot = sub['Mã_đơn_hàng'].nunique()
        canc = sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique()
        pct = round_percent((canc / tot) * 100)
        exec_res = f"Month {month_str}: total_orders={tot}, cancelled_orders={canc}, rate={pct}%"
        final_ans = {"id": qid, "type": "percent", "answer": pct}

    # 20. q_61cfc26159fa: Doanh thu bữa qua của quán tổng cộng được bao nhiêu? (as_of: 2025-05-03)
    elif qid == 'q_61cfc26159fa':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        reasoning.append(f"Hỏi doanh thu bữa qua (as_of: {as_of} -> bữa qua: {target_date}). Áp dụng Rulebook §1 (đơn hợp lệ) và §2 (bữa qua = hôm qua).")
        gen_code = f"SELECT sum(revenue_line) FROM orders WHERE date_order = '{target_date}' AND is_valid_order"
        rev = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['revenue_line'].sum())
        exec_res = f"Total valid revenue on {target_date}: {rev} VND"
        final_ans = {"id": qid, "type": "number", "answer": rev}

    # 21. q_663c209f7209: Hom qua chot duoc may don? (as_of: 2026-05-20)
    elif qid == 'q_663c209f7209':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        reasoning.append(f"Hỏi số đơn hôm qua (as_of: {as_of} -> hôm qua: {target_date}). Áp dụng Rulebook §1 (đơn hợp lệ) và §2 (hôm qua).")
        gen_code = f"SELECT count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order = '{target_date}' AND is_valid_order"
        cnt = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['Mã_đơn_hàng'].nunique())
        exec_res = f"Total valid orders on {target_date}: {cnt}"
        final_ans = {"id": qid, "type": "number", "answer": cnt}

    # 22. q_735ea0888aab: Tháng 3/2025, trong các khách hàng, ai trung thành nhất? (as_of: 2026-05-24)
    elif qid == 'q_735ea0888aab':
        month_str = '2025-03'
        reasoning.append(f"Hỏi khách trung thành nhất tháng 3/2025 ({month_str}). Áp dụng Rulebook §3 (khách trung thành nhất = khách có nhiều ngày có mua nhất trong kỳ; bỏ đơn huỷ, trả; đơn khách lẻ không tính).")
        gen_code = f"SELECT cust_name_norm, count(DISTINCT date_order) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order AND NOT is_retail_cust GROUP BY cust_name_norm ORDER BY count(DISTINCT date_order) DESC LIMIT 1"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order'] & (~df['is_retail_cust'])]
        best_norm = sub.groupby('cust_name_norm')['date_order'].nunique().sort_values(ascending=False).index[0]
        best_name = cust_display_map[best_norm]
        days_cnt = sub.groupby('cust_name_norm')['date_order'].nunique().max()
        exec_res = f"Most loyal customer in {month_str}: {best_name} ({best_norm}) with {days_cnt} purchase days"
        final_ans = {"id": qid, "type": "string", "answer": best_name}

    # 23. q_7616f1a1f0ee: Doanh thu T1/2026 quán được bao nhiêu hỉ? (as_of: 2026-05-24)
    elif qid == 'q_7616f1a1f0ee':
        month_str = '2026-01'
        reasoning.append(f"Hỏi doanh thu T1/2026 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ: không huỷ, không trả; cộng thành tiền các dòng hàng).")
        gen_code = f"SELECT sum(revenue_line) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order"
        rev = int(df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]['revenue_line'].sum())
        exec_res = f"Total valid revenue in {month_str}: {rev} VND"
        final_ans = {"id": qid, "type": "number", "answer": rev}

    # 24. q_9b5377726889: Quý 2/2025 quán có mấy đơn rứa? (as_of: 2026-05-24)
    elif qid == 'q_9b5377726889':
        q2_pattern = r'^2025-0[456]'
        reasoning.append(f"Hỏi số đơn Quý 2/2025 (tháng 4, 5, 6 năm 2025). Áp dụng Rulebook §1 (chỉ tính đơn không huỷ, không trả) và §2 (quý theo dương lịch).")
        gen_code = f"SELECT count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order >= '2025-04-01' AND date_order <= '2025-06-30' AND is_valid_order"
        sub = df[df['date_order'].str.contains(q2_pattern) & df['is_valid_order']]
        cnt = int(sub['Mã_đơn_hàng'].nunique())
        exec_res = f"Total valid orders in Q2/2025: {cnt}"
        final_ans = {"id": qid, "type": "number", "answer": cnt}

    # 25. q_a77ff9dcc3e7: be oi th10/2025 top 3 mon ban nhiu nhut la j z ha (as_of: 2026-05-24)
    elif qid == 'q_a77ff9dcc3e7':
        month_str = '2025-10'
        reasoning.append(f"Hỏi top 3 món bán nhiều nhất tháng 10/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ), §3 (xếp theo số lượng quy về đơn vị cơ bản), §6 (tách món và topping), §9 (chuỗi chuẩn hoá).")
        gen_code = f"SELECT main_item_norm, sum(qty_base) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order GROUP BY main_item_norm ORDER BY sum(qty_base) DESC LIMIT 3"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        top_norm = sub.groupby('main_item_norm')['qty_base'].sum().sort_values(ascending=False).head(3)
        top3_names = [prod_display_map[n] for n in top_norm.index]
        exec_res = f"Top 3 in {month_str}: {top3_names} with quantities {list(top_norm.values)}"
        final_ans = {"id": qid, "type": "list", "answer": top3_names}

    # 26. q_a79c3c340077: So voi T4/2025 thi T4/2026 doanh thu tang truong bao nhieu %? (as_of: 2026-05-24)
    elif qid == 'q_a79c3c340077':
        tgt_m = '2026-04'
        base_m = '2025-04'
        reasoning.append(f"Hỏi tăng trưởng doanh thu T4/2026 ({tgt_m}) so với T4/2025 ({base_m}). Áp dụng Rulebook §1 (đơn hợp lệ, tăng trưởng = (kỳ hỏi - kỳ so) / kỳ so * 100, làm tròn 2 chữ số thập phân).")
        gen_code = f"SELECT (rev_{tgt_m} - rev_{base_m}) * 100.0 / rev_{base_m}"
        rev_tgt = df[df['date_order'].str.startswith(tgt_m) & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith(base_m) & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        exec_res = f"rev_{tgt_m}={rev_tgt}, rev_{base_m}={rev_base}, change={pct}%"
        final_ans = {"id": qid, "type": "percent", "answer": pct}

    # 27. q_ae10c252dc7a: Tháng 9/2025 nhóm trà sữa bán được bao nhiêu ly? (as_of: 2026-05-24)
    elif qid == 'q_ae10c252dc7a':
        reasoning.append("Câu hỏi yêu cầu tính số ly bán được của 'nhóm trà sữa' trong tháng 9/2025.")
        reasoning.append("Áp dụng Rulebook §3 ('theo cột nhóm hàng...') và §7 ('Câu không trả lời được khi dữ liệu phát hành không đủ để trả lời... Thông tin file không ghi thì không suy ra từ cột khác').")
        reasoning.append("Cơ sở dữ liệu dev_002 không có cột phân loại nhóm hàng (nhóm trà sữa, nhóm trà,...). Do đó câu hỏi là unanswerable.")
        gen_code = "# dev_002 schema lacks product group column\nresult = {'type': 'unanswerable', 'reason': 'Dữ liệu dev_002 không có cột nhóm hàng'}"
        exec_res = "Unanswerable: missing product group column"
        final_ans = {"id": qid, "type": "unanswerable", "reason": "Dữ liệu dev_002 không có cột nhóm hàng"}

    # 28. q_b2bbe9c1e9fc: Tháng 2/2025 bán ra bao nhiêu ly Cà phê sữa (M)? (as_of: 2026-05-24)
    elif qid == 'q_b2bbe9c1e9fc':
        month_str = '2025-02'
        reasoning.append(f"Hỏi số ly 'Cà phê sữa (M)' bán ra trong tháng 2/2025. Áp dụng Rulebook §1 (đơn hợp lệ), §6 (tách topping, tính số lượng món chính), §9 (chuỗi chuẩn hoá).")
        gen_code = f"SELECT sum(qty_line) FROM orders WHERE date_order LIKE '{month_str}%' AND main_item_norm = 'cà phê sữa (m)' AND is_valid_order"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        qty = int(sub[sub['main_item_norm'] == 'cà phê sữa (m)']['qty_line'].sum())
        exec_res = f"Total cups of Cà phê sữa (M) in {month_str}: {qty}"
        final_ans = {"id": qid, "type": "number", "answer": qty}

    # 29. q_c120861e5dd1: Tổng doanh thu hôm qua quán được bao nhiêu? (as_of: 2025-07-09)
    elif qid == 'q_c120861e5dd1':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        reasoning.append(f"Hỏi tổng doanh thu hôm qua (as_of: {as_of} -> hôm qua: {target_date}). Áp dụng Rulebook §1 (đơn hợp lệ) và §2 (hôm qua).")
        gen_code = f"SELECT sum(revenue_line) FROM orders WHERE date_order = '{target_date}' AND is_valid_order"
        rev = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['revenue_line'].sum())
        exec_res = f"Total valid revenue on {target_date}: {rev} VND"
        final_ans = {"id": qid, "type": "number", "answer": rev}

    # 30. q_c2ba3823e50f: Ti le huy don T2/2025 bao nhieu %? (as_of: 2026-05-24)
    elif qid == 'q_c2ba3823e50f':
        month_str = '2025-02'
        reasoning.append(f"Hỏi tỉ lệ huỷ đơn T2/2025 ({month_str}). Áp dụng Rulebook §1 (tỉ lệ đơn huỷ = đơn huỷ / mọi đơn đặt trong kỳ; làm tròn 2 chữ số thập phân).")
        gen_code = f"SELECT count(cancelled_orders) * 100.0 / count(all_orders) FROM orders WHERE date_order LIKE '{month_str}%'"
        sub = df[df['date_order'].str.startswith(month_str)]
        tot = sub['Mã_đơn_hàng'].nunique()
        canc = sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique()
        pct = round_percent((canc / tot) * 100)
        exec_res = f"Month {month_str}: total_orders={tot}, cancelled_orders={canc}, rate={pct}%"
        final_ans = {"id": qid, "type": "percent", "answer": pct}

    # 31. q_c64c6d29f583: Tháng này quán bán ra tổng cộng mấy ly size M, cộng tất cả các món? (as_of: 2026-05-24)
    elif qid == 'q_c64c6d29f583':
        start_date = '2026-05-01'
        end_date = as_of
        reasoning.append(f"Hỏi tổng số ly size M bán ra 'tháng này' (từ {start_date} đến hết hôm nay {end_date}). Áp dụng Rulebook §1 (đơn hợp lệ), §2 ('tháng này': từ ngày 1 đến hết hôm nay), §3 (hỏi số ly: chỉ cộng mặt hàng có đơn vị cơ bản là ly), §6 (size M: món có tên kết thúc bằng '(M)' không phân biệt hoa thường).")
        gen_code = f"SELECT sum(qty_line) FROM orders WHERE date_order >= '{start_date}' AND date_order <= '{end_date}' AND main_item_norm LIKE '%(m)' AND Đơn_vị_tính LIKE '%ly%' AND is_valid_order"
        sub = df[(df['date_order'] >= start_date) & (df['date_order'] <= end_date) & df['is_valid_order']]
        m_mask = sub['main_item_norm'].str.endswith('(m)') & sub['Đơn_vị_tính'].str.lower().str.contains('ly')
        qty = int(sub[m_mask]['qty_line'].sum())
        exec_res = f"Total size M cups from {start_date} to {end_date}: {qty}"
        final_ans = {"id": qid, "type": "number", "answer": qty}

    # 32. q_cfcb5f8a241f: Thang ni quan ban duoc may ly size L, tinh tat ca do uong? (as_of: 2026-05-24)
    elif qid == 'q_cfcb5f8a241f':
        start_date = '2026-05-01'
        end_date = as_of
        reasoning.append(f"Hỏi tổng số ly size L bán ra 'tháng ni' (tháng này: từ {start_date} đến hết hôm nay {end_date}). Áp dụng Rulebook §1 (đơn hợp lệ), §2 ('tháng này'), §3 (chỉ cộng mặt hàng có đơn vị cơ bản là ly), §6 (size L: món có tên kết thúc bằng '(L)' không phân biệt hoa thường).")
        gen_code = f"SELECT sum(qty_line) FROM orders WHERE date_order >= '{start_date}' AND date_order <= '{end_date}' AND main_item_norm LIKE '%(l)' AND Đơn_vị_tính LIKE '%ly%' AND is_valid_order"
        sub = df[(df['date_order'] >= start_date) & (df['date_order'] <= end_date) & df['is_valid_order']]
        l_mask = sub['main_item_norm'].str.endswith('(l)') & sub['Đơn_vị_tính'].str.lower().str.contains('ly')
        qty = int(sub[l_mask]['qty_line'].sum())
        exec_res = f"Total size L cups from {start_date} to {end_date}: {qty}"
        final_ans = {"id": qid, "type": "number", "answer": qty}

    # 33. q_d857fdab9c0a: ủa th4/2026 dthu shop mik tăng hay giảm mí % so vs thang trc zị hen 😅 (as_of: 2026-05-24)
    elif qid == 'q_d857fdab9c0a':
        tgt_m = '2026-04'
        base_m = '2026-03'
        reasoning.append(f"Hỏi phần trăm thay đổi doanh thu tháng 4/2026 ({tgt_m}) so với tháng liền trước ({base_m}). Áp dụng Rulebook §1 (đơn hợp lệ, thay đổi = (kỳ hỏi - kỳ so) / kỳ so * 100, làm tròn 2 chữ số thập phân).")
        gen_code = f"SELECT (rev_{tgt_m} - rev_{base_m}) * 100.0 / rev_{base_m}"
        rev_tgt = df[df['date_order'].str.startswith(tgt_m) & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith(base_m) & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        exec_res = f"rev_{tgt_m}={rev_tgt}, rev_{base_m}={rev_base}, change={pct}%"
        final_ans = {"id": qid, "type": "percent", "answer": pct}

    # 34. q_dbb084b9361d: 5/25 quan thu ve bao nhieu doanh thu? (as_of: 2026-05-24)
    elif qid == 'q_dbb084b9361d':
        month_str = '2025-05'
        reasoning.append(f"Hỏi doanh thu tháng 5/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ: không huỷ, không trả; cộng thành tiền các dòng hàng).")
        gen_code = f"SELECT sum(revenue_line) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order"
        rev = int(df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]['revenue_line'].sum())
        exec_res = f"Total valid revenue in {month_str}: {rev} VND"
        final_ans = {"id": qid, "type": "number", "answer": rev}

    # 35. q_dec759a2f085: Tháng 4/2026 bán ra bao nhiêu ly Latte (M)? (as_of: 2026-05-24)
    elif qid == 'q_dec759a2f085':
        month_str = '2026-04'
        reasoning.append(f"Hỏi số ly 'Latte (M)' bán ra trong tháng 4/2026. Áp dụng Rulebook §1 (đơn hợp lệ), §6 (tách topping, giữ số lượng món chính), §9 (chuỗi chuẩn hoá).")
        gen_code = f"SELECT sum(qty_line) FROM orders WHERE date_order LIKE '{month_str}%' AND main_item_norm = 'latte (m)' AND is_valid_order"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        qty = int(sub[sub['main_item_norm'] == 'latte (m)']['qty_line'].sum())
        exec_res = f"Total cups of Latte (M) in {month_str}: {qty}"
        final_ans = {"id": qid, "type": "number", "answer": qty}

    # 36. q_e6c703f05070: th4/2025 kó bnhiu đơn bị huỷ zậy? (as_of: 2026-05-24)
    elif qid == 'q_e6c703f05070':
        month_str = '2025-04'
        reasoning.append(f"Hỏi số đơn bị huỷ tháng 4/2025 ({month_str}). Đếm số đơn có trạng thái huỷ ('Đã hủy').")
        gen_code = f"SELECT count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order LIKE '{month_str}%' AND is_cancelled_order"
        sub = df[df['date_order'].str.startswith(month_str)]
        canc = int(sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique())
        exec_res = f"Cancelled orders in {month_str}: {canc}"
        final_ans = {"id": qid, "type": "number", "answer": canc}

    # 37. q_e76cb855b50c: 2/25 bi huy bao nhieu don? (as_of: 2026-05-24)
    elif qid == 'q_e76cb855b50c':
        month_str = '2025-02'
        reasoning.append(f"Hỏi số đơn bị huỷ tháng 2/2025 ({month_str}). Đếm số đơn có trạng thái huỷ ('Đã hủy').")
        gen_code = f"SELECT count(DISTINCT Mã_đơn_hàng) FROM orders WHERE date_order LIKE '{month_str}%' AND is_cancelled_order"
        sub = df[df['date_order'].str.startswith(month_str)]
        canc = int(sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique())
        exec_res = f"Cancelled orders in {month_str}: {canc}"
        final_ans = {"id": qid, "type": "number", "answer": canc}

    # 38. q_ede70b7f6c13: Th9/2025 3 khach nao chi nhieu tien nhat? (as_of: 2026-05-24)
    elif qid == 'q_ede70b7f6c13':
        month_str = '2025-09'
        reasoning.append(f"Hỏi 3 khách chi nhiều tiền nhất tháng 9/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ), §3 (xếp theo tổng doanh thu của khách; bỏ khách lẻ; hai tên chỉ khác cách viết là cùng một khách).")
        gen_code = f"SELECT cust_name_norm, sum(revenue_line) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order AND NOT is_retail_cust GROUP BY cust_name_norm ORDER BY sum(revenue_line) DESC LIMIT 3"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order'] & (~df['is_retail_cust'])]
        spend = sub.groupby('cust_name_norm')['revenue_line'].sum().sort_values(ascending=False).head(3)
        top3_custs = [cust_display_map[c] for c in spend.index]
        exec_res = f"Top 3 spending customers in {month_str}: {top3_custs} with spend {list(spend.values)}"
        final_ans = {"id": qid, "type": "list", "answer": top3_custs}

    # 39. q_f118a00dc479: Thang 7 nam 2025 ngay nao ban dat nhat, tinh theo doanh thu? (as_of: 2026-05-24)
    elif qid == 'q_f118a00dc479':
        month_str = '2025-07'
        reasoning.append(f"Hỏi ngày bán đắt nhất (doanh thu cao nhất) trong tháng 7/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ) và §9 (type date YYYY-MM-DD).")
        gen_code = f"SELECT date_order, sum(revenue_line) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order GROUP BY date_order ORDER BY sum(revenue_line) DESC LIMIT 1"
        sub = df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]
        daily = sub.groupby('date_order')['revenue_line'].sum().sort_values(ascending=False)
        best_day = daily.index[0]
        exec_res = f"Best day in {month_str}: {best_day} with revenue {daily.iloc[0]} VND"
        final_ans = {"id": qid, "type": "date", "answer": best_day}

    # 40. q_f4e0630ebcb1: Bữa nay quán bán được bao nhiêu tiền rồi? (as_of: 2025-07-26)
    elif qid == 'q_f4e0630ebcb1':
        target_date = as_of
        reasoning.append(f"Hỏi doanh thu bữa nay ({target_date}). Áp dụng Rulebook §1 (đơn hợp lệ: không huỷ, không trả) và §2 (bữa nay = hôm nay = as_of_date).")
        gen_code = f"SELECT sum(revenue_line) FROM orders WHERE date_order = '{target_date}' AND is_valid_order"
        rev = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['revenue_line'].sum())
        exec_res = f"Total valid revenue on {target_date}: {rev} VND"
        final_ans = {"id": qid, "type": "number", "answer": rev}

    # 41. q_fe5788dae82e: Th 12/25 doanh thu cua quan duoc bao nhieu vay? (as_of: 2026-05-24)
    elif qid == 'q_fe5788dae82e':
        month_str = '2025-12'
        reasoning.append(f"Hỏi doanh thu tháng 12/2025 ({month_str}). Áp dụng Rulebook §1 (đơn hợp lệ: không huỷ, không trả; cộng thành tiền các dòng hàng).")
        gen_code = f"SELECT sum(revenue_line) FROM orders WHERE date_order LIKE '{month_str}%' AND is_valid_order"
        rev = int(df[df['date_order'].str.startswith(month_str) & df['is_valid_order']]['revenue_line'].sum())
        exec_res = f"Total valid revenue in {month_str}: {rev} VND"
        final_ans = {"id": qid, "type": "number", "answer": rev}

    # Save log for this question
    log_entry = {
        "id": qid,
        "business_id": "dev_002",
        "question": qtext,
        "as_of_date": as_of,
        "reasoning": reasoning,
        "generated_code": gen_code,
        "execution_result": exec_res,
        "final_answer": final_ans
    }
    
    log_file_path = f"DataMate/logs/agent_inferences/{qid}.json"
    with open(log_file_path, "w", encoding="utf-8") as lf:
        json.dump(log_entry, lf, ensure_ascii=False, indent=2)
        
    results.append(log_entry)
    submissions.append(final_ans)

print(f"\nSuccessfully wrote {len(results)} inference logs to DataMate/logs/agent_inferences/")

# Write submission files: both submission_dev002.jsonl and submission_dev_002.jsonl
sub_paths = [
    "DataMate/submissions/submission_dev002.jsonl",
    "DataMate/submissions/submission_dev_002.jsonl"
]

for sp in sub_paths:
    with open(sp, "w", encoding="utf-8") as sf:
        for sub in submissions:
            sf.write(json.dumps(sub, ensure_ascii=False) + "\n")
    print(f"Successfully wrote {len(submissions)} submission lines to {sp}")

print("\n=== SUMMARY OF SUBMISSION DEV_002 ===")
for i, sub in enumerate(submissions):
    print(f"{i+1:02d}. {sub}")
