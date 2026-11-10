import sqlite3
import pandas as pd
import json
import os
import re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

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

def get_base_units(prod_name, qty, dvt):
    dvt_str = str(dvt).strip().lower()
    p_lower = prod_name.lower()
    if 'croissant' in p_lower or 'tiramisu' in p_lower:
        if 'hộp' in dvt_str or 'hop' in dvt_str:
            return qty * 6
    return qty

# 1. Load Data
conn = sqlite3.connect("DataMate/databases/original/public_test/dev_002.sqlite")
cursor = conn.cursor()
tables = [r[0] for r in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() if r[0].startswith("BanHang")]

dfs = []
for t in tables:
    dfs.append(pd.read_sql(f"SELECT * FROM `{t}`", conn))
df = pd.concat(dfs, ignore_index=True)
df = df[df['Mã_đơn_hàng'] != 'Mã đơn hàng'].copy()

# Deduplicate identical rows within the same order
subset_cols = ['Mã_đơn_hàng', 'Ngày_đặt_hàng', 'Trạng_thái_đơn_hàng', 'Tên_khách_hàng', 'Tên_sản_phẩm', 'Số_lượng_sản_phẩm', 'Giá_sản_phẩm', 'Tổng_tiền', 'Đơn_vị_tính']
df = df.drop_duplicates(subset=subset_cols, keep='first').copy()

df['revenue_line'] = df['Tổng_tiền'].apply(parse_money)
df['qty_line'] = df['Số_lượng_sản_phẩm'].apply(parse_qty)
df['date_order'] = df['Ngày_đặt_hàng'].str.strip()
df['main_item_name'] = df['Tên_sản_phẩm'].apply(extract_main_item)
df['qty_base'] = df.apply(lambda r: get_base_units(r['main_item_name'], r['qty_line'], r['Đơn_vị_tính']), axis=1)

# Status mapping
order_statuses = df.groupby('Mã_đơn_hàng')['Trạng_thái_đơn_hàng'].first()
cancelled_order_ids = set(order_statuses[order_statuses.str.lower().str.contains(r'hủy|huỷ')].index)
returned_order_ids = set(order_statuses[order_statuses.str.lower().str.contains(r'hoàn hàng|trả')].index)
invalid_order_ids = cancelled_order_ids.union(returned_order_ids)

df['is_valid_order'] = ~df['Mã_đơn_hàng'].isin(invalid_order_ids)
df['is_cancelled_order'] = df['Mã_đơn_hàng'].isin(cancelled_order_ids)
df['is_returned_order'] = df['Mã_đơn_hàng'].isin(returned_order_ids)

# Check retail customer:
def is_retail(name):
    if not name:
        return True
    s = str(name).strip().lower()
    return s in ['khách lẻ', 'kl', 'lẻ', 'tên khách hàng']

df['is_retail_cust'] = df['Tên_khách_hàng'].apply(is_retail)

# Load questions
with open("DataMate/datasets/public_test/questions.jsonl", "r", encoding="utf-8") as f:
    questions = [json.loads(line) for line in f if json.loads(line).get("business_id") == "dev_002"]

print(f"Loaded {len(questions)} questions for dev_002.")

answers = {}

for q in questions:
    qid = q['id']
    as_of = q['as_of_date']
    qtext = q['question']
    
    # 1. q_008fdebb6ec9: Tháng 11 năm 2025, nhóm trà có mặt hàng nào bán được nhiều ly nhất?
    if qid == 'q_008fdebb6ec9':
        answers[qid] = {"id": qid, "type": "unanswerable", "reason": "Dữ liệu dev_002 không có cột nhóm hàng"}

    # 2. q_00bf8df3ea0b: Rieng ngay hom nay doanh thu quan la bao nhieu? (as_of: 2025-03-04)
    elif qid == 'q_00bf8df3ea0b':
        rev = int(df[(df['date_order'] == as_of) & df['is_valid_order']]['revenue_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": rev}

    # 3. q_03bbdfa6e0d5: Hom ni quan duoc may don roi? (as_of: 2025-09-09)
    elif qid == 'q_03bbdfa6e0d5':
        cnt = int(df[(df['date_order'] == as_of) & df['is_valid_order']]['Mã_đơn_hàng'].nunique())
        answers[qid] = {"id": qid, "type": "number", "answer": cnt}

    # 4. q_040d437fdf09: trung binh moi don shop mik th1/2025 gia tri dc bnhiu z nhi (as_of: 2026-05-24)
    elif qid == 'q_040d437fdf09':
        sub = df[df['date_order'].str.startswith('2025-01') & df['is_valid_order']]
        rev = sub['revenue_line'].sum()
        cnt = sub['Mã_đơn_hàng'].nunique()
        aov = round_half_up(rev / cnt)
        answers[qid] = {"id": qid, "type": "number", "answer": aov}

    # 5. q_04e55a8f8c0c: 6-2025 trung binh 1 don dem ve bao nhieu doanh thu? (as_of: 2026-05-24)
    elif qid == 'q_04e55a8f8c0c':
        sub = df[df['date_order'].str.startswith('2025-06') & df['is_valid_order']]
        rev = sub['revenue_line'].sum()
        cnt = sub['Mã_đơn_hàng'].nunique()
        aov = round_half_up(rev / cnt)
        answers[qid] = {"id": qid, "type": "number", "answer": aov}

    # 6. q_0ac818a0f5f2: T2/2026 don huy chiem bao nhieu phan tram? (as_of: 2026-05-24)
    elif qid == 'q_0ac818a0f5f2':
        sub = df[df['date_order'].str.startswith('2026-02')]
        total_orders = sub['Mã_đơn_hàng'].nunique()
        canc_orders = sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique()
        pct = round_percent((canc_orders / total_orders) * 100)
        answers[qid] = {"id": qid, "type": "percent", "answer": pct}

    # 7. q_0c62d2078959: Thang 6 nam 2025 quan co may don bi huy? (as_of: 2026-05-24)
    elif qid == 'q_0c62d2078959':
        sub = df[df['date_order'].str.startswith('2025-06')]
        canc_orders = int(sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique())
        answers[qid] = {"id": qid, "type": "number", "answer": canc_orders}

    # 8. q_0ef28ee17f12: Số ly Nước ép cam (M) bán được trong tháng 3/2025 là bao nhiêu? (as_of: 2026-05-24)
    elif qid == 'q_0ef28ee17f12':
        sub = df[df['date_order'].str.startswith('2025-03') & df['is_valid_order']]
        item_sub = sub[sub['main_item_name'].str.lower() == 'nước ép cam (m)']
        qty = int(item_sub['qty_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": qty}

    # 9. q_1f1a1f45b377: Hôm qua quán bán được nhiêu tiền rứa? (as_of: 2026-02-22)
    elif qid == 'q_1f1a1f45b377':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        rev = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['revenue_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": rev}

    # 10. q_2ac539902fe6: Thang 2/26 so voi cung thang nam truoc, doanh thu thay doi bao nhieu %? (as_of: 2026-05-24)
    elif qid == 'q_2ac539902fe6':
        rev_tgt = df[df['date_order'].str.startswith('2026-02') & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith('2025-02') & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        answers[qid] = {"id": qid, "type": "percent", "answer": pct}

    # 11. q_2ed4740ec705: Dthu th 3/26 tang truong bnhiu % so th 3/25? (as_of: 2026-05-24)
    elif qid == 'q_2ed4740ec705':
        rev_tgt = df[df['date_order'].str.startswith('2026-03') & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith('2025-03') & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        answers[qid] = {"id": qid, "type": "percent", "answer": pct}

    # 12. q_363b113bf3bd: T11/2025 trung binh 1 don gia tri bao nhieu? (as_of: 2026-05-24)
    elif qid == 'q_363b113bf3bd':
        sub = df[df['date_order'].str.startswith('2025-11') & df['is_valid_order']]
        rev = sub['revenue_line'].sum()
        cnt = sub['Mã_đơn_hàng'].nunique()
        aov = round_half_up(rev / cnt)
        answers[qid] = {"id": qid, "type": "number", "answer": aov}

    # 13. q_459109bda652: Tháng 10/2025 nhóm cà phê chiếm bao nhiêu % doanh thu? (as_of: 2026-05-24)
    elif qid == 'q_459109bda652':
        answers[qid] = {"id": qid, "type": "unanswerable", "reason": "Dữ liệu dev_002 không có cột nhóm hàng"}

    # 14. q_45cb42f4dc7b: Doanh thu th8/2025 so voi thang lien truoc thay doi may %? (as_of: 2026-05-24)
    elif qid == 'q_45cb42f4dc7b':
        rev_tgt = df[df['date_order'].str.startswith('2025-08') & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith('2025-07') & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        answers[qid] = {"id": qid, "type": "percent", "answer": pct}

    # 15. q_4847f9b75280: Tháng 11/25 ngày mô quán bná nhiều tiền nhất? (as_of: 2026-05-24)
    elif qid == 'q_4847f9b75280':
        sub = df[df['date_order'].str.startswith('2025-11') & df['is_valid_order']]
        daily_rev = sub.groupby('date_order')['revenue_line'].sum().sort_values(ascending=False)
        best_day = daily_rev.index[0]
        answers[qid] = {"id": qid, "type": "date", "answer": best_day}

    # 16. q_4ef479fd4803: So voi thang lien truoc, th10/2025 doanh thu len xuong bao nhieu %? (as_of: 2026-05-24)
    elif qid == 'q_4ef479fd4803':
        rev_tgt = df[df['date_order'].str.startswith('2025-10') & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith('2025-09') & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        answers[qid] = {"id": qid, "type": "percent", "answer": pct}

    # 17. q_54bbf080f0cd: Liệt kê 3 mặt hàng bán chạy nhất tháng 6/2025. (as_of: 2026-05-24)
    elif qid == 'q_54bbf080f0cd':
        sub = df[df['date_order'].str.startswith('2025-06') & df['is_valid_order']]
        prod_qty = sub.groupby('main_item_name')['qty_base'].sum().sort_values(ascending=False)
        top3 = list(prod_qty.index[:3])
        answers[qid] = {"id": qid, "type": "list", "answer": top3}

    # 18. q_585664a97754: Hôm qua có mấy đơn rứa? (as_of: 2025-11-02)
    elif qid == 'q_585664a97754':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        cnt = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['Mã_đơn_hàng'].nunique())
        answers[qid] = {"id": qid, "type": "number", "answer": cnt}

    # 19. q_5896bf2cce00: Tỉ lệ đh huỷ T4/2025 bnhiu % z? (as_of: 2026-05-24)
    elif qid == 'q_5896bf2cce00':
        sub = df[df['date_order'].str.startswith('2025-04')]
        total_orders = sub['Mã_đơn_hàng'].nunique()
        canc_orders = sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique()
        pct = round_percent((canc_orders / total_orders) * 100)
        answers[qid] = {"id": qid, "type": "percent", "answer": pct}

    # 20. q_61cfc26159fa: Doanh thu bữa qua của quán tổng cộng được bao nhiêu? (as_of: 2025-05-03)
    elif qid == 'q_61cfc26159fa':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        rev = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['revenue_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": rev}

    # 21. q_663c209f7209: Hom qua chot duoc may don? (as_of: 2026-05-20)
    elif qid == 'q_663c209f7209':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        cnt = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['Mã_đơn_hàng'].nunique())
        answers[qid] = {"id": qid, "type": "number", "answer": cnt}

    # 22. q_735ea0888aab: Tháng 3/2025, trong các khách hàng, ai trung thành nhất? (as_of: 2026-05-24)
    elif qid == 'q_735ea0888aab':
        sub = df[df['date_order'].str.startswith('2025-03') & df['is_valid_order'] & (~df['is_retail_cust'])]
        cust_days = sub.groupby('Tên_khách_hàng')['date_order'].nunique().sort_values(ascending=False)
        best_cust = cust_days.index[0]
        answers[qid] = {"id": qid, "type": "string", "answer": best_cust}

    # 23. q_7616f1a1f0ee: Doanh thu T1/2026 quán được bao nhiêu hỉ? (as_of: 2026-05-24)
    elif qid == 'q_7616f1a1f0ee':
        rev = int(df[df['date_order'].str.startswith('2026-01') & df['is_valid_order']]['revenue_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": rev}

    # 24. q_9b5377726889: Quý 2/2025 quán có mấy đơn rứa? (as_of: 2026-05-24)
    elif qid == 'q_9b5377726889':
        # Q2 is April, May, June (2025-04-01 to 2025-06-30)
        sub = df[df['date_order'].str.contains(r'^2025-0[456]') & df['is_valid_order']]
        cnt = int(sub['Mã_đơn_hàng'].nunique())
        answers[qid] = {"id": qid, "type": "number", "answer": cnt}

    # 25. q_a77ff9dcc3e7: be oi th10/2025 top 3 mon ban nhiu nhut la j z ha (as_of: 2026-05-24)
    elif qid == 'q_a77ff9dcc3e7':
        sub = df[df['date_order'].str.startswith('2025-10') & df['is_valid_order']]
        prod_qty = sub.groupby('main_item_name')['qty_base'].sum().sort_values(ascending=False)
        top3 = list(prod_qty.index[:3])
        answers[qid] = {"id": qid, "type": "list", "answer": top3}

    # 26. q_a79c3c340077: So voi T4/2025 thi T4/2026 doanh thu tang truong bao nhieu %? (as_of: 2026-05-24)
    elif qid == 'q_a79c3c340077':
        rev_tgt = df[df['date_order'].str.startswith('2026-04') & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith('2025-04') & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        answers[qid] = {"id": qid, "type": "percent", "answer": pct}

    # 27. q_ae10c252dc7a: Tháng 9/2025 nhóm trà sữa bán được bao nhiêu ly? (as_of: 2026-05-24)
    elif qid == 'q_ae10c252dc7a':
        answers[qid] = {"id": qid, "type": "unanswerable", "reason": "Dữ liệu dev_002 không có cột nhóm hàng"}

    # 28. q_b2bbe9c1e9fc: Tháng 2/2025 bán ra bao nhiêu ly Cà phê sữa (M)? (as_of: 2026-05-24)
    elif qid == 'q_b2bbe9c1e9fc':
        sub = df[df['date_order'].str.startswith('2025-02') & df['is_valid_order']]
        item_sub = sub[sub['main_item_name'].str.lower() == 'cà phê sữa (m)']
        qty = int(item_sub['qty_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": qty}

    # 29. q_c120861e5dd1: Tổng doanh thu hôm qua quán được bao nhiêu? (as_of: 2025-07-09)
    elif qid == 'q_c120861e5dd1':
        target_date = (datetime.strptime(as_of, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        rev = int(df[(df['date_order'] == target_date) & df['is_valid_order']]['revenue_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": rev}

    # 30. q_c2ba3823e50f: Ti le huy don T2/2025 bao nhieu %? (as_of: 2026-05-24)
    elif qid == 'q_c2ba3823e50f':
        sub = df[df['date_order'].str.startswith('2025-02')]
        total_orders = sub['Mã_đơn_hàng'].nunique()
        canc_orders = sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique()
        pct = round_percent((canc_orders / total_orders) * 100)
        answers[qid] = {"id": qid, "type": "percent", "answer": pct}

    # 31. q_c64c6d29f583: Tháng này quán bán ra tổng cộng mấy ly size M, cộng tất cả các món? (as_of: 2026-05-24)
    elif qid == 'q_c64c6d29f583':
        # Tháng này: 2026-05-01 to 2026-05-24
        sub = df[(df['date_order'] >= '2026-05-01') & (df['date_order'] <= as_of) & df['is_valid_order']]
        # Size M: main_item ends with (M) or (m), and dvt == ly
        m_mask = sub['main_item_name'].str.lower().str.endswith('(m)') & sub['Đơn_vị_tính'].str.lower().str.contains('ly')
        qty = int(sub[m_mask]['qty_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": qty}

    # 32. q_cfcb5f8a241f: Thang ni quan ban duoc may ly size L, tinh tat ca do uong? (as_of: 2026-05-24)
    elif qid == 'q_cfcb5f8a241f':
        # Tháng này: 2026-05-01 to 2026-05-24
        sub = df[(df['date_order'] >= '2026-05-01') & (df['date_order'] <= as_of) & df['is_valid_order']]
        # Size L: main_item ends with (L) or (l), and dvt == ly
        l_mask = sub['main_item_name'].str.lower().str.endswith('(l)') & sub['Đơn_vị_tính'].str.lower().str.contains('ly')
        qty = int(sub[l_mask]['qty_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": qty}

    # 33. q_d857fdab9c0a: ủa th4/2026 dthu shop mik tăng hay giảm mí % so vs thang trc zị hen 😅 (as_of: 2026-05-24)
    elif qid == 'q_d857fdab9c0a':
        rev_tgt = df[df['date_order'].str.startswith('2026-04') & df['is_valid_order']]['revenue_line'].sum()
        rev_base = df[df['date_order'].str.startswith('2026-03') & df['is_valid_order']]['revenue_line'].sum()
        pct = round_percent(((rev_tgt - rev_base) / rev_base) * 100)
        answers[qid] = {"id": qid, "type": "percent", "answer": pct}

    # 34. q_dbb084b9361d: 5/25 quan thu ve bao nhieu doanh thu? (as_of: 2026-05-24)
    elif qid == 'q_dbb084b9361d':
        rev = int(df[df['date_order'].str.startswith('2025-05') & df['is_valid_order']]['revenue_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": rev}

    # 35. q_dec759a2f085: Tháng 4/2026 bán ra bao nhiêu ly Latte (M)? (as_of: 2026-05-24)
    elif qid == 'q_dec759a2f085':
        sub = df[df['date_order'].str.startswith('2026-04') & df['is_valid_order']]
        item_sub = sub[sub['main_item_name'].str.lower() == 'latte (m)']
        qty = int(item_sub['qty_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": qty}

    # 36. q_e6c703f05070: th4/2025 kó bnhiu đơn bị huỷ zậy? (as_of: 2026-05-24)
    elif qid == 'q_e6c703f05070':
        sub = df[df['date_order'].str.startswith('2025-04')]
        canc_orders = int(sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique())
        answers[qid] = {"id": qid, "type": "number", "answer": canc_orders}

    # 37. q_e76cb855b50c: 2/25 bi huy bao nhieu don? (as_of: 2026-05-24)
    elif qid == 'q_e76cb855b50c':
        sub = df[df['date_order'].str.startswith('2025-02')]
        canc_orders = int(sub[sub['is_cancelled_order']]['Mã_đơn_hàng'].nunique())
        answers[qid] = {"id": qid, "type": "number", "answer": canc_orders}

    # 38. q_ede70b7f6c13: Th9/2025 3 khach nao chi nhieu tien nhat? (as_of: 2026-05-24)
    elif qid == 'q_ede70b7f6c13':
        sub = df[df['date_order'].str.startswith('2025-09') & df['is_valid_order'] & (~df['is_retail_cust'])]
        cust_spend = sub.groupby('Tên_khách_hàng')['revenue_line'].sum().sort_values(ascending=False)
        top3 = list(cust_spend.index[:3])
        answers[qid] = {"id": qid, "type": "list", "answer": top3}

    # 39. q_f118a00dc479: Thang 7 nam 2025 ngay nao ban dat nhat, tinh theo doanh thu? (as_of: 2026-05-24)
    elif qid == 'q_f118a00dc479':
        sub = df[df['date_order'].str.startswith('2025-07') & df['is_valid_order']]
        daily_rev = sub.groupby('date_order')['revenue_line'].sum().sort_values(ascending=False)
        best_day = daily_rev.index[0]
        answers[qid] = {"id": qid, "type": "date", "answer": best_day}

    # 40. q_f4e0630ebcb1: Bữa nay quán bán được bao nhiêu tiền rồi? (as_of: 2025-07-26)
    elif qid == 'q_f4e0630ebcb1':
        rev = int(df[(df['date_order'] == as_of) & df['is_valid_order']]['revenue_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": rev}

    # 41. q_fe5788dae82e: Th 12/25 doanh thu cua quan duoc bao nhieu vay? (as_of: 2026-05-24)
    elif qid == 'q_fe5788dae82e':
        rev = int(df[df['date_order'].str.startswith('2025-12') & df['is_valid_order']]['revenue_line'].sum())
        answers[qid] = {"id": qid, "type": "number", "answer": rev}

print("\n=== COMPUTED ALL 41 ANSWERS ===")
for i, q in enumerate(questions):
    qid = q['id']
    ans = answers.get(qid)
    print(f"{i+1:02d}. [{qid}] {q['question']}")
    print(f"    -> {ans}")
