import os
import json
import re
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict
import sqlite3

# Directories
logs_dir = 'DataMate/logs/agent_inferences'
os.makedirs(logs_dir, exist_ok=True)
submissions_dir = 'DataMate/submissions'
os.makedirs(submissions_dir, exist_ok=True)

# Connect to database
db_path = 'DataMate/databases/original/public_test/dev_007.sqlite'
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

def parse_currency(val):
    if val is None:
        return 0.0
    val_str = str(val).strip().lower()
    if not val_str:
        return 0.0
    val_str = re.sub(r'[đdvn]+$', '', val_str).strip()
    m_tr_split = re.match(r'^(\d+)\s*(?:tr|m)\s*(\d+)$', val_str)
    if m_tr_split:
        millions = int(m_tr_split.group(1))
        thousands_str = m_tr_split.group(2)
        if len(thousands_str) == 3:
            thousands = int(thousands_str) * 1000
        elif len(thousands_str) == 2:
            thousands = int(thousands_str) * 10000
        elif len(thousands_str) == 1:
            thousands = int(thousands_str) * 100000
        else:
            thousands = int(thousands_str)
        return float(millions * 1000000 + thousands)
    m_tr_dec = re.match(r'^([\d\.,]+)\s*(?:tr|m)$', val_str)
    if m_tr_dec:
        num_str = m_tr_dec.group(1).replace(',', '.')
        return float(num_str) * 1000000
    m_k = re.match(r'^([\d\.,]+)\s*k$', val_str)
    if m_k:
        num_str = m_k.group(1).replace(',', '.')
        return float(num_str) * 1000
    clean = val_str.replace(' ', '').replace('.', '').replace(',', '')
    return float(clean)

def parse_date(val):
    if val is None:
        return None
    val_str = str(val).strip()
    if not val_str:
        return None
    if val_str.isdigit():
        serial = int(val_str)
        d = datetime(1899, 12, 30) + timedelta(days=serial)
        return d.strftime('%Y-%m-%d')
    if '/' in val_str:
        parts = val_str.split('/')
        if len(parts) == 3:
            day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
            return f"{year:04d}-{month:02d}-{day:02d}"
    if '-' in val_str:
        return val_str[:10]
    return None

def round_half_up_int(val):
    return int(Decimal(str(val)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))

def round_half_up_2dec(val):
    return float(Decimal(str(val)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

def get_last_week_range(date_str):
    d = datetime.strptime(date_str, '%Y-%m-%d')
    w = d.weekday()
    last_monday = d - timedelta(days=w + 7)
    last_sunday = d - timedelta(days=w + 1)
    return last_monday.strftime('%Y-%m-%d'), last_sunday.strftime('%Y-%m-%d')

# Load danh_muc_hang
cursor.execute("SELECT [Mã_SKU], [Hàng_bán], [ĐVT], [Giá_vốn], [Nhóm], [Giá], [Tồn_cuối] FROM danh_muc_hang;")
danh_muc = {}
for r in cursor.fetchall():
    sku, name, dvt, gv_str, nhom, gia_str, ton = r
    danh_muc[sku] = {
        'sku': sku,
        'name': name,
        'dvt': dvt,
        'gia_von': parse_currency(gv_str),
        'nhom': nhom,
        'gia': parse_currency(gia_str),
        'ton_cuoi': ton
    }

# Load chi_tiet_nhap_hang
cursor.execute("SELECT [Mã_phiếu_nhập], [STT], [Ngày_nhập], [Thành_tiền], [Tổng_tiền_phiếu], [Trạng_thái_phiếu], [Mã_hàng_bán], [SL_nhập], [ĐVT_nhập] FROM chi_tiet_nhap_hang;")
nhap_hang = []
for r in cursor.fetchall():
    p_id, stt, d_str, tt, total_ticket, status, sku, sl, dvt = r
    nhap_hang.append({
        'phieu_id': p_id,
        'stt': stt,
        'date': parse_date(d_str),
        'thanh_tien': tt,
        'tong_tien_phieu': total_ticket,
        'status': status,
        'sku': sku,
        'sl': sl,
        'dvt': dvt
    })

# Load chi_tiet_hoa_don
print("Loading chi_tiet_hoa_don...")
cursor.execute("""
SELECT [Mã_bill], [Giờ_bán], [Tiến_độ], [Mã_vạch], [Mặt_hàng], [Phân_loại],
       [Thành_tiền], [Sluong], [Số_lượng_lẻ], [Nguồn], [Nhóm_khách_hàng],
       [Mã_khách_mua], [Họ_tên_khách], [Nhân_viên_bán], [Bàn]
FROM chi_tiet_hoa_don;
""")
hoa_don = []
for r in cursor.fetchall():
    bill, dt_str, status, sku, item_name, cat, tt_str, sl, sl_le, source, cust_group, cust_id, cust_name, staff, table = r
    dt = dt_str[:19]
    d = dt[:10]
    t = dt[11:19]
    tt = parse_currency(tt_str)
    hoa_don.append({
        'bill': bill,
        'dt': dt,
        'date': d,
        'time': t,
        'status': status,
        'is_valid': status not in ('Đã hủy đơn', 'Đã trả hàng'),
        'is_cancelled': status == 'Đã hủy đơn',
        'is_returned': status == 'Đã trả hàng',
        'sku': sku,
        'name': item_name,
        'is_service_fee': item_name == 'Phí phục vụ' or cat == 'phí dịch vụ',
        'cat': cat,
        'thanh_tien': tt,
        'sl': sl,
        'sl_le': sl_le,
        'source': source,
        'cust_group': cust_group,
        'cust_id': cust_id,
        'cust_name': cust_name,
        'staff': staff,
        'table': table
    })

# Load questions
with open('DataMate/datasets/public_test/questions.jsonl', 'r', encoding='utf-8') as f:
    questions = [json.loads(line) for line in f if json.loads(line).get('business_id') == 'dev_007']

submission_entries = []

for q in questions:
    qid = q['id']
    as_of = q['as_of_date']
    text = q['question']
    
    hd_as_of = [r for r in hoa_don if r['date'] <= as_of]
    
    ans = None
    ans_type = None
    reasoning_steps = [
        f"Business: dev_007. as_of_date: {as_of}.",
        f"Question text: '{text}'"
    ]
    code_snippet = ""
    execution_result = ""
    
    # Q1: q_014cdcc1da6e
    if qid == 'q_014cdcc1da6e':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-08') and r['is_valid'] and '14:00:00' <= r['time'] <= '21:59:59']
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Câu hỏi yêu cầu tính tiền bán (doanh thu) ca chiều tháng 8/2026.",
            "Theo rulebook §2 dòng 39: ca chiều từ 14:00 đến 21:59.",
            "Lọc các dòng đơn hợp lệ (không huỷ, không trả) có giờ tạo đơn từ 14:00:00 đến 21:59:59 trong tháng 8/2026.",
            f"Tổng thành tiền tính được là {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2026-08') and r['is_valid'] and '14:00:00' <= r['time'] <= '21:59:59')"
        execution_result = f"Revenue ca chieu 08/2026: {ans}"

    # Q2: q_0acdf488056e
    elif qid == 'q_0acdf488056e':
        rev_t4 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2026-04') and r['is_valid'])
        rev_t3 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2026-03') and r['is_valid'])
        pct = ((rev_t4 - rev_t3) / rev_t3) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Câu hỏi yêu cầu tính tăng trưởng doanh thu T4/2026 so với tháng trước (T3/2026).",
            f"Doanh thu T4/2026: {rev_t4:,.0f} VND. Doanh thu T3/2026: {rev_t3:,.0f} VND.",
            f"Phần trăm thay đổi = ((rev_t4 - rev_t3) / rev_t3) * 100 = {pct:.4f}%, làm tròn 2 chữ số thập phân: {ans}."
        ])
        code_snippet = "((rev_t4 - rev_t3) / rev_t3) * 100"
        execution_result = f"Growth T4/2026 vs T3/2026: {ans}%"

    # Q3: q_0f7d15097a8c
    elif qid == 'q_0f7d15097a8c':
        bills = set(r['bill'] for r in hd_as_of if '2025-07-01' <= r['date'] <= '2025-09-30' and r['is_valid'])
        ans = len(bills)
        ans_type = 'number'
        reasoning_steps.extend([
            "Câu hỏi yêu cầu tính số đơn hàng bán được trong Quý 3/2025 (01/07/2025 đến 30/09/2025).",
            "Theo rulebook §1 dòng 15: số đơn chỉ tính đơn không huỷ, không trả.",
            f"Đếm số mã bill phân biệt thỏa điều kiện: {ans} đơn."
        ])
        code_snippet = "len(set(r['bill'] for r in hoa_don if '2025-07-01' <= r['date'] <= '2025-09-30' and r['is_valid']))"
        execution_result = f"Valid orders Q3/2025: {ans}"

    # Q4: q_14565ad8b459
    elif qid == 'q_14565ad8b459':
        yesterday = '2025-08-09'
        rev = sum(r['thanh_tien'] for r in hd_as_of if r['date'] == yesterday and r['is_valid'])
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            f"Hôm nay là {as_of}. Hôm qua là {yesterday}.",
            "Tính tổng doanh thu của các đơn hợp lệ trong ngày 2025-08-09.",
            f"Doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'] == '2025-08-09' and r['is_valid'])"
        execution_result = f"Revenue 2025-08-09: {ans}"

    # Q5: q_20fc83f06434
    elif qid == 'q_20fc83f06434':
        rev = sum(r['thanh_tien'] for r in hd_as_of if '2025-07-01' <= r['date'] <= '2025-09-30' and r['is_valid'])
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính tổng doanh thu bán được trong Quý 3/2025 (01/07/2025 đến 30/09/2025).",
            "Tính tổng thành tiền các dòng hàng của các đơn không huỷ, không trả.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if '2025-07-01' <= r['date'] <= '2025-09-30' and r['is_valid'])"
        execution_result = f"Revenue Q3/2025: {ans}"

    # Q6: q_244e072341dc
    elif qid == 'q_244e072341dc':
        nh_month = [r for r in nhap_hang if '2026-09-01' <= r['date'] <= '2026-09-19' and r['status'] != 'Đã hủy']
        total_nh = sum(r['thanh_tien'] for r in nh_month)
        ans = round_half_up_int(total_nh)
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date là {as_of}. 'Tháng này' tính từ ngày 1 đến hết hôm nay (01/09/2026 đến 19/09/2026).",
            "Tính tổng tiền nhập hàng từ bảng chi_tiet_nhap_hang (bỏ phiếu huỷ).",
            f"Tổng tiền nhập: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in nhap_hang if '2026-09-01' <= r['date'] <= '2026-09-19')"
        execution_result = f"Import money 01-19/09/2026: {ans}"

    # Q7: q_27e230ca0ed6
    elif qid == 'q_27e230ca0ed6':
        month_rows = [r for r in hd_as_of if r['date'].startswith('2025-08') and r['is_valid']]
        rev_khai_vi = sum(r['thanh_tien'] for r in month_rows if r['cat'] == 'khai vị')
        total_rev = sum(r['thanh_tien'] for r in month_rows)
        pct = (rev_khai_vi / total_rev) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính tỉ trọng nhóm khai vị trong doanh thu tháng 8/2025.",
            f"Doanh thu nhóm khai vị: {rev_khai_vi:,.0f} VND. Tổng doanh thu cả quán: {total_rev:,.0f} VND.",
            f"Tỉ trọng = ({rev_khai_vi} / {total_rev}) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "(rev_khai_vi / total_rev) * 100"
        execution_result = f"Share khai vi T8/2025: {ans}%"

    # Q8: q_2e131da8a651
    elif qid == 'q_2e131da8a651':
        month_rows = [r for r in hd_as_of if r['date'].startswith('2026-06')]
        all_bills = set(r['bill'] for r in month_rows)
        cancelled_bills = set(r['bill'] for r in month_rows if r['is_cancelled'])
        pct = (len(cancelled_bills) / len(all_bills)) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính tỉ lệ đơn bị huỷ trong tháng 6/2026.",
            f"Số đơn bị huỷ: {len(cancelled_bills)}. Tổng số đơn mọi trạng thái: {len(all_bills)}.",
            f"Tỉ lệ = ({len(cancelled_bills)} / {len(all_bills)}) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "(len(cancelled_bills) / len(all_bills)) * 100"
        execution_result = f"Cancellation rate T6/2026: {ans}%"

    # Q9: q_38f7a53691b3
    elif qid == 'q_38f7a53691b3':
        rev_t1 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2026-01') and r['is_valid'])
        rev_t12 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2025-12') and r['is_valid'])
        pct = ((rev_t1 - rev_t12) / rev_t12) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính phần trăm tăng trưởng doanh thu T1/2026 so với tháng trước (T12/2025).",
            f"Doanh thu T1/2026: {rev_t1:,.0f} VND. Doanh thu T12/2025: {rev_t12:,.0f} VND.",
            f"Tăng trưởng = ((rev_t1 - rev_t12) / rev_t12) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "((rev_t1 - rev_t12) / rev_t12) * 100"
        execution_result = f"Growth T1/2026 vs T12/2025: {ans}%"

    # Q10: q_393d0d4ee0e2
    elif qid == 'q_393d0d4ee0e2':
        yesterday = '2026-04-15'
        lon_skus = set(sku for sku, item in danh_muc.items() if item['dvt'] == 'lon')
        rows = [r for r in hd_as_of if r['date'] == yesterday and r['is_valid'] and r['sku'] in lon_skus]
        ans = sum(r['sl_le'] for r in rows)
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. 'Bữa qua' là ngày {yesterday}.",
            "Theo rulebook §3 dòng 49: bán được bao nhiêu lon = cộng số lượng quy về đơn vị cơ bản của các mặt hàng có đơn vị cơ bản là lon.",
            f"Tổng số lon bán ngày 2026-04-15: {ans}."
        ])
        code_snippet = "sum(r['sl_le'] for r in hoa_don if r['date'] == '2026-04-15' and r['is_valid'] and r['sku'] in lon_skus)"
        execution_result = f"Total cans sold 2026-04-15: {ans}"

    # Q11: q_39f9f14db2a0
    elif qid == 'q_39f9f14db2a0':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-02') and r['is_cancelled']]
        ans = len(set(r['bill'] for r in rows))
        ans_type = 'number'
        reasoning_steps.extend([
            "Đếm số đơn bị huỷ trong tháng 2/2026.",
            f"Số đơn huỷ: {ans} đơn."
        ])
        code_snippet = "len(set(r['bill'] for r in hoa_don if r['date'].startswith('2026-02') and r['is_cancelled']))"
        execution_result = f"Cancelled orders T2/2026: {ans}"

    # Q12: q_3a7a64626d2d
    elif qid == 'q_3a7a64626d2d':
        month_rows = [r for r in hd_as_of if '2026-09-01' <= r['date'] <= '2026-09-19' and r['is_valid']]
        rev_tt = sum(r['thanh_tien'] for r in month_rows if r['cust_group'] == 'thân thiết')
        total_rev = sum(r['thanh_tien'] for r in month_rows)
        pct = (rev_tt / total_rev) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            f"Tính tỉ trọng doanh thu từ khách nhóm thân thiết tháng 9/2026 (đến hết ngày {as_of}).",
            f"Doanh thu nhóm thân thiết: {rev_tt:,.0f} VND. Tổng doanh thu quán: {total_rev:,.0f} VND.",
            f"Tỉ trọng = ({rev_tt} / {total_rev}) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "(rev_tt / total_rev) * 100"
        execution_result = f"Share thân thiết T9/2026: {ans}%"

    # Q13: q_3b67b4302890
    elif qid == 'q_3b67b4302890':
        month_rows = [r for r in hd_as_of if r['date'].startswith('2026-05') and r['is_valid']]
        rev_hs = sum(r['thanh_tien'] for r in month_rows if r['cat'] == 'hải sản')
        total_rev = sum(r['thanh_tien'] for r in month_rows)
        pct = (rev_hs / total_rev) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính tỉ trọng nhóm hải sản trong doanh thu tháng 5/2026.",
            f"Doanh thu nhóm hải sản: {rev_hs:,.0f} VND. Tổng doanh thu quán: {total_rev:,.0f} VND.",
            f"Tỉ trọng = ({rev_hs} / {total_rev}) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "(rev_hs / total_rev) * 100"
        execution_result = f"Share hải sản T5/2026: {ans}%"

    # Q14: q_3cd196c4dc4d
    elif qid == 'q_3cd196c4dc4d':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-07') and r['is_cancelled']]
        ans = len(set(r['bill'] for r in rows))
        ans_type = 'number'
        reasoning_steps.extend([
            "Đếm số đơn bị huỷ trong tháng 7/2026.",
            f"Số đơn huỷ: {ans} đơn."
        ])
        code_snippet = "len(set(r['bill'] for r in hoa_don if r['date'].startswith('2026-07') and r['is_cancelled']))"
        execution_result = f"Cancelled orders T7/2026: {ans}"

    # Q15: q_3d519482d665
    elif qid == 'q_3d519482d665':
        rows = [r for r in hd_as_of if r['date'] == as_of and r['is_valid']]
        ans = len(set(r['bill'] for r in rows))
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. Đếm số đơn hợp lệ bán được trong ngày hôm nay.",
            f"Số đơn: {ans} đơn."
        ])
        code_snippet = "len(set(r['bill'] for r in hoa_don if r['date'] == as_of and r['is_valid']))"
        execution_result = f"Valid orders 2026-04-10: {ans}"

    # Q16: q_3f807c338eb9
    elif qid == 'q_3f807c338eb9':
        rows = [r for r in hd_as_of if r['date'].startswith('2025-12') and r['is_valid'] and r['cat'] == 'gỏi']
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính tổng doanh thu nhóm gỏi trong tháng 12/2025.",
            f"Tổng thành tiền: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2025-12') and r['is_valid'] and r['cat'] == 'gỏi')"
        execution_result = f"Revenue nhóm gỏi T12/2025: {ans}"

    # Q17: q_4ad0311ba5f9
    elif qid == 'q_4ad0311ba5f9':
        yesterday = '2025-08-14'
        rev = sum(r['thanh_tien'] for r in hd_as_of if r['date'] == yesterday and r['is_valid'])
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. Hôm qua là ngày {yesterday}.",
            f"Doanh thu ngày hôm qua: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'] == '2025-08-14' and r['is_valid'])"
        execution_result = f"Revenue 2025-08-14: {ans}"

    # Q18: q_4bb10819b3a3
    elif qid == 'q_4bb10819b3a3':
        rows = [r for r in hd_as_of if r['date'].startswith('2025-03') and r['is_cancelled']]
        ans = len(set(r['bill'] for r in rows))
        ans_type = 'number'
        reasoning_steps.extend([
            "Đếm số đơn bị huỷ trong tháng 3/2025.",
            f"Số đơn huỷ: {ans} đơn."
        ])
        code_snippet = "len(set(r['bill'] for r in hoa_don if r['date'].startswith('2025-03') and r['is_cancelled']))"
        execution_result = f"Cancelled orders T3/2025: {ans}"

    # Q19: q_4e331ce1a042
    elif qid == 'q_4e331ce1a042':
        start_d, end_d = get_last_week_range(as_of)
        rows = [r for r in hd_as_of if start_d <= r['date'] <= end_d and r['is_valid'] and '06:00:00' <= r['time'] <= '13:59:59']
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. Tuần trước tính từ thứ Hai đến Chủ nhật liền trước: {start_d} đến {end_d}.",
            "Ca sáng tính từ 06:00 đến 13:59.",
            f"Doanh thu ca sáng tuần trước: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if start_d <= r['date'] <= end_d and r['is_valid'] and '06:00:00' <= r['time'] <= '13:59:59')"
        execution_result = f"Revenue ca sáng last week ({start_d} to {end_d}): {ans}"

    # Q20: q_4fe561cc6493
    elif qid == 'q_4fe561cc6493':
        month_rows = [r for r in hd_as_of if r['date'].startswith('2025-07')]
        all_bills = set(r['bill'] for r in month_rows)
        cancelled_bills = set(r['bill'] for r in month_rows if r['is_cancelled'])
        pct = (len(cancelled_bills) / len(all_bills)) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính tỉ lệ đơn bị huỷ trong tháng 7/2025.",
            f"Số đơn bị huỷ: {len(cancelled_bills)}. Tổng số đơn: {len(all_bills)}.",
            f"Tỉ lệ = ({len(cancelled_bills)} / {len(all_bills)}) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "(len(cancelled_bills) / len(all_bills)) * 100"
        execution_result = f"Cancellation rate T7/2025: {ans}%"

    # Q21: q_520e8c3f5c02
    elif qid == 'q_520e8c3f5c02':
        rows = [r for r in hd_as_of if '2026-09-01' <= r['date'] <= '2026-09-10' and r['is_valid'] and r['source'] == 'zalo_oa']
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. 'Tháng này' tính từ 01/09/2026 đến hết {as_of}.",
            "Lọc các đơn bán qua kênh Zalo OA (nguồn = 'zalo_oa').",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if '2026-09-01' <= r['date'] <= '2026-09-10' and r['is_valid'] and r['source'] == 'zalo_oa')"
        execution_result = f"Revenue Zalo OA 01-10/09/2026: {ans}"

    # Q22: q_5336ec08027b
    elif qid == 'q_5336ec08027b':
        yesterday = '2026-05-09'
        rev = sum(r['thanh_tien'] for r in hd_as_of if r['date'] == yesterday and r['is_valid'])
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. Hôm qua là ngày {yesterday}.",
            f"Doanh thu ngày hôm qua: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'] == '2026-05-09' and r['is_valid'])"
        execution_result = f"Revenue 2026-05-09: {ans}"

    # Q23: q_55cfcde4c03f
    elif qid == 'q_55cfcde4c03f':
        start_d, end_d = get_last_week_range(as_of)
        rows = [r for r in hd_as_of if start_d <= r['date'] <= end_d and r['is_valid'] and '14:00:00' <= r['time'] <= '21:59:59']
        bills = set(r['bill'] for r in rows)
        ans = len(bills)
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. Tuần trước tính từ thứ Hai đến Chủ nhật: {start_d} đến {end_d}.",
            "Ca chiều tính từ 14:00 đến 21:59.",
            f"Số đơn hợp lệ ca chiều tuần trước: {ans} đơn."
        ])
        code_snippet = "len(set(r['bill'] for r in hoa_don if start_d <= r['date'] <= end_d and r['is_valid'] and '14:00:00' <= r['time'] <= '21:59:59'))"
        execution_result = f"Valid orders ca chiều last week ({start_d} to {end_d}): {ans}"

    # Q24: q_575157e63e1c
    elif qid == 'q_575157e63e1c':
        rows = [r for r in hd_as_of if r['date'].startswith('2025-03') and r['is_valid'] and r['cust_id']]
        cust_rev = defaultdict(float)
        cust_primary_name = {}
        for r in rows:
            cid = r['cust_id']
            cust_rev[cid] += r['thanh_tien']
            cname = r['cust_name']
            if cid not in cust_primary_name:
                cust_primary_name[cid] = cname
            else:
                if '(' not in cname and '-' not in cname and not re.search(r'\d', cname):
                    cust_primary_name[cid] = cname
        sorted_c = sorted(cust_rev.items(), key=lambda x: (-x[1], x[0]))
        ans = [cust_primary_name[cid] for cid, rev in sorted_c[:5]]
        ans_type = 'list'
        reasoning_steps.extend([
            "Xác định 5 khách mua nhiều tiền nhất tháng 3/2025 theo doanh thu.",
            "Theo rulebook §3 dòng 51: xác định theo mã khách, bỏ khách lẻ; xếp theo tổng doanh thu giảm dần, trùng nhau thì mã khách tăng dần.",
            f"Top 5 khách hàng: {ans}."
        ])
        code_snippet = "[cust_primary_name[cid] for cid, rev in sorted(cust_rev.items(), key=lambda x: (-x[1], x[0]))[:5]]"
        execution_result = f"Top 5 customers T3/2025: {ans}"

    # Q25: q_588a7c489b8e
    elif qid == 'q_588a7c489b8e':
        rev_2026 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2026-08') and r['is_valid'])
        rev_2025 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2025-08') and r['is_valid'])
        pct = ((rev_2026 - rev_2025) / rev_2025) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính tăng trưởng doanh thu T8/2026 so với T8/2025.",
            f"Doanh thu T8/2026: {rev_2026:,.0f} VND. Doanh thu T8/2025: {rev_2025:,.0f} VND.",
            f"Tăng trưởng = ((rev_2026 - rev_2025) / rev_2025) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "((rev_2026 - rev_2025) / rev_2025) * 100"
        execution_result = f"Growth T8/2026 vs T8/2025: {ans}%"

    # Q26: q_599716cf226a
    elif qid == 'q_599716cf226a':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-03') and r['is_valid'] and r['staff'] == 'NV004']
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính doanh thu của nhân viên mã NV004 trong tháng 3/2026.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2026-03') and r['is_valid'] and r['staff'] == 'NV004')"
        execution_result = f"Revenue NV004 T3/2026: {ans}"

    # Q27: q_5e195033ee9d
    elif qid == 'q_5e195033ee9d':
        rows = [r for r in hd_as_of if r['date'].startswith('2025-08') and r['is_valid'] and (r['sku'] == 'SP0006' or r['name'].lower() == 'bia sài gòn special lon')]
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính doanh thu của mặt hàng 'Bia Sài Gòn Special lon' (SP0006) trong tháng 8/2025.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2025-08') and r['is_valid'] and r['sku'] == 'SP0006')"
        execution_result = f"Revenue Bia Sai Gon Special lon T8/2025: {ans}"

    # Q28: q_6172ede181a5
    elif qid == 'q_6172ede181a5':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-03') and r['is_valid']]
        rev_zalo = sum(r['thanh_tien'] for r in rows if r['source'] == 'zalo_oa')
        rev_phone = sum(r['thanh_tien'] for r in rows if r['source'] == 'phone')
        ans = [round_half_up_int(rev_zalo), round_half_up_int(rev_phone)]
        ans_type = 'list'
        reasoning_steps.extend([
            "Tính doanh thu tháng 3/2026 của kênh Zalo OA và kênh điện thoại.",
            f"Doanh thu Zalo OA: {round_half_up_int(rev_zalo)} VND. Doanh thu điện thoại: {round_half_up_int(rev_phone)} VND.",
            f"Ghi dạng list theo thứ tự câu hỏi: {ans}."
        ])
        code_snippet = "[round_half_up_int(rev_zalo), round_half_up_int(rev_phone)]"
        execution_result = f"Revenue Zalo OA and Phone T3/2026: {ans}"

    # Q29: q_699d8e8772a3
    elif qid == 'q_699d8e8772a3':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-02') and r['is_valid'] and r['staff'] == 'NV001']
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính doanh thu nhân viên NV001 trong tháng 2/2026.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2026-02') and r['is_valid'] and r['staff'] == 'NV001')"
        execution_result = f"Revenue NV001 T2/2026: {ans}"

    # Q30: q_6a52cddced60
    elif qid == 'q_6a52cddced60':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-08') and r['is_valid'] and (r['sku'] == 'SP0015' or r['name'].lower() == 'sụn gà rang muối')]
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính doanh thu của món 'Sụn gà rang muối' (SP0015) trong tháng 8/2026.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2026-08') and r['is_valid'] and r['sku'] == 'SP0015')"
        execution_result = f"Revenue Sụn gà rang muối T8/2026: {ans}"

    # Q31: q_6b6025944b9d
    elif qid == 'q_6b6025944b9d':
        rows = [r for r in hd_as_of if r['date'].startswith('2025-07') and r['is_valid'] and (r['sku'] == 'SP0035' or r['name'].lower() == 'trứng chiên thịt bằm')]
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính doanh thu của món 'Trứng chiên thịt bằm' (SP0035) trong tháng 7/2025.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2025-07') and r['is_valid'] and r['sku'] == 'SP0035')"
        execution_result = f"Revenue Trứng chiên thịt bằm T7/2025: {ans}"

    # Q32: q_6b9c81934530
    elif qid == 'q_6b9c81934530':
        rows = [r for r in hd_as_of if r['date'].startswith('2025-10') and r['is_valid']]
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính tổng doanh thu quán trong tháng 10/2025.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2025-10') and r['is_valid'])"
        execution_result = f"Revenue T10/2025: {ans}"

    # Q33: q_75f74a3060c8
    elif qid == 'q_75f74a3060c8':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-02') and r['is_valid']]
        rev = sum(r['thanh_tien'] for r in rows)
        bills = set(r['bill'] for r in rows)
        aov = rev / len(bills)
        ans = round_half_up_int(aov)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính giá trị trung bình một đơn trong tháng 2/2026.",
            f"Tổng doanh thu: {rev:,.0f} VND. Tổng số đơn hợp lệ: {len(bills)}.",
            f"Giá trị trung bình = {rev} / {len(bills)} = {aov:.2f} VND, làm tròn: {ans} VND."
        ])
        code_snippet = "round_half_up_int(rev / len(bills))"
        execution_result = f"AOV T2/2026: {ans}"

    # Q34: q_77085d36e011
    elif qid == 'q_77085d36e011':
        inv_val = sum(item['ton_cuoi'] * item['gia_von'] for item in danh_muc.values() if item['ton_cuoi'] and item['ton_cuoi'] > 0)
        ans = round_half_up_int(inv_val)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính giá trị hàng tồn kho cuối ngày 19/09/2026 theo giá vốn.",
            "Theo rulebook §5 dòng 80: giá trị tồn kho = tồn hết hôm nay của từng mặt hàng nhân giá vốn một đơn vị cơ bản ghi trong danh mục hàng.",
            f"Tổng giá trị tồn kho: {ans} VND."
        ])
        code_snippet = "sum(item['ton_cuoi'] * item['gia_von'] for item in danh_muc.values() if item['ton_cuoi'] > 0)"
        execution_result = f"Inventory value: {ans}"

    # Q35: q_791de98789d5
    elif qid == 'q_791de98789d5':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-07') and r['is_valid']]
        staff_rev = defaultdict(float)
        for r in rows:
            staff_rev[r['staff']] += r['thanh_tien']
        sorted_s = sorted(staff_rev.items(), key=lambda x: (-x[1], x[0]))
        ans = sorted_s[0][0]
        ans_type = 'string'
        reasoning_steps.extend([
            "Xác định nhân viên bán giỏi nhất tháng 7/2026 theo doanh thu (§3 dòng 52).",
            f"Doanh thu các nhân viên: {[ (s, round(v)) for s, v in sorted_s ]}.",
            f"Nhân viên cao nhất: {ans}."
        ])
        code_snippet = "sorted(staff_rev.items(), key=lambda x: (-x[1], x[0]))[0][0]"
        execution_result = f"Best staff T7/2026: {ans}"

    # Q36: q_79a79df3f048
    elif qid == 'q_79a79df3f048':
        rev_t8 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2025-08') and r['is_valid'])
        rev_t7 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2025-07') and r['is_valid'])
        pct = ((rev_t8 - rev_t7) / rev_t7) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính phần trăm thay đổi doanh thu tháng 8/2025 so với tháng trước (tháng 7/2025).",
            f"Doanh thu T8/2025: {rev_t8:,.0f} VND. Doanh thu T7/2025: {rev_t7:,.0f} VND.",
            f"Phần trăm thay đổi = ((rev_t8 - rev_t7) / rev_t7) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "((rev_t8 - rev_t7) / rev_t7) * 100"
        execution_result = f"Growth T8/2025 vs T7/2025: {ans}%"

    # Q37: q_8103cddd9040
    elif qid == 'q_8103cddd9040':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-08') and r['is_valid'] and not r['is_service_fee']]
        item_qty = defaultdict(float)
        item_sku_map = {}
        for r in rows:
            sku = r['sku']
            item_qty[sku] += r['sl_le']
            if sku not in item_sku_map:
                item_sku_map[sku] = danh_muc[sku]['name'] if sku in danh_muc else r['name']
        sorted_items = sorted(item_qty.items(), key=lambda x: (-x[1], x[0]))
        ans = [item_sku_map[sku] for sku, q_val in sorted_items[:3]]
        ans_type = 'list'
        reasoning_steps.extend([
            "Tìm top 3 món bán chạy nhất tháng 8/2026.",
            "Theo rulebook §3 dòng 46 & 48: bán chạy xếp theo số lượng quy về đơn vị cơ bản (sl_le), bỏ đơn huỷ/trả, bỏ dòng Phí phục vụ.",
            f"Top 3 món: {ans}."
        ])
        code_snippet = "[item_sku_map[sku] for sku, q_val in sorted(item_qty.items(), key=lambda x: (-x[1], x[0]))[:3]]"
        execution_result = f"Top 3 best sellers T8/2026: {ans}"

    # Q38: q_859861209455
    elif qid == 'q_859861209455':
        nh_t8 = [r for r in nhap_hang if r['date'].startswith('2026-08') and r['status'] != 'Đã hủy']
        total_nh = sum(r['thanh_tien'] for r in nh_t8)
        ans = round_half_up_int(total_nh)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính tiền cất hàng (nhập hàng) trong tháng 8/2026.",
            "Tổng tiền các dòng nhập trong tháng 8/2026 (bỏ phiếu huỷ).",
            f"Tổng tiền nhập: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in nhap_hang if r['date'].startswith('2026-08'))"
        execution_result = f"Import money T8/2026: {ans}"

    # Q39: q_8818447349a6
    elif qid == 'q_8818447349a6':
        rows = [r for r in hd_as_of if '2026-09-01' <= r['date'] <= '2026-09-19' and r['is_valid']]
        rev_zalo = sum(r['thanh_tien'] for r in rows if r['source'] == 'zalo_oa')
        rev_store = sum(r['thanh_tien'] for r in rows if r['source'] == 'store')
        ans = [round_half_up_int(rev_zalo), round_half_up_int(rev_store)]
        ans_type = 'list'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. Tháng này tính từ 01/09/2026 đến hết {as_of}.",
            f"Doanh thu kênh Zalo OA: {round_half_up_int(rev_zalo)} VND. Doanh thu bán tại quầy (store): {round_half_up_int(rev_store)} VND.",
            f"Ghi dạng list theo thứ tự câu hỏi: {ans}."
        ])
        code_snippet = "[round_half_up_int(rev_zalo), round_half_up_int(rev_store)]"
        execution_result = f"Revenue Zalo OA and Store T9/2026: {ans}"

    # Q40: q_8ab2403c8c80
    elif qid == 'q_8ab2403c8c80':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-07') and r['is_valid']]
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính tổng doanh thu quán trong tháng 7/2026.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2026-07') and r['is_valid'])"
        execution_result = f"Revenue T7/2026: {ans}"

    # Q41: q_8ef70e6d70f8
    elif qid == 'q_8ef70e6d70f8':
        rows = [r for r in hd_as_of if r['date'].startswith('2025-05') and r['is_valid'] and not r['is_service_fee']]
        item_qty = defaultdict(float)
        item_sku_map = {}
        for r in rows:
            sku = r['sku']
            item_qty[sku] += r['sl_le']
            if sku not in item_sku_map:
                item_sku_map[sku] = danh_muc[sku]['name'] if sku in danh_muc else r['name']
        sorted_items = sorted(item_qty.items(), key=lambda x: (-x[1], x[0]))
        ans = [item_sku_map[sku] for sku, q_val in sorted_items[:3]]
        ans_type = 'list'
        reasoning_steps.extend([
            "Tìm top 3 món bán chạy nhất tháng 5/2025.",
            "Theo rulebook §3: xếp theo số lượng quy về đơn vị cơ bản (sl_le), bỏ đơn huỷ/trả, bỏ Phí phục vụ.",
            f"Top 3 món: {ans}."
        ])
        code_snippet = "[item_sku_map[sku] for sku, q_val in sorted(item_qty.items(), key=lambda x: (-x[1], x[0]))[:3]]"
        execution_result = f"Top 3 best sellers T5/2025: {ans}"

    # Q42: q_91368b04415b
    elif qid == 'q_91368b04415b':
        start_d, end_d = get_last_week_range(as_of)
        rows = [r for r in hd_as_of if start_d <= r['date'] <= end_d and r['is_valid']]
        rev_sang = sum(r['thanh_tien'] for r in rows if '06:00:00' <= r['time'] <= '13:59:59')
        rev_chieu = sum(r['thanh_tien'] for r in rows if '14:00:00' <= r['time'] <= '21:59:59')
        pct = ((rev_chieu - rev_sang) / rev_sang) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. Tuần trước tính từ thứ Hai đến Chủ nhật: {start_d} đến {end_d}.",
            f"Doanh thu ca chiều: {rev_chieu:,.0f} VND. Doanh thu ca sáng: {rev_sang:,.0f} VND.",
            "Theo rulebook §2 dòng 39: so ca chiều với ca sáng thì mốc là ca sáng.",
            f"Phần trăm chênh lệch = ((rev_chieu - rev_sang) / rev_sang) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "((rev_chieu - rev_sang) / rev_sang) * 100"
        execution_result = f"Shift growth last week ({start_d} to {end_d}): {ans}%"

    # Q43: q_980cef2c769c
    elif qid == 'q_980cef2c769c':
        rev_2026 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2026-06') and r['is_valid'])
        rev_2025 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2025-06') and r['is_valid'])
        pct = ((rev_2026 - rev_2025) / rev_2025) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính tăng trưởng doanh thu T6/2026 so với T6/2025.",
            f"Doanh thu T6/2026: {rev_2026:,.0f} VND. Doanh thu T6/2025: {rev_2025:,.0f} VND.",
            f"Tăng trưởng = ((rev_2026 - rev_2025) / rev_2025) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "((rev_2026 - rev_2025) / rev_2025) * 100"
        execution_result = f"Growth T6/2026 vs T6/2025: {ans}%"

    # Q44: q_99e67ed05dd8
    elif qid == 'q_99e67ed05dd8':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-07') and r['is_valid']]
        daily_rev = defaultdict(float)
        for r in rows:
            daily_rev[r['date']] += r['thanh_tien']
        sorted_d = sorted(daily_rev.items(), key=lambda x: (-x[1], x[0]))
        ans = sorted_d[0][0]
        ans_type = 'date'
        reasoning_steps.extend([
            "Tìm ngày có doanh thu cao nhất trong tháng 7/2026.",
            f"Ngày cao nhất là {ans} với doanh thu {sorted_d[0][1]:,.0f} VND."
        ])
        code_snippet = "sorted(daily_rev.items(), key=lambda x: (-x[1], x[0]))[0][0]"
        execution_result = f"Best revenue day T7/2026: {ans}"

    # Q45: q_99fba89f30fa
    elif qid == 'q_99fba89f30fa':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-06') and r['is_valid'] and r['staff'] == 'NV005']
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính doanh thu của nhân viên mã NV005 trong tháng 6/2026.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2026-06') and r['is_valid'] and r['staff'] == 'NV005')"
        execution_result = f"Revenue NV005 T6/2026: {ans}"

    # Q46: q_a2ed59a92ab8
    elif qid == 'q_a2ed59a92ab8':
        rows = [r for r in hd_as_of if r['date'] == as_of and r['is_valid']]
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. Tính tổng tiền bán (doanh thu) ngày hôm nay.",
            f"Doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'] == as_of and r['is_valid'])"
        execution_result = f"Revenue 2025-05-17: {ans}"

    # Q47: q_a6a66b57f28c
    elif qid == 'q_a6a66b57f28c':
        yesterday = '2026-07-11'
        lon_skus = set(sku for sku, item in danh_muc.items() if item['dvt'] == 'lon')
        rows = [r for r in hd_as_of if r['date'] == yesterday and r['is_valid'] and r['sku'] in lon_skus]
        ans = sum(r['sl_le'] for r in rows)
        ans_type = 'number'
        reasoning_steps.extend([
            f"as_of_date: {as_of}. Hôm qua là ngày {yesterday}.",
            "Tính tổng số lon bán ra quy về đơn vị cơ bản (lon) của các mặt hàng có đơn vị cơ bản là lon (§3 dòng 49).",
            f"Tổng số lon: {ans}."
        ])
        code_snippet = "sum(r['sl_le'] for r in hoa_don if r['date'] == '2026-07-11' and r['is_valid'] and r['sku'] in lon_skus)"
        execution_result = f"Total cans sold 2026-07-11: {ans}"

    # Q48: q_a7dd46bc4b38
    elif qid == 'q_a7dd46bc4b38':
        rows = [r for r in hd_as_of if r['date'].startswith('2025-07') and r['is_valid'] and not r['is_service_fee']]
        item_bills = defaultdict(set)
        item_sku_map = {}
        for r in rows:
            sku = r['sku']
            item_bills[sku].add(r['bill'])
            if sku not in item_sku_map:
                item_sku_map[sku] = danh_muc[sku]['name'] if sku in danh_muc else r['name']
        sorted_items = sorted(item_bills.items(), key=lambda x: (-len(x[1]), x[0]))
        ans = item_sku_map[sorted_items[0][0]]
        ans_type = 'string'
        reasoning_steps.extend([
            "Tìm mặt hàng được khách ưa chuộng nhất tháng 7/2025.",
            "Theo rulebook §3 dòng 57: mặt hàng ưa chuộng nhất là mặt hàng có mặt trong nhiều đơn nhất trong kỳ (bỏ đơn huỷ/trả, bỏ Phí phục vụ).",
            f"Mặt hàng đứng đầu: {ans} ({len(sorted_items[0][1])} đơn)."
        ])
        code_snippet = "item_sku_map[sorted(item_bills.items(), key=lambda x: (-len(x[1]), x[0]))[0][0]]"
        execution_result = f"Most popular item T7/2025: {ans}"

    # Q49: q_a9f96bee3fa4
    elif qid == 'q_a9f96bee3fa4':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-06') and r['is_valid'] and r['cust_group'] == 'thân thiết']
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính tổng doanh thu từ khách hàng nhóm thân thiết trong tháng 6/2026.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2026-06') and r['is_valid'] and r['cust_group'] == 'thân thiết')"
        execution_result = f"Revenue thân thiết T6/2026: {ans}"

    # Q50: q_af0446a26a67
    elif qid == 'q_af0446a26a67':
        rows = [r for r in hd_as_of if r['date'].startswith('2025-11') and r['is_valid']]
        rev = sum(r['thanh_tien'] for r in rows)
        bills = set(r['bill'] for r in rows)
        aov = rev / len(bills)
        ans = round_half_up_int(aov)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính giá trị trung bình một đơn trong tháng 11/2025.",
            f"Tổng doanh thu: {rev:,.0f} VND. Tổng số đơn: {len(bills)}.",
            f"Bình quân = {rev} / {len(bills)} = {aov:.2f} VND, làm tròn: {ans} VND."
        ])
        code_snippet = "round_half_up_int(rev / len(bills))"
        execution_result = f"AOV T11/2025: {ans}"

    # Q51: q_b3a65abd54c2
    elif qid == 'q_b3a65abd54c2':
        rows = [r for r in hd_as_of if '2026-01-01' <= r['date'] <= '2026-03-31' and r['is_valid']]
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính tổng doanh thu quán trong Quý 1/2026 (01/01/2026 đến 31/03/2026).",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if '2026-01-01' <= r['date'] <= '2026-03-31' and r['is_valid'])"
        execution_result = f"Revenue Q1/2026: {ans}"

    # Q52: q_b70a59e2e970
    elif qid == 'q_b70a59e2e970':
        month_rows = [r for r in hd_as_of if r['date'].startswith('2025-10')]
        all_bills = set(r['bill'] for r in month_rows)
        cancelled_bills = set(r['bill'] for r in month_rows if r['is_cancelled'])
        pct = (len(cancelled_bills) / len(all_bills)) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính tỉ lệ đơn bị huỷ trong tháng 10/2025.",
            f"Số đơn huỷ: {len(cancelled_bills)}. Tổng số đơn: {len(all_bills)}.",
            f"Tỉ lệ = ({len(cancelled_bills)} / {len(all_bills)}) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "(len(cancelled_bills) / len(all_bills)) * 100"
        execution_result = f"Cancellation rate T10/2025: {ans}%"

    # Q53: q_be3f968523bf
    elif qid == 'q_be3f968523bf':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-06') and r['is_valid']]
        bills_sang = set(r['bill'] for r in rows if '06:00:00' <= r['time'] <= '13:59:59')
        bills_chieu = set(r['bill'] for r in rows if '14:00:00' <= r['time'] <= '21:59:59')
        cnt_sang = len(bills_sang)
        cnt_chieu = len(bills_chieu)
        pct = ((cnt_chieu - cnt_sang) / cnt_sang) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính phần trăm chênh lệch số đơn ca chiều so với ca sáng trong tháng 6/2026.",
            f"Số đơn ca chiều: {cnt_chieu}. Số đơn ca sáng: {cnt_sang}.",
            "Theo rulebook §2 dòng 39: so ca chiều với ca sáng thì mốc là ca sáng.",
            f"Phần trăm chênh lệch = (({cnt_chieu} - {cnt_sang}) / {cnt_sang}) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "((cnt_chieu - cnt_sang) / cnt_sang) * 100"
        execution_result = f"Order count shift diff T6/2026: {ans}%"

    # Q54: q_d0c41c37777e
    elif qid == 'q_d0c41c37777e':
        cx_skus = set(sku for sku, item in danh_muc.items() if item['nhom'] == 'chiên xào' and item['dvt'] == 'đĩa')
        rows = [r for r in hd_as_of if r['date'].startswith('2026-01') and r['is_valid'] and r['sku'] in cx_skus]
        ans = sum(r['sl_le'] for r in rows)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính tổng số đĩa nhóm chiên xào bán được trong tháng 1/2026 quy về đơn vị cơ bản (đĩa).",
            f"Tổng số đĩa: {ans}."
        ])
        code_snippet = "sum(r['sl_le'] for r in hoa_don if r['date'].startswith('2026-01') and r['is_valid'] and r['sku'] in cx_skus)"
        execution_result = f"Total plates chiên xào T1/2026: {ans}"

    # Q55: q_d547526c4d5d
    elif qid == 'q_d547526c4d5d':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-01') and r['is_valid']]
        staff_rev = defaultdict(float)
        for r in rows:
            staff_rev[r['staff']] += r['thanh_tien']
        sorted_s = sorted(staff_rev.items(), key=lambda x: (-x[1], x[0]))
        ans = sorted_s[0][0]
        ans_type = 'string'
        reasoning_steps.extend([
            "Xác định nhân viên bán được nhiều tiền nhất tháng 1/2026 theo doanh thu.",
            f"Doanh thu các nhân viên: {[ (s, round(v)) for s, v in sorted_s ]}.",
            f"Nhân viên cao nhất: {ans}."
        ])
        code_snippet = "sorted(staff_rev.items(), key=lambda x: (-x[1], x[0]))[0][0]"
        execution_result = f"Best staff T1/2026: {ans}"

    # Q56: q_d75952be2f51
    elif qid == 'q_d75952be2f51':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-05') and r['is_valid']]
        rev = sum(r['thanh_tien'] for r in rows)
        ans = round_half_up_int(rev)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính tổng doanh thu quán trong tháng 5/2026.",
            f"Tổng doanh thu: {ans} VND."
        ])
        code_snippet = "sum(r['thanh_tien'] for r in hoa_don if r['date'].startswith('2026-05') and r['is_valid'])"
        execution_result = f"Revenue T5/2026: {ans}"

    # Q57: q_e2e4e0639619
    elif qid == 'q_e2e4e0639619':
        ans = None
        ans_type = 'unanswerable'
        reasoning_steps.extend([
            "Câu hỏi hỏi sản phẩm nào ngon nhất trong tháng 11/2025.",
            "Theo rulebook §7: 'Thông tin file không ghi thì không suy ra từ cột khác, trừ khi rulebook ghi cách lấy.'",
            "Dữ liệu phần mềm bán hàng quán ăn không lưu trữ thông tin, đánh giá hay tiêu chí về 'độ ngon' của sản phẩm.",
            "Do đó câu hỏi không thể trả lời được từ dữ liệu phát hành."
        ])
        code_snippet = '{"type": "unanswerable", "reason": "Dữ liệu không có thông tin đánh giá độ ngon của món ăn."}'
        execution_result = "Unanswerable: No taste/deliciousness data"

    # Q58: q_e2f1ef732951
    elif qid == 'q_e2f1ef732951':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-08') and r['is_valid']]
        rev = sum(r['thanh_tien'] for r in rows)
        bills = set(r['bill'] for r in rows)
        aov = rev / len(bills)
        ans = round_half_up_int(aov)
        ans_type = 'number'
        reasoning_steps.extend([
            "Tính giá trị trung bình một đơn trong tháng 8/2026.",
            f"Tổng doanh thu: {rev:,.0f} VND. Tổng số đơn: {len(bills)}.",
            f"Bình quân = {rev} / {len(bills)} = {aov:.2f} VND, làm tròn: {ans} VND."
        ])
        code_snippet = "round_half_up_int(rev / len(bills))"
        execution_result = f"AOV T8/2026: {ans}"

    # Q59: q_e322d691b4be
    elif qid == 'q_e322d691b4be':
        rev_2026 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2026-02') and r['is_valid'])
        rev_2025 = sum(r['thanh_tien'] for r in hd_as_of if r['date'].startswith('2025-02') and r['is_valid'])
        pct = ((rev_2026 - rev_2025) / rev_2025) * 100
        ans = round_half_up_2dec(pct)
        ans_type = 'percent'
        reasoning_steps.extend([
            "Tính tăng trưởng doanh thu T2/2026 so với T2/2025.",
            f"Doanh thu T2/2026: {rev_2026:,.0f} VND. Doanh thu T2/2025: {rev_2025:,.0f} VND.",
            f"Tăng trưởng = ((rev_2026 - rev_2025) / rev_2025) * 100 = {pct:.4f}%, làm tròn: {ans}."
        ])
        code_snippet = "((rev_2026 - rev_2025) / rev_2025) * 100"
        execution_result = f"Growth T2/2026 vs T2/2025: {ans}%"

    # Q60: q_e6ccb4744594
    elif qid == 'q_e6ccb4744594':
        rows = [r for r in hd_as_of if r['date'].startswith('2026-01') and r['is_valid']]
        daily_rev = defaultdict(float)
        for r in rows:
            daily_rev[r['date']] += r['thanh_tien']
        sorted_d = sorted(daily_rev.items(), key=lambda x: (-x[1], x[0]))
        ans = sorted_d[0][0]
        ans_type = 'date'
        reasoning_steps.extend([
            "Tìm ngày quán bán được nhiều tiền nhất trong tháng 1/2026.",
            f"Ngày cao nhất là {ans} với doanh thu {sorted_d[0][1]:,.0f} VND."
        ])
        code_snippet = "sorted(daily_rev.items(), key=lambda x: (-x[1], x[0]))[0][0]"
        execution_result = f"Best revenue day T1/2026: {ans}"

    # Build final_answer dict
    if ans_type == 'unanswerable':
        final_answer = {
            "id": qid,
            "type": "unanswerable",
            "reason": "Dữ liệu không có thông tin đánh giá độ ngon của món ăn."
        }
        sub_entry = {
            "id": qid,
            "type": "unanswerable",
            "reason": "Dữ liệu không có thông tin đánh giá độ ngon của món ăn."
        }
    else:
        final_answer = {
            "id": qid,
            "type": ans_type,
            "answer": ans
        }
        sub_entry = {
            "id": qid,
            "type": ans_type,
            "answer": ans
        }

    submission_entries.append(sub_entry)

    # Save log
    log_data = {
        "id": qid,
        "business_id": "dev_007",
        "question": text,
        "as_of_date": as_of,
        "reasoning": reasoning_steps,
        "generated_code": code_snippet,
        "execution_result": execution_result,
        "final_answer": final_answer
    }
    
    log_file_path = os.path.join(logs_dir, f"{qid}.json")
    with open(log_file_path, 'w', encoding='utf-8') as f:
        json.dump(log_data, f, ensure_ascii=False, indent=2)

print(f"Saved {len(questions)} log files to {logs_dir}.")

# Write submission files
sub_path_1 = os.path.join(submissions_dir, 'submission_dev007.jsonl')
with open(sub_path_1, 'w', encoding='utf-8') as f:
    for entry in submission_entries:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')
print(f"Written {len(submission_entries)} lines to {sub_path_1}")

sub_path_2 = os.path.join(submissions_dir, 'submission_dev_007.jsonl')
with open(sub_path_2, 'w', encoding='utf-8') as f:
    for entry in submission_entries:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')
print(f"Written {len(submission_entries)} lines to {sub_path_2}")
