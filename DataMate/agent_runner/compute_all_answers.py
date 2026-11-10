import sqlite3
import pandas as pd
import json
from datetime import datetime, date

db_path = "DataMate/databases/original/public_test/dev_012.sqlite"
conn = sqlite3.connect(db_path)

# Rates
rates = {
    'Hà Loan Đạt': 32,
    'Lương Chi Đức': 25,
    'Đoàn Bảo Phúc': 28,
    'Đàm Lan An': 33
}

def get_df(table_name):
    return pd.read_sql_query(f"SELECT * FROM '{table_name}'", conn)

def parse_model(xe_str):
    parts = xe_str.strip().split()
    return " ".join(parts[:-1])

def parse_plate(xe_str):
    parts = xe_str.strip().split()
    return parts[-1]

def normalize_model(m):
    ml = m.strip().lower()
    if ml in ['air blade', 'airblade', 'ab']:
        return 'Air Blade'
    if ml in ['wave alpha', 'alpha', 'wave α']:
        return 'Wave Alpha'
    if ml in ['wave rsx', 'rsx']:
        return 'Wave RSX'
    if ml in ['exciter', 'ex']:
        return 'Exciter'
    if ml in ['future', 'future 125']:
        return 'Future'
    if ml in ['lead']:
        return 'Lead'
    if ml in ['sh mode', 'shmode']:
        return 'SH Mode'
    if ml in ['sirius', 'sirius fi']:
        return 'Sirius'
    if ml in ['vario', 'vario 125']:
        return 'Vario'
    if ml in ['vision', 'vision 110']:
        return 'Vision'
    if ml in ['winner', 'winner x']:
        return 'Winner'
    if ml in ['grande']:
        return 'Grande'
    if ml in ['janus']:
        return 'Janus'
    return m

results = {}

# Q01: q_027f5441831d: Tháng 8/2025 thợ Đoàn Bảo Phúc lãnh bao nhiêu tiền huê hồng?
df_t8_2025 = get_df('SoSuaXe__T8_2025')
rev_dbp_t8_25 = df_t8_2025[df_t8_2025['Thợ'] == 'Đoàn Bảo Phúc']['Tiền'].sum()
com_dbp_t8_25 = round(rev_dbp_t8_25 * rates['Đoàn Bảo Phúc'] / 100.0)
results['q_027f5441831d'] = {'type': 'number', 'answer': int(com_dbp_t8_25), 'detail': f"rev={rev_dbp_t8_25}, rate={rates['Đoàn Bảo Phúc']}"}

# Q02: q_05cde771f4c3: Th2/2026 không tính xe quay lại bảo hành, bình quân 1 phiếu sửa hết bnhiu tiền?
df_t2_2026 = get_df('SoSuaXe__T2_2026')
paid_t2_26 = df_t2_2026[df_t2_2026['Tiền'] > 0]
avg_t2_26 = round(paid_t2_26['Tiền'].sum() / len(paid_t2_26))
results['q_05cde771f4c3'] = {'type': 'number', 'answer': int(avg_t2_26), 'detail': f"sum={paid_t2_26['Tiền'].sum()}, count={len(paid_t2_26)}"}

# Q03: q_06b7f437fcc4: Tho Dam Lan An thang nay lam duoc tong bao nhieu tien roi? (as_of: 2026-08-31)
df_t8_2026 = get_df('SoSuaXe__T8_2026')
rev_dla_t8_26 = df_t8_2026[(df_t8_2026['Thợ'] == 'Đàm Lan An') & (df_t8_2026['Ngày'] <= '2026-08-31')]['Tiền'].sum()
results['q_06b7f437fcc4'] = {'type': 'number', 'answer': int(rev_dla_t8_26)}

# Q04: q_07e2508ad671: check jum, shop mik thang nay bn chiec SH Mode khac nhau zo sua hen (as_of: 2026-08-31)
df_t8_2026['norm_model'] = df_t8_2026['Xe'].apply(lambda x: normalize_model(parse_model(x)))
df_t8_2026['plate'] = df_t8_2026['Xe'].apply(parse_plate)
sh_mode_plates = df_t8_2026[(df_t8_2026['norm_model'] == 'SH Mode') & (df_t8_2026['Ngày'] <= '2026-08-31')]['plate'].nunique()
results['q_07e2508ad671'] = {'type': 'number', 'answer': int(sh_mode_plates)}

# Q05: q_1205eaa6091a: Doanh thu T8/2025 so thang lien truoc, cao hay thap hon bao nhieu % nhi?
df_t7_2025 = get_df('SoSuaXe__T7_2025')
rev_t7_25 = df_t7_2025['Tiền'].sum()
rev_t8_25 = df_t8_2025['Tiền'].sum()
pct_t8_25 = round((rev_t8_25 - rev_t7_25) / rev_t7_25 * 100.0, 2)
results['q_1205eaa6091a'] = {'type': 'percent', 'answer': float(pct_t8_25), 'detail': f"t7={rev_t7_25}, t8={rev_t8_25}"}

# Q06: q_1c0046277ff9: Bảng hoa hồng thợ th7/2026, ai nhiều tiền thì xếp lên trên nghe.
df_t7_2026 = get_df('SoSuaXe__T7_2026')
table_q6 = []
for tho, rate in rates.items():
    rev = df_t7_2026[df_t7_2026['Thợ'] == tho]['Tiền'].sum()
    com = int(round(rev * rate / 100.0))
    table_q6.append((tho, com))
table_q6.sort(key=lambda x: (-x[1], x[0]))
results['q_1c0046277ff9'] = {'type': 'table', 'answer': {'columns': ['tho', 'hoa_hong'], 'rows': [[x[0], x[1]] for x in table_q6]}}

# Q07: q_20b7bbf203c7: Hoa hồng từng thợ th 3/26, cho bảng xếp tiền giảm dần nghe?
df_t3_2026 = get_df('SoSuaXe__T3_2026')
table_q7 = []
for tho, rate in rates.items():
    rev = df_t3_2026[df_t3_2026['Thợ'] == tho]['Tiền'].sum()
    com = int(round(rev * rate / 100.0))
    table_q7.append((tho, com))
table_q7.sort(key=lambda x: (-x[1], x[0]))
results['q_20b7bbf203c7'] = {'type': 'table', 'answer': {'columns': ['tho', 'hoa_hong'], 'rows': [[x[0], x[1]] for x in table_q7]}}

# Q08: q_2536e243a16c: Quý 2/2026 tổng dthu bnhiu rứa?
df_t4_2026 = get_df('SoSuaXe__T4_2026')
df_t5_2026 = get_df('SoSuaXe__T5_2026')
df_t6_2026 = get_df('SoSuaXe__T6_2026')
rev_q2_26 = df_t4_2026['Tiền'].sum() + df_t5_2026['Tiền'].sum() + df_t6_2026['Tiền'].sum()
results['q_2536e243a16c'] = {'type': 'number', 'answer': int(rev_q2_26)}

# Q09: q_2e00e336cad2: Tháng ni đếm phiếu sửa xe được mấy phiếu? (as_of: 2026-08-31)
count_t8_26 = len(df_t8_2026[df_t8_2026['Ngày'] <= '2026-08-31'])
results['q_2e00e336cad2'] = {'type': 'number', 'answer': int(count_t8_26)}

# Q10: q_31cad30c7e96: Tổng dthu tháng 2/26 là bnhiu hè?
rev_t2_26 = df_t2_2026['Tiền'].sum()
results['q_31cad30c7e96'] = {'type': 'number', 'answer': int(rev_t2_26)}

# Q11: q_32733a8ce625: 10/2025 dòng xe mô đem lại nhiều tiền sửa nhất?
df_t10_2025 = get_df('SoSuaXe__T10_2025')
df_t10_2025['norm_model'] = df_t10_2025['Xe'].apply(lambda x: normalize_model(parse_model(x)))
top_model_t10_25 = df_t10_2025.groupby('norm_model')['Tiền'].sum().sort_values(ascending=False)
results['q_32733a8ce625'] = {'type': 'string', 'answer': str(top_model_t10_25.index[0]), 'detail': top_model_t10_25.to_dict()}

# Q12: q_33cb3a334a80: Tháng 8/2025 thợ Hà Loan Đạt mần được bao nhiêu lượt xe?
count_hld_t8_25 = len(df_t8_2025[df_t8_2025['Thợ'] == 'Hà Loan Đạt'])
results['q_33cb3a334a80'] = {'type': 'number', 'answer': int(count_hld_t8_25)}

# Q13: q_34a5b4766a27: Phiếu có thu tiền tháng 8 năm 2025 trung bình 1 phiếu bao nhiêu tiền hè?
paid_t8_25 = df_t8_2025[df_t8_2025['Tiền'] > 0]
avg_t8_25 = round(paid_t8_25['Tiền'].sum() / len(paid_t8_25))
results['q_34a5b4766a27'] = {'type': 'number', 'answer': int(avg_t8_25), 'detail': f"sum={paid_t8_25['Tiền'].sum()}, count={len(paid_t8_25)}"}

# Q14: q_35b891c4eebe: Trong tháng 3/2026, ai là thợ nhiệt tình nhất?
results['q_35b891c4eebe'] = {'type': 'unanswerable', 'reason': 'Dữ liệu không có thông tin hay tiêu chí đánh giá thợ nhiệt tình nhất.'}

# Q15: q_36edc7d2e347: Th3/2026 thợ mô làm nhiều lựơt xe nhất?
top_tickets_t3_26 = df_t3_2026['Thợ'].value_counts().index[0]
results['q_36edc7d2e347'] = {'type': 'string', 'answer': str(top_tickets_t3_26), 'detail': df_t3_2026['Thợ'].value_counts().to_dict()}

# Q16: q_3da612131082: Th2/2026 thợ mô hoa hồng cao nhất?
com_t2_26 = {}
for tho, rate in rates.items():
    rev = df_t2_2026[df_t2_2026['Thợ'] == tho]['Tiền'].sum()
    com_t2_26[tho] = round(rev * rate / 100.0)
top_com_t2_26 = sorted(com_t2_26.items(), key=lambda x: (-x[1], x[0]))[0][0]
results['q_3da612131082'] = {'type': 'string', 'answer': str(top_com_t2_26), 'detail': com_t2_26}

# Q17: q_3e6a7564332d: Ngày nào trong tháng 10 năm 2025 tiệm bán được nhiều tiền nhất?
day_t10_25 = df_t10_2025.groupby('Ngày')['Tiền'].sum().sort_values(ascending=False).index[0]
results['q_3e6a7564332d'] = {'type': 'date', 'answer': str(day_t10_25)}

# Q18: q_4067c5f50ef7: Th2/2026 tiệm lên bnhiu phiếu sửa xe?
count_t2_26 = len(df_t2_2026)
results['q_4067c5f50ef7'] = {'type': 'number', 'answer': int(count_t2_26)}

# Q19: q_40a6843b2c37: (as_of: 2025-11-06) Tong tien ban hang hom qua? -> 2025-11-05
df_t11_2025 = get_df('SoSuaXe__T11_2025')
rev_yesterday_q19 = df_t11_2025[df_t11_2025['Ngày'] == '2025-11-05']['Tiền'].sum()
results['q_40a6843b2c37'] = {'type': 'number', 'answer': int(rev_yesterday_q19)}

# Q20: q_4375c623b7c7: Trong tháng 1, ngày mà tiệm bán ra nhiều tiền nhất là ngày nào nhỉ? (as_of: 2026-08-31 -> 2026-01)
df_t1_2026 = get_df('SoSuaXe__T1_2026')
day_t1_26 = df_t1_2026.groupby('Ngày')['Tiền'].sum().sort_values(ascending=False).index[0]
results['q_4375c623b7c7'] = {'type': 'date', 'answer': str(day_t1_26)}

# Q21: q_4d15340145ad: T8/2026 ngay nao ban duoc nhieu tien nhat?
day_t8_26 = df_t8_2026[df_t8_2026['Ngày'] <= '2026-08-31'].groupby('Ngày')['Tiền'].sum().sort_values(ascending=False).index[0]
results['q_4d15340145ad'] = {'type': 'date', 'answer': str(day_t8_26)}

# Q22: q_4e280a1755de: Lượt xe sửa điện tháng 8/25 bnhiu?
# Rule: "Sửa điện không gồm thay bóng đèn, thay ắc quy. Phiếu bảo hành không tính là lượt làm việc đó."
def is_sua_dien(lam_gi, tien):
    if tien == 0:
        return False
    lg = str(lam_gi).lower()
    items = [x.strip() for x in lg.replace('+', ',').replace(';', ',').split(',')]
    for it in items:
        if it in ['sửa điện', 'làm điện']:
            return True
    return False

df_t8_2025['is_dien'] = df_t8_2025.apply(lambda r: is_sua_dien(r['Làm_gì'], r['Tiền']), axis=1)
count_dien_t8_25 = df_t8_2025['is_dien'].sum()
results['q_4e280a1755de'] = {'type': 'number', 'answer': int(count_dien_t8_25)}

# Q23: q_508b7320c153: Trong quý 3 năm 2025, doanh thu của cửa hàng được bao nhiêu tiền?
df_t9_2025 = get_df('SoSuaXe__T9_2025')
rev_q3_25 = df_t7_2025['Tiền'].sum() + df_t8_2025['Tiền'].sum() + df_t9_2025['Tiền'].sum()
results['q_508b7320c153'] = {'type': 'number', 'answer': int(rev_q3_25)}

# Q24: q_569dcd86abb4: Th3/2026 trung bình mỗi thứ Tư tiệm xửa mấy nượt xe?
# March 2026 has 31 days. Day 1 is Sunday.
# Wednesdays in Mar 2026: 4, 11, 18, 25 (4 Wednesdays).
df_t3_2026['weekday'] = pd.to_datetime(df_t3_2026['Ngày']).dt.weekday # Mon=0, Tue=1, Wed=2
wed_t3_26 = df_t3_2026[df_t3_2026['weekday'] == 2]
avg_wed_t3_26 = round(len(wed_t3_26) / 4.0, 2)
results['q_569dcd86abb4'] = {'type': 'number', 'answer': float(avg_wed_t3_26), 'detail': f"wed_tickets={len(wed_t3_26)}, num_wed=4"}

# Q25: q_5ec7806c7f29: Trong tháng 1/2026, bao nhiêu xe Air Blade khác nhau vào tiệm?
df_t1_2026['norm_model'] = df_t1_2026['Xe'].apply(lambda x: normalize_model(parse_model(x)))
df_t1_2026['plate'] = df_t1_2026['Xe'].apply(parse_plate)
ab_plates_t1_26 = df_t1_2026[df_t1_2026['norm_model'] == 'Air Blade']['plate'].nunique()
results['q_5ec7806c7f29'] = {'type': 'number', 'answer': int(ab_plates_t1_26)}

# Q26: q_6b5bd6d88cc7: Quý 4/2025 phiếu bảo hành chiếm bnhiu % số phiếu thu tiền rứa?
# Q4/2025: T10, T11, T12 / 2025
df_t12_2025 = get_df('SoSuaXe__T12_2025')
q4_all = pd.concat([df_t10_2025, df_t11_2025, df_t12_2025], ignore_index=True)
bh_q4_25 = len(q4_all[q4_all['Tiền'] == 0])
paid_q4_25 = len(q4_all[q4_all['Tiền'] > 0])
pct_bh_q4_25 = round(bh_q4_25 / paid_q4_25 * 100.0, 2)
results['q_6b5bd6d88cc7'] = {'type': 'percent', 'answer': float(pct_bh_q4_25), 'detail': f"bh={bh_q4_25}, paid={paid_q4_25}"}

# Q27: q_78126a171991: (as_of: 2025-10-17) Doanh thu bữa ni của tiệm được bao nhiêu?
rev_today_q27 = df_t10_2025[df_t10_2025['Ngày'] == '2025-10-17']['Tiền'].sum()
results['q_78126a171991'] = {'type': 'number', 'answer': int(rev_today_q27)}

# Q28: q_79b2abb21862: (as_of: 2025-10-05) Hôm qua tiệm thu về bao nhiêu doanh thu? -> 2025-10-04
rev_yesterday_q28 = df_t10_2025[df_t10_2025['Ngày'] == '2025-10-04']['Tiền'].sum()
results['q_79b2abb21862'] = {'type': 'number', 'answer': int(rev_yesterday_q28)}

# Q29: q_7de8d58e315c: Tháng 9/2025 tiệm thay dầu láp cho bao nhiêu lượt xe?
def is_thay_dau_lap(lam_gi, tien):
    if tien == 0:
        return False
    lg = str(lam_gi).lower()
    items = [x.strip() for x in lg.replace('+', ',').replace(';', ',').split(',')]
    for it in items:
        if it in ['láp', 'nhớt láp', 'thay nhớt láp', 'nhớt hộp số']:
            return True
    return False

def is_thay_dau_lap_strict(lam_gi, tien):
    if tien == 0:
        return False
    lg = str(lam_gi).lower()
    items = [x.strip() for x in lg.replace('+', ',').replace(';', ',').split(',')]
    for it in items:
        if it in ['láp', 'nhớt láp', 'thay nhớt láp']:
            return True
    return False

df_t9_2025['is_lap_all'] = df_t9_2025.apply(lambda r: is_thay_dau_lap(r['Làm_gì'], r['Tiền']), axis=1)
df_t9_2025['is_lap_strict'] = df_t9_2025.apply(lambda r: is_thay_dau_lap_strict(r['Làm_gì'], r['Tiền']), axis=1)
results['q_7de8d58e315c'] = {'type': 'number', 'answer_all': int(df_t9_2025['is_lap_all'].sum()), 'answer_strict': int(df_t9_2025['is_lap_strict'].sum())}

# Q30: q_7f91e434b0fc: Tháng 10 năm 2025 có mấy chiếc xe vô sửa từ 2 lần trở lênn?
df_t10_2025['plate'] = df_t10_2025['Xe'].apply(parse_plate)
paid_plates_t10_25 = df_t10_2025[df_t10_2025['Tiền'] > 0]['plate'].value_counts()
loyal_t10_25 = len(paid_plates_t10_25[paid_plates_t10_25 >= 2])
results['q_7f91e434b0fc'] = {'type': 'number', 'answer': int(loyal_t10_25)}

# Q31: q_82711851c76a: Tháng 5 năm 2026 thợ Đoàn Bảo Phúc sửa được nhiêu lượt xe hè?
count_dbp_t5_26 = len(df_t5_2026[df_t5_2026['Thợ'] == 'Đoàn Bảo Phúc'])
results['q_82711851c76a'] = {'type': 'number', 'answer': int(count_dbp_t5_26)}

# Q32: q_8ce765944937: ê, kac ngay thứ 3 thang nay trung binh 1 ngay kó bnhiu luot xe zô shop mik z nè 📊 (as_of: 2026-08-31)
# August 2026: 31 days. Day 1 is Saturday.
# Tuesdays in Aug 2026: 4, 11, 18, 25 (4 Tuesdays).
df_t8_2026['weekday'] = pd.to_datetime(df_t8_2026['Ngày']).dt.weekday # Mon=0, Tue=1
tue_t8_26 = df_t8_2026[(df_t8_2026['weekday'] == 1) & (df_t8_2026['Ngày'] <= '2026-08-31')]
avg_tue_t8_26 = round(len(tue_t8_26) / 4.0, 2)
results['q_8ce765944937'] = {'type': 'number', 'answer': float(avg_tue_t8_26), 'detail': f"tue_tickets={len(tue_t8_26)}, num_tue=4"}

# Q33: q_99f979b5d0b4: So với tháng trước đó, 7/2026 dthu lên hay xuống mấy %?
rev_t6_26 = df_t6_2026['Tiền'].sum()
rev_t7_26 = df_t7_2026['Tiền'].sum()
pct_t7_26 = round((rev_t7_26 - rev_t6_26) / rev_t6_26 * 100.0, 2)
results['q_99f979b5d0b4'] = {'type': 'percent', 'answer': float(pct_t7_26), 'detail': f"t6={rev_t6_26}, t7={rev_t7_26}"}

# Q34: q_9f2824253517: xem júp mik nha, tháng này thợ Đàm Lan An làm đc mí phiếu sửa xe hen (as_of: 2026-08-31)
count_dla_t8_26 = len(df_t8_2026[(df_t8_2026['Thợ'] == 'Đàm Lan An') & (df_t8_2026['Ngày'] <= '2026-08-31')])
results['q_9f2824253517'] = {'type': 'number', 'answer': int(count_dla_t8_26)}

# Q35: q_a225dc12182c: Trong tháng 9/2025, ai là thợ chăm chỉ nhất?
work_days_t9_25 = df_t9_2025.groupby('Thợ')['Ngày'].nunique().sort_values(ascending=False)
results['q_a225dc12182c'] = {'type': 'string', 'answer': str(work_days_t9_25.index[0]), 'detail': work_days_t9_25.to_dict()}

# Q36: q_ad512cd0cb75: 3/26 thợ mô làm ra nhiều tiền nhất rứa?
top_rev_t3_26 = df_t3_2026.groupby('Thợ')['Tiền'].sum().sort_values(ascending=False).index[0]
results['q_ad512cd0cb75'] = {'type': 'string', 'answer': str(top_rev_t3_26), 'detail': df_t3_2026.groupby('Thợ')['Tiền'].sum().to_dict()}

# Q37: q_b127103da0d2: Luong Chi Duc thang 4/26 ban tong cong bnhiu tien?
rev_lcd_t4_26 = df_t4_2026[df_t4_2026['Thợ'] == 'Lương Chi Đức']['Tiền'].sum()
results['q_b127103da0d2'] = {'type': 'number', 'answer': int(rev_lcd_t4_26)}

# Q38: q_b3059f66db30: Thợ nhận nhiều phiếu sửa nhất tháng ni là ai rứa? (as_of: 2026-08-31)
top_tickets_t8_26 = df_t8_2026[df_t8_2026['Ngày'] <= '2026-08-31']['Thợ'].value_counts().index[0]
results['q_b3059f66db30'] = {'type': 'string', 'answer': str(top_tickets_t8_26), 'detail': df_t8_2026['Thợ'].value_counts().to_dict()}

# Q39: q_b342fe1e1211: Th4/2026 thợ nào làm ra dthu cao nhất?
top_rev_t4_26 = df_t4_2026.groupby('Thợ')['Tiền'].sum().sort_values(ascending=False).index[0]
results['q_b342fe1e1211'] = {'type': 'string', 'answer': str(top_rev_t4_26), 'detail': df_t4_2026.groupby('Thợ')['Tiền'].sum().to_dict()}

# Q40: q_b6d750b9ba50: Có bao nhiêu chiếc xe Wave Alpha được mang tới sửa tháng 12/2025, mỗi xe tính một lần?
df_t12_2025['norm_model'] = df_t12_2025['Xe'].apply(lambda x: normalize_model(parse_model(x)))
df_t12_2025['plate'] = df_t12_2025['Xe'].apply(parse_plate)
wa_plates_t12_25 = df_t12_2025[df_t12_2025['norm_model'] == 'Wave Alpha']['plate'].nunique()
results['q_b6d750b9ba50'] = {'type': 'number', 'answer': int(wa_plates_t12_25)}

# Q41: q_c3158f13ca1c: Th9/2025 đến hết th11/2025 tiệm có bnhiu xe khách quen, tức xe vô sửa từ 2 lần trở lên z?
period_df = pd.concat([df_t9_2025, df_t10_2025, df_t11_2025], ignore_index=True)
period_df['plate'] = period_df['Xe'].apply(parse_plate)
paid_period = period_df[period_df['Tiền'] > 0]['plate'].value_counts()
loyal_period = len(paid_period[paid_period >= 2])
results['q_c3158f13ca1c'] = {'type': 'number', 'answer': int(loyal_period)}

# Q42: q_c38425d8aec8: Tháng ni bnhiu phiếu sửa có vá ruột xe rứa? (as_of: 2026-08-31)
def is_va_ruot(lam_gi, tien):
    if tien == 0:
        return False
    lg = str(lam_gi).lower()
    items = [x.strip() for x in lg.replace('+', ',').replace(';', ',').split(',')]
    for it in items:
        if it == 'vá ruột':
            return True
    return False

def is_va_all(lam_gi, tien):
    if tien == 0:
        return False
    lg = str(lam_gi).lower()
    items = [x.strip() for x in lg.replace('+', ',').replace(';', ',').split(',')]
    for it in items:
        if it in ['vá', 'vá xe', 'vá ruột']:
            return True
    return False

df_t8_2026['is_va_ruot'] = df_t8_2026.apply(lambda r: is_va_ruot(r['Làm_gì'], r['Tiền']), axis=1)
df_t8_2026['is_va_all'] = df_t8_2026.apply(lambda r: is_va_all(r['Làm_gì'], r['Tiền']), axis=1)
results['q_c38425d8aec8'] = {'type': 'number', 'answer_strict_va_ruot': int(df_t8_2026['is_va_ruot'].sum()), 'answer_all_va': int(df_t8_2026['is_va_all'].sum())}

# Q43: q_c69505022fd3: e ơi cko a xin cái bảng tien hoa hồng kua mọi thợ th11/2025 nha, xep tu cao xuong thap
table_q43 = []
for tho, rate in rates.items():
    rev = df_t11_2025[df_t11_2025['Thợ'] == tho]['Tiền'].sum()
    com = int(round(rev * rate / 100.0))
    table_q43.append((tho, com))
table_q43.sort(key=lambda x: (-x[1], x[0]))
results['q_c69505022fd3'] = {'type': 'table', 'answer': {'columns': ['tho', 'hoa_hong'], 'rows': [[x[0], x[1]] for x in table_q43]}}

# Q44: q_c803650fe803: Quý 2/2026 bnhiu nượt xe quay lại bảo hành?
q2_all = pd.concat([df_t4_2026, df_t5_2026, df_t6_2026], ignore_index=True)
bh_q2_26 = len(q2_all[q2_all['Tiền'] == 0])
results['q_c803650fe803'] = {'type': 'number', 'answer': int(bh_q2_26)}

# Q45: q_d3b768308def: Doanh thu tháng 4/2026 tăng dảm bao nhiêu % xo với tháng liền trước?
rev_t3_26 = df_t3_2026['Tiền'].sum()
rev_t4_26 = df_t4_2026['Tiền'].sum()
pct_t4_26 = round((rev_t4_26 - rev_t3_26) / rev_t3_26 * 100.0, 2)
results['q_d3b768308def'] = {'type': 'percent', 'answer': float(pct_t4_26), 'detail': f"t3={rev_t3_26}, t4={rev_t4_26}"}

# Q46: q_e4fd11ebbadf: Th5/2026 dthu cũa tiệm ra bao nhiêu rứa?
rev_t5_26 = df_t5_2026['Tiền'].sum()
results['q_e4fd11ebbadf'] = {'type': 'number', 'answer': int(rev_t5_26)}

# Q47: q_eb606434a18e: 08/2026 tiệm nhận mấy phiếu bảo hành rứa?
bh_t8_26 = len(df_t8_2026[df_t8_2026['Tiền'] == 0])
results['q_eb606434a18e'] = {'type': 'number', 'answer': int(bh_t8_26)}

# Q48: q_ec8d9cfa0f6b: Tính bình quân 1 phiếu thu tiền th1/2026 được nhiêu rứa?
paid_t1_26 = df_t1_2026[df_t1_2026['Tiền'] > 0]
avg_t1_26 = round(paid_t1_26['Tiền'].sum() / len(paid_t1_26))
results['q_ec8d9cfa0f6b'] = {'type': 'number', 'answer': int(avg_t1_26), 'detail': f"sum={paid_t1_26['Tiền'].sum()}, count={len(paid_t1_26)}"}

# Q49: q_f3a93a869037: 7-2026 tien hang cac phieu tho Ha Loan Dat lam cong lai bnhiu?
rev_hld_t7_26 = df_t7_2026[df_t7_2026['Thợ'] == 'Hà Loan Đạt']['Tiền'].sum()
results['q_f3a93a869037'] = {'type': 'number', 'answer': int(rev_hld_t7_26)}

# Q50: q_f9c80cc2d330: Tháng 11/25 tiệm bán tổng cộng đươcj bnhiu tiền?
rev_t11_25 = df_t11_2025['Tiền'].sum()
results['q_f9c80cc2d330'] = {'type': 'number', 'answer': int(rev_t11_25)}

print(f"Total computed results: {len(results)}")
for qid, res in results.items():
    print(f"{qid}: {res}")
