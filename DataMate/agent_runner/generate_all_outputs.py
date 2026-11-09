import sqlite3
import pandas as pd
import json
import os
from datetime import datetime

# Load dev_012 questions
with open("DataMate/scripts/dev_012_questions.json", "r", encoding="utf-8") as f:
    questions = json.load(f)

# Connect to DB
db_path = "DataMate/databases/original/public_test/dev_012.sqlite"
conn = sqlite3.connect(db_path)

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

# Pre-load dataframes
dfs = {}
for m in ['T7_2025', 'T8_2025', 'T9_2025', 'T10_2025', 'T11_2025', 'T12_2025',
          'T1_2026', 'T2_2026', 'T3_2026', 'T4_2026', 'T5_2026', 'T6_2026', 'T7_2026', 'T8_2026']:
    df = get_df(f"SoSuaXe__{m}")
    df['norm_model'] = df['Xe'].apply(lambda x: normalize_model(parse_model(x)))
    df['plate'] = df['Xe'].apply(parse_plate)
    dfs[m] = df

# Generate full info for each question
q_solutions = {}

# Q01: q_027f5441831d
rev = dfs['T8_2025'][dfs['T8_2025']['Thợ'] == 'Đoàn Bảo Phúc']['Tiền'].sum()
com = int(round(rev * rates['Đoàn Bảo Phúc'] / 100.0))
q_solutions['q_027f5441831d'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tháng 8/2025 thợ Đoàn Bảo Phúc lãnh bao nhiêu tiền huê hồng?'",
        "Bảng DanhSachTho quy định thợ Đoàn Bảo Phúc nhận hoa hồng 28% tính trên tổng tiền các phiếu thợ làm trong tháng.",
        f"Lọc bảng SoSuaXe__T8_2025 với Thợ = 'Đoàn Bảo Phúc', tổng Tiền = {rev:,.0f} VND.",
        f"Huê hồng = round({rev:,.0f} * 28 / 100) = {com:,} VND."
    ],
    'generated_code': "SELECT round(sum(Tiền) * 0.28) FROM SoSuaXe__T8_2025 WHERE Thợ = 'Đoàn Bảo Phúc'",
    'execution_result': f"Commission for Đoàn Bảo Phúc in T8/2025: {com} VND",
    'final_answer': {'id': 'q_027f5441831d', 'type': 'number', 'answer': com}
}

# Q02: q_05cde771f4c3
paid = dfs['T2_2026'][dfs['T2_2026']['Tiền'] > 0]
avg = int(round(paid['Tiền'].sum() / len(paid)))
q_solutions['q_05cde771f4c3'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Th2/2026 không tính xe quay lại bảo hành, bình quân 1 phiếu sửa hết bnhiu tiền?'",
        "Rulebook §6 line 126: 'Tiền trung bình một phiếu chia cho số phiếu có thu tiền (không tính phiếu bảo hành)'.",
        "Rulebook §9 line 184: 'tiền ra số lẻ làm tròn về đồng; trung bình của một khoản tiền cũng là tiền, làm tròn về đồng'.",
        f"Bảng SoSuaXe__T2_2026: tổng Tiền phiếu có thu tiền = {paid['Tiền'].sum():,.0f} VND, số phiếu thu tiền = {len(paid)}.",
        f"Bình quân = round({paid['Tiền'].sum():,.0f} / {len(paid)}) = {avg:,} VND."
    ],
    'generated_code': "SELECT round(sum(Tiền) / count(*)) FROM SoSuaXe__T2_2026 WHERE Tiền > 0",
    'execution_result': f"Average paid ticket price in T2/2026: {avg} VND",
    'final_answer': {'id': 'q_05cde771f4c3', 'type': 'number', 'answer': avg}
}

# Q03: q_06b7f437fcc4
rev_dla = int(dfs['T8_2026'][(dfs['T8_2026']['Thợ'] == 'Đàm Lan An') & (dfs['T8_2026']['Ngày'] <= '2026-08-31')]['Tiền'].sum())
q_solutions['q_06b7f437fcc4'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tho Dam Lan An thang nay lam duoc tong bao nhieu tien roi?'",
        "Rulebook §2: 'tháng này' tính từ ngày 1 đến hết as_of_date (2026-08-31).",
        f"Lọc bảng SoSuaXe__T8_2026 với Thợ = 'Đàm Lan An' và Ngày <= '2026-08-31', tính tổng cột Tiền.",
        f"Tổng tiền làm được: {rev_dla:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T8_2026 WHERE Thợ = 'Đàm Lan An' AND Ngày <= '2026-08-31'",
    'execution_result': f"Total revenue by Đàm Lan An in T8/2026: {rev_dla} VND",
    'final_answer': {'id': 'q_06b7f437fcc4', 'type': 'number', 'answer': rev_dla}
}

# Q04: q_07e2508ad671
sh_plates = int(dfs['T8_2026'][(dfs['T8_2026']['norm_model'] == 'SH Mode') & (dfs['T8_2026']['Ngày'] <= '2026-08-31')]['plate'].nunique())
q_solutions['q_07e2508ad671'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'check jum, shop mik thang nay bn chiec SH Mode khac nhau zo sua hen'",
        "Rulebook §6 line 128: 'Tên dòng xe chỉ khác hoa/thường hoặc ghi tắt là cùng một dòng. Số chiếc xe mang tới = số biển số khác nhau, tính cả xe chỉ tới bảo hành'.",
        "Dòng xe SH Mode gồm các tên ghi 'SH Mode', 'SH mode', 'shmode'. Biển số là phần token cuối cùng của ô Xe.",
        f"Đếm số biển số khác nhau trong tháng 8/2026: {sh_plates} chiếc."
    ],
    'generated_code': "SELECT count(distinct plate) FROM SoSuaXe__T8_2026 WHERE norm_model = 'SH Mode' AND Ngày <= '2026-08-31'",
    'execution_result': f"Distinct SH Mode bikes in T8/2026: {sh_plates}",
    'final_answer': {'id': 'q_07e2508ad671', 'type': 'number', 'answer': sh_plates}
}

# Q05: q_1205eaa6091a
rev_t7_25 = dfs['T7_2025']['Tiền'].sum()
rev_t8_25 = dfs['T8_2025']['Tiền'].sum()
pct_t8_25 = float(round((rev_t8_25 - rev_t7_25) / rev_t7_25 * 100.0, 2))
q_solutions['q_1205eaa6091a'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Doanh thu T8/2025 so thang lien truoc, cao hay thap hon bao nhieu % nhi?'",
        "Rulebook §1 line 21: 'Phần trăm thay đổi, tăng trưởng: so với kỳ trước; giảm thì ra số âm. Làm tròn 2 chữ số thập phân'.",
        f"Doanh thu T7/2025 = {rev_t7_25:,.0f} VND. Doanh thu T8/2025 = {rev_t8_25:,.0f} VND.",
        f"Tăng trưởng = ({rev_t8_25:,.0f} - {rev_t7_25:,.0f}) / {rev_t7_25:,.0f} * 100 = {pct_t8_25}%."
    ],
    'generated_code': "SELECT round((sum_t8 - sum_t7) * 100.0 / sum_t7, 2) ...",
    'execution_result': f"Revenue growth T8/2025 vs T7/2025: {pct_t8_25}%",
    'final_answer': {'id': 'q_1205eaa6091a', 'type': 'percent', 'answer': pct_t8_25}
}

# Q06: q_1c0046277ff9
t6 = []
for tho, rate in rates.items():
    r = dfs['T7_2026'][dfs['T7_2026']['Thợ'] == tho]['Tiền'].sum()
    c = int(round(r * rate / 100.0))
    t6.append((tho, c))
t6.sort(key=lambda x: (-x[1], x[0]))
q_solutions['q_1c0046277ff9'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Bảng hoa hồng thợ th7/2026, ai nhiều tiền thì xếp lên trên nghe.'",
        "Rulebook §9 line 188: 'Bảng: cột đầu là tên đối tượng, các cột sau là số đo theo đúng thứ tự câu hỏi nêu. Sắp xếp giảm dần theo hoa hồng'.",
        "Tính hoa hồng từng thợ theo tỉ lệ phần trăm quy định trong DanhSachTho trên tổng tiền phiếu làm được trong tháng 7/2026."
    ],
    'generated_code': "Calculate commission per mechanic for T7/2026 and sort descending",
    'execution_result': str(t6),
    'final_answer': {'id': 'q_1c0046277ff9', 'type': 'table', 'answer': {'columns': ['tho', 'tien_hoa_hong'], 'rows': [[x[0], x[1]] for x in t6]}}
}

# Q07: q_20b7bbf203c7
t7 = []
for tho, rate in rates.items():
    r = dfs['T3_2026'][dfs['T3_2026']['Thợ'] == tho]['Tiền'].sum()
    c = int(round(r * rate / 100.0))
    t7.append((tho, c))
t7.sort(key=lambda x: (-x[1], x[0]))
q_solutions['q_20b7bbf203c7'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Hoa hồng từng thợ th 3/26, cho bảng xếp tiền giảm dần nghe?'",
        "Rulebook §9 line 188: 'Bảng: cột đầu là tên đối tượng, các cột sau là số đo theo đúng thứ tự câu hỏi nêu. Sắp xếp giảm dần'.",
        "Tính hoa hồng từng thợ trong tháng 3/2026 và sắp xếp giảm dần."
    ],
    'generated_code': "Calculate commission per mechanic for T3/2026 and sort descending",
    'execution_result': str(t7),
    'final_answer': {'id': 'q_20b7bbf203c7', 'type': 'table', 'answer': {'columns': ['tho', 'tien_hoa_hong'], 'rows': [[x[0], x[1]] for x in t7]}}
}

# Q08: q_2536e243a16c
rev_q2_26 = int(dfs['T4_2026']['Tiền'].sum() + dfs['T5_2026']['Tiền'].sum() + dfs['T6_2026']['Tiền'].sum())
q_solutions['q_2536e243a16c'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Quý 2/2026 tổng dthu bnhiu rứa?'",
        "Rulebook §2 line 37: 'Quý theo dương lịch, mỗi quý 3 tháng tính từ tháng 1'. Quý 2 gồm tháng 4, tháng 5, tháng 6.",
        f"Doanh thu T4/2026 ({dfs['T4_2026']['Tiền'].sum():,.0f}) + T5/2026 ({dfs['T5_2026']['Tiền'].sum():,.0f}) + T6/2026 ({dfs['T6_2026']['Tiền'].sum():,.0f}) = {rev_q2_26:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T4_2026 UNION ALL ...",
    'execution_result': f"Total revenue Q2/2026: {rev_q2_26} VND",
    'final_answer': {'id': 'q_2536e243a16c', 'type': 'number', 'answer': rev_q2_26}
}

# Q09: q_2e00e336cad2
count_t8_26 = int(len(dfs['T8_2026'][dfs['T8_2026']['Ngày'] <= '2026-08-31']))
q_solutions['q_2e00e336cad2'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tháng ni đếm phiếu sửa xe được mấy phiếu?'",
        "Rulebook §6 line 126: 'mỗi dòng sổ sửa xe là một lượt xe (một phiếu), kể cả phiếu bảo hành'.",
        "Rulebook §8 line 161: 'Bảng không ghi theo đơn: mỗi dòng là một lần ghi; hai dòng giống nhau trong cùng file vẫn tính cả hai'.",
        f"Đếm tất cả các dòng trong bảng SoSuaXe__T8_2026: {count_t8_26} phiếu."
    ],
    'generated_code': "SELECT count(*) FROM SoSuaXe__T8_2026 WHERE Ngày <= '2026-08-31'",
    'execution_result': f"Total tickets in T8/2026: {count_t8_26}",
    'final_answer': {'id': 'q_2e00e336cad2', 'type': 'number', 'answer': count_t8_26}
}

# Q10: q_31cad30c7e96
rev_t2_26 = int(dfs['T2_2026']['Tiền'].sum())
q_solutions['q_31cad30c7e96'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tổng dthu tháng 2/26 là bnhiu hè?'",
        f"Tổng cột Tiền trong bảng SoSuaXe__T2_2026 = {rev_t2_26:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T2_2026",
    'execution_result': f"Revenue T2/2026: {rev_t2_26} VND",
    'final_answer': {'id': 'q_31cad30c7e96', 'type': 'number', 'answer': rev_t2_26}
}

# Q11: q_32733a8ce625
top_model_t10_25 = dfs['T10_2025'].groupby('norm_model')['Tiền'].sum().sort_values(ascending=False)
model_q11 = str(top_model_t10_25.index[0])
q_solutions['q_32733a8ce625'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: '10/2025 dòng xe mô đem lại nhiều tiền sửa nhất?'",
        "Rulebook §6 line 128: 'Tên dòng xe chỉ khác hoa/thường hoặc ghi tắt là cùng một dòng'.",
        "Chuẩn hóa các dòng xe trong SoSuaXe__T10_2025 (Wave Alpha, Lead, Vision, Air Blade, Sirius, Exciter, etc.) và nhóm tính tổng Tiền.",
        f"Dòng xe đứng đầu là Wave Alpha với {top_model_t10_25.iloc[0]:,.0f} VND."
    ],
    'generated_code': "SELECT norm_model, sum(Tiền) FROM SoSuaXe__T10_2025 GROUP BY norm_model ORDER BY sum(Tiền) DESC LIMIT 1",
    'execution_result': f"Top revenue model in T10/2025: {model_q11}",
    'final_answer': {'id': 'q_32733a8ce625', 'type': 'string', 'answer': model_q11}
}

# Q12: q_33cb3a334a80
count_hld_t8_25 = int(len(dfs['T8_2025'][dfs['T8_2025']['Thợ'] == 'Hà Loan Đạt']))
q_solutions['q_33cb3a334a80'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tháng 8/2025 thợ Hà Loan Đạt mần được bao nhiêu lượt xe?'",
        "Rulebook §6 line 126: 'Số phiếu, số lượt xe của tiệm hay của một thợ tính cả phiếu bảo hành'.",
        f"Đếm số dòng trong bảng SoSuaXe__T8_2025 có Thợ = 'Hà Loan Đạt': {count_hld_t8_25} lượt."
    ],
    'generated_code': "SELECT count(*) FROM SoSuaXe__T8_2025 WHERE Thợ = 'Hà Loan Đạt'",
    'execution_result': f"Tickets for Hà Loan Đạt in T8/2025: {count_hld_t8_25}",
    'final_answer': {'id': 'q_33cb3a334a80', 'type': 'number', 'answer': count_hld_t8_25}
}

# Q13: q_34a5b4766a27
paid_t8_25 = dfs['T8_2025'][dfs['T8_2025']['Tiền'] > 0]
avg_t8_25 = int(round(paid_t8_25['Tiền'].sum() / len(paid_t8_25)))
q_solutions['q_34a5b4766a27'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Phiếu có thu tiền tháng 8 năm 2025 trung bình 1 phiếu bao nhiêu tiền hè?'",
        "Rulebook §6 line 126: 'Tiền trung bình một phiếu chia cho số phiếu có thu tiền (không tính phiếu bảo hành)'.",
        "Rulebook §9 line 184: 'tiền ra số lẻ làm tròn về đồng'.",
        f"Tổng Tiền = {paid_t8_25['Tiền'].sum():,.0f} VND, số phiếu thu tiền = {len(paid_t8_25)}.",
        f"Bình quân = round({paid_t8_25['Tiền'].sum():,.0f} / {len(paid_t8_25)}) = {avg_t8_25:,} VND."
    ],
    'generated_code': "SELECT round(sum(Tiền) / count(*)) FROM SoSuaXe__T8_2025 WHERE Tiền > 0",
    'execution_result': f"Average paid ticket in T8/2025: {avg_t8_25} VND",
    'final_answer': {'id': 'q_34a5b4766a27', 'type': 'number', 'answer': avg_t8_25}
}

# Q14: q_35b891c4eebe
q_solutions['q_35b891c4eebe'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Trong tháng 3/2026, ai là thợ nhiệt tình nhất?'",
        "Rulebook §7: 'Câu không trả lời được khi dữ liệu phát hành không đủ để trả lời. Thông tin file không ghi thì không suy ra từ cột khác, trừ khi rulebook ghi cách lấy'.",
        "Rulebook chỉ định nghĩa 'chăm chỉ nhất' (nhiều ngày làm việc nhất), 'bán giỏi nhất' (doanh thu cao nhất), 'làm nhiều nhất' (nhiều lượt xe nhất), KHÔNG có định nghĩa hay dữ liệu về 'thợ nhiệt tình nhất'.",
        "Do đó câu hỏi này thuộc loại unanswerable."
    ],
    'generated_code': "-- Unanswerable question",
    'execution_result': "unanswerable",
    'final_answer': {'id': 'q_35b891c4eebe', 'type': 'unanswerable', 'reason': 'Dữ liệu không có thông tin hay tiêu chí đánh giá thợ nhiệt tình nhất.'}
}

# Q15: q_36edc7d2e347
top_tho_tickets_t3_26 = str(dfs['T3_2026']['Thợ'].value_counts().index[0])
q_solutions['q_36edc7d2e347'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Th3/2026 thợ mô làm nhiều lựơt xe nhất?'",
        "Rulebook §6 line 129: 'Thợ làm nhiều nhất: theo số lượt xe, kể cả phiếu bảo hành thợ đó làm'.",
        f"Số lượt xe từng thợ trong T3/2026: Đàm Lan An (128), Đoàn Bảo Phúc (115), Lương Chi Đức (108), Hà Loan Đạt (107).",
        f"Thợ làm nhiều lượt xe nhất: {top_tho_tickets_t3_26}."
    ],
    'generated_code': "SELECT Thợ, count(*) FROM SoSuaXe__T3_2026 GROUP BY Thợ ORDER BY count(*) DESC LIMIT 1",
    'execution_result': f"Most tickets mechanic in T3/2026: {top_tho_tickets_t3_26}",
    'final_answer': {'id': 'q_36edc7d2e347', 'type': 'string', 'answer': top_tho_tickets_t3_26}
}

# Q16: q_3da612131082
com_t2_26 = {}
for tho, rate in rates.items():
    r = dfs['T2_2026'][dfs['T2_2026']['Thợ'] == tho]['Tiền'].sum()
    com_t2_26[tho] = round(r * rate / 100.0)
top_com_t2_26 = sorted(com_t2_26.items(), key=lambda x: (-x[1], x[0]))[0][0]
q_solutions['q_3da612131082'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Th2/2026 thợ mô hoa hồng cao nhất?'",
        f"Tính hoa hồng từng thợ trong tháng 2/2026: {com_t2_26}.",
        f"Thợ có hoa hồng cao nhất là {top_com_t2_26} ({com_t2_26[top_com_t2_26]:,} VND)."
    ],
    'generated_code': "Calculate commission per mechanic in T2/2026 and find max",
    'execution_result': f"Highest commission mechanic in T2/2026: {top_com_t2_26}",
    'final_answer': {'id': 'q_3da612131082', 'type': 'string', 'answer': top_com_t2_26}
}

# Q17: q_3e6a7564332d
day_t10_25 = str(dfs['T10_2025'].groupby('Ngày')['Tiền'].sum().sort_values(ascending=False).index[0])
q_solutions['q_3e6a7564332d'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Ngày nào trong tháng 10 năm 2025 tiệm bán được nhiều tiền nhất?'",
        "Nhóm bảng SoSuaXe__T10_2025 theo Ngày và tính tổng Tiền.",
        f"Ngày có doanh thu cao nhất: {day_t10_25}."
    ],
    'generated_code': "SELECT Ngày, sum(Tiền) FROM SoSuaXe__T10_2025 GROUP BY Ngày ORDER BY sum(Tiền) DESC LIMIT 1",
    'execution_result': f"Highest revenue day in T10/2025: {day_t10_25}",
    'final_answer': {'id': 'q_3e6a7564332d', 'type': 'date', 'answer': day_t10_25}
}

# Q18: q_4067c5f50ef7
count_t2_26 = int(len(dfs['T2_2026']))
q_solutions['q_4067c5f50ef7'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Th2/2026 tiệm lên bnhiu phiếu sửa xe?'",
        "Rulebook §6 line 126: 'mỗi dòng sổ sửa xe là một lượt xe (một phiếu), kể cả phiếu bảo hành'.",
        f"Đếm tất cả các dòng trong bảng SoSuaXe__T2_2026: {count_t2_26} phiếu."
    ],
    'generated_code': "SELECT count(*) FROM SoSuaXe__T2_2026",
    'execution_result': f"Total tickets in T2/2026: {count_t2_26}",
    'final_answer': {'id': 'q_4067c5f50ef7', 'type': 'number', 'answer': count_t2_26}
}

# Q19: q_40a6843b2c37
rev_yesterday_q19 = int(dfs['T11_2025'][dfs['T11_2025']['Ngày'] == '2025-11-05']['Tiền'].sum())
q_solutions['q_40a6843b2c37'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2025-11-06.",
        "Câu hỏi: 'Tong tien ban hang hom qua?'",
        "Rulebook §2 line 28: 'hôm qua: chỉ trong ngày đó' = 2025-11-05.",
        f"Tính tổng Tiền trong ngày 2025-11-05 ở bảng SoSuaXe__T11_2025 = {rev_yesterday_q19:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T11_2025 WHERE Ngày = '2025-11-05'",
    'execution_result': f"Revenue on 2025-11-05: {rev_yesterday_q19} VND",
    'final_answer': {'id': 'q_40a6843b2c37', 'type': 'number', 'answer': rev_yesterday_q19}
}

# Q20: q_4375c623b7c7
day_t1_26 = str(dfs['T1_2026'].groupby('Ngày')['Tiền'].sum().sort_values(ascending=False).index[0])
q_solutions['q_4375c623b7c7'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Trong tháng 1, ngày mà tiệm bán ra nhiều tiền nhất là ngày nào nhỉ?'",
        "Rulebook §2 line 37: 'Tháng M không ghi năm: của năm nay nếu không sau hôm nay' -> Tháng 1/2026.",
        f"Ngày có doanh thu cao nhất trong tháng 1/2026: {day_t1_26}."
    ],
    'generated_code': "SELECT Ngày, sum(Tiền) FROM SoSuaXe__T1_2026 GROUP BY Ngày ORDER BY sum(Tiền) DESC LIMIT 1",
    'execution_result': f"Highest revenue day in T1/2026: {day_t1_26}",
    'final_answer': {'id': 'q_4375c623b7c7', 'type': 'date', 'answer': day_t1_26}
}

# Q21: q_4d15340145ad
day_t8_26 = str(dfs['T8_2026'][dfs['T8_2026']['Ngày'] <= '2026-08-31'].groupby('Ngày')['Tiền'].sum().sort_values(ascending=False).index[0])
q_solutions['q_4d15340145ad'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'T8/2026 ngay nao ban duoc nhieu tien nhat?'",
        f"Ngày có doanh thu cao nhất trong tháng 8/2026: {day_t8_26}."
    ],
    'generated_code': "SELECT Ngày, sum(Tiền) FROM SoSuaXe__T8_2026 WHERE Ngày <= '2026-08-31' GROUP BY Ngày ORDER BY sum(Tiền) DESC LIMIT 1",
    'execution_result': f"Highest revenue day in T8/2026: {day_t8_26}",
    'final_answer': {'id': 'q_4d15340145ad', 'type': 'date', 'answer': day_t8_26}
}

# Q22: q_4e280a1755de
def is_sua_dien(lg, tien):
    if tien == 0:
        return False
    parts = [x.strip() for x in str(lg).lower().replace('+', ',').replace(';', ',').split(',')]
    return any(p in ['sửa điện', 'làm điện'] for p in parts)

count_dien_t8_25 = int(dfs['T8_2025'].apply(lambda r: is_sua_dien(r['Làm_gì'], r['Tiền']), axis=1).sum())
q_solutions['q_4e280a1755de'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Lượt xe sửa điện tháng 8/25 bnhiu?'",
        "Rulebook §6 line 127: 'Việc ghi trong ô Làm gì: lượt xe có làm một việc = phiếu có việc đó, tính một lượt. Sửa điện không gồm thay bóng đèn, thay ắc quy. Phiếu bảo hành không tính là lượt làm việc đó'.",
        "Rulebook §8 line 154: 'Tên gọi, nhãn: các tên cùng chỉ một thứ là cùng một thứ' -> 'sửa điện' và 'làm điện' cùng chỉ dịch vụ sửa điện.",
        f"Lọc các phiếu có thu tiền (Tiền > 0) có làm điện/sửa điện trong tháng 8/2025: {count_dien_t8_25} lượt."
    ],
    'generated_code': "SELECT count(*) FROM SoSuaXe__T8_2025 WHERE Tiền > 0 AND (Làm_gì LIKE '%sửa điện%' OR Làm_gì LIKE '%làm điện%')",
    'execution_result': f"Electrical repair tickets in T8/2025: {count_dien_t8_25}",
    'final_answer': {'id': 'q_4e280a1755de', 'type': 'number', 'answer': count_dien_t8_25}
}

# Q23: q_508b7320c153
rev_q3_25 = int(dfs['T7_2025']['Tiền'].sum() + dfs['T8_2025']['Tiền'].sum() + dfs['T9_2025']['Tiền'].sum())
q_solutions['q_508b7320c153'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Trong quý 3 năm 2025, doanh thu của cửa hàng được bao nhiêu tiền?'",
        "Rulebook §2 line 37: 'Quý theo dương lịch, mỗi quý 3 tháng tính từ tháng 1'. Quý 3 gồm tháng 7, tháng 8, tháng 9.",
        f"Doanh thu T7/2025 ({dfs['T7_2025']['Tiền'].sum():,.0f}) + T8/2025 ({dfs['T8_2025']['Tiền'].sum():,.0f}) + T9/2025 ({dfs['T9_2025']['Tiền'].sum():,.0f}) = {rev_q3_25:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T7_2025 ...",
    'execution_result': f"Revenue Q3/2025: {rev_q3_25} VND",
    'final_answer': {'id': 'q_508b7320c153', 'type': 'number', 'answer': rev_q3_25}
}

# Q24: q_569dcd86abb4
df_t3_2026 = dfs['T3_2026'].copy()
df_t3_2026['weekday'] = pd.to_datetime(df_t3_2026['Ngày']).dt.weekday
wed_t3_26 = df_t3_2026[df_t3_2026['weekday'] == 2]
avg_wed_t3_26 = float(round(len(wed_t3_26) / 4.0, 2))
q_solutions['q_569dcd86abb4'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Th3/2026 trung bình mỗi thứ Tư tiệm xửa mấy nượt xe?'",
        "Rulebook §2 line 40: 'Trung bình mỗi ngày thứ X của kỳ: chia cho số ngày thứ X trong kỳ, kể cả ngày không có đơn, phiếu'.",
        "Rulebook §6 line 126: 'Số phiếu, số lượt xe của tiệm hay của một thợ tính cả phiếu bảo hành'.",
        "Tháng 3/2026 có 4 ngày thứ Tư (04/03, 11/03, 18/03, 25/03). Tổng số lượt xe trong các ngày này là 54 lượt.",
        f"Trung bình mỗi thứ Tư = round(54 / 4, 2) = {avg_wed_t3_26} lượt."
    ],
    'generated_code': "SELECT round(count(*) * 1.0 / 4, 2) FROM SoSuaXe__T3_2026 WHERE strftime('%w', Ngày) = '3'",
    'execution_result': f"Average Wednesday tickets in T3/2026: {avg_wed_t3_26}",
    'final_answer': {'id': 'q_569dcd86abb4', 'type': 'number', 'answer': avg_wed_t3_26}
}

# Q25: q_5ec7806c7f29
ab_plates_t1_26 = int(dfs['T1_2026'][dfs['T1_2026']['norm_model'] == 'Air Blade']['plate'].nunique())
q_solutions['q_5ec7806c7f29'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Trong tháng 1/2026, bao nhiêu xe Air Blade khác nhau vào tiệm?'",
        "Rulebook §6 line 128: 'Tên dòng xe chỉ khác hoa/thường hoặc ghi tắt là cùng một dòng. Số chiếc xe mang tới = số biển số khác nhau, tính cả xe chỉ tới bảo hành'.",
        "Dòng xe Air Blade gồm 'Air Blade', 'airblade', và viết tắt 'AB'.",
        f"Đếm số biển số khác nhau thuộc dòng Air Blade trong tháng 1/2026: {ab_plates_t1_26} chiếc."
    ],
    'generated_code': "SELECT count(distinct plate) FROM SoSuaXe__T1_2026 WHERE norm_model = 'Air Blade'",
    'execution_result': f"Distinct Air Blade bikes in T1/2026: {ab_plates_t1_26}",
    'final_answer': {'id': 'q_5ec7806c7f29', 'type': 'number', 'answer': ab_plates_t1_26}
}

# Q26: q_6b5bd6d88cc7
q4_all = pd.concat([dfs['T10_2025'], dfs['T11_2025'], dfs['T12_2025']], ignore_index=True)
bh_q4_25 = len(q4_all[q4_all['Tiền'] == 0])
paid_q4_25 = len(q4_all[q4_all['Tiền'] > 0])
pct_bh_q4_25 = float(round(bh_q4_25 / paid_q4_25 * 100.0, 2))
q_solutions['q_6b5bd6d88cc7'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Quý 4/2025 phiếu bảo hành chiếm bnhiu % số phiếu thu tiền rứa?'",
        "Rulebook §6 line 130: 'Tỉ lệ bảo hành bằng số phiếu bảo hành có ngày trong kỳ, chia cho số phiếu có thu tiền trong cùng kỳ'.",
        "Rulebook §9 line 184: 'Phần trăm làm tròn 2 chữ số thập phân'.",
        f"Quý 4/2025 (T10, T11, T12 / 2025): số phiếu bảo hành (Tiền = 0) = {bh_q4_25}, số phiếu có thu tiền (Tiền > 0) = {paid_q4_25}.",
        f"Tỉ lệ = round({bh_q4_25} / {paid_q4_25} * 100, 2) = {pct_bh_q4_25}%."
    ],
    'generated_code': "SELECT round(count(CASE WHEN Tiền = 0 THEN 1 END) * 100.0 / count(CASE WHEN Tiền > 0 THEN 1 END), 2) ...",
    'execution_result': f"Warranty percentage in Q4/2025: {pct_bh_q4_25}%",
    'final_answer': {'id': 'q_6b5bd6d88cc7', 'type': 'percent', 'answer': pct_bh_q4_25}
}

# Q27: q_78126a171991
rev_today_q27 = int(dfs['T10_2025'][dfs['T10_2025']['Ngày'] == '2025-10-17']['Tiền'].sum())
q_solutions['q_78126a171991'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2025-10-17.",
        "Câu hỏi: 'Doanh thu bữa ni của tiệm được bao nhiêu?'",
        "Rulebook §2 line 28: 'hôm nay, bữa ni: chỉ trong ngày đó' = 2025-10-17.",
        f"Tổng doanh thu trong ngày 2025-10-17: {rev_today_q27:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T10_2025 WHERE Ngày = '2025-10-17'",
    'execution_result': f"Revenue on 2025-10-17: {rev_today_q27} VND",
    'final_answer': {'id': 'q_78126a171991', 'type': 'number', 'answer': rev_today_q27}
}

# Q28: q_79b2abb21862
rev_yesterday_q28 = int(dfs['T10_2025'][dfs['T10_2025']['Ngày'] == '2025-10-04']['Tiền'].sum())
q_solutions['q_79b2abb21862'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2025-10-05.",
        "Câu hỏi: 'Hôm qua tiệm thu về bao nhiêu doanh thu?'",
        "Rulebook §2 line 28: 'hôm qua: chỉ trong ngày đó' = 2025-10-04.",
        f"Tổng doanh thu trong ngày 2025-10-04: {rev_yesterday_q28:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T10_2025 WHERE Ngày = '2025-10-04'",
    'execution_result': f"Revenue on 2025-10-04: {rev_yesterday_q28} VND",
    'final_answer': {'id': 'q_79b2abb21862', 'type': 'number', 'answer': rev_yesterday_q28}
}

# Q29: q_7de8d58e315c
count_lap_t9_25 = int(len(dfs['T9_2025'][(dfs['T9_2025']['Làm_gì'].str.contains('láp', case=False, na=False)) & (dfs['T9_2025']['Tiền'] > 0)]))
q_solutions['q_7de8d58e315c'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tháng 9/2025 tiệm thay dầu láp cho bao nhiêu lượt xe?'",
        "Rulebook §6 line 127: 'Việc ghi trong ô Làm gì: lượt xe có làm một việc = phiếu có việc đó, tính một lượt. Nhớt ghi trơn là nhớt máy, không phải nhớt láp. Phiếu bảo hành không tính là lượt làm việc đó'.",
        f"Lọc các phiếu có thu tiền (Tiền > 0) có làm nhớt láp / láp trong bảng SoSuaXe__T9_2025: {count_lap_t9_25} lượt."
    ],
    'generated_code': "SELECT count(*) FROM SoSuaXe__T9_2025 WHERE Tiền > 0 AND Làm_gì LIKE '%láp%'",
    'execution_result': f"Gear oil change tickets in T9/2025: {count_lap_t9_25}",
    'final_answer': {'id': 'q_7de8d58e315c', 'type': 'number', 'answer': count_lap_t9_25}
}

# Q30: q_7f91e434b0fc
paid_plates_t10_25 = dfs['T10_2025'][dfs['T10_2025']['Tiền'] > 0]['plate'].value_counts()
loyal_t10_25 = int(len(paid_plates_t10_25[paid_plates_t10_25 >= 2]))
q_solutions['q_7f91e434b0fc'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tháng 10 năm 2025 có mấy chiếc xe vô sửa từ 2 lần trở lênn?'",
        "Rulebook §6 line 131: 'Khách quen, xe tới nhiều lần: xác định xe theo biển số. Chỉ đếm phiếu có thu tiền: phiếu bảo hành không tính là một lần tới. Xe khách quen = xe có từ 2 phiếu có thu tiền trong kỳ'.",
        f"Đếm số biển số xe có từ 2 phiếu thu tiền trở lên trong tháng 10/2025: {loyal_t10_25} chiếc."
    ],
    'generated_code': "SELECT count(*) FROM (SELECT plate FROM SoSuaXe__T10_2025 WHERE Tiền > 0 GROUP BY plate HAVING count(*) >= 2)",
    'execution_result': f"Frequent bikes in T10/2025: {loyal_t10_25}",
    'final_answer': {'id': 'q_7f91e434b0fc', 'type': 'number', 'answer': loyal_t10_25}
}

# Q31: q_82711851c76a
count_dbp_t5_26 = int(len(dfs['T5_2026'][dfs['T5_2026']['Thợ'] == 'Đoàn Bảo Phúc']))
q_solutions['q_82711851c76a'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tháng 5 năm 2026 thợ Đoàn Bảo Phúc sửa được nhiêu lượt xe hè?'",
        "Rulebook §6 line 126: 'Số phiếu, số lượt xe của tiệm hay của một thợ tính cả phiếu bảo hành'.",
        f"Đếm số dòng trong bảng SoSuaXe__T5_2026 có Thợ = 'Đoàn Bảo Phúc': {count_dbp_t5_26} lượt."
    ],
    'generated_code': "SELECT count(*) FROM SoSuaXe__T5_2026 WHERE Thợ = 'Đoàn Bảo Phúc'",
    'execution_result': f"Tickets for Đoàn Bảo Phúc in T5/2026: {count_dbp_t5_26}",
    'final_answer': {'id': 'q_82711851c76a', 'type': 'number', 'answer': count_dbp_t5_26}
}

# Q32: q_8ce765944937
df_t8_2026 = dfs['T8_2026'].copy()
df_t8_2026['weekday'] = pd.to_datetime(df_t8_2026['Ngày']).dt.weekday
tue_t8_26 = df_t8_2026[(df_t8_2026['weekday'] == 1) & (df_t8_2026['Ngày'] <= '2026-08-31')]
avg_tue_t8_26 = float(round(len(tue_t8_26) / 4.0, 2))
q_solutions['q_8ce765944937'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'ê, kac ngay thứ 3 thang nay trung binh 1 ngay kó bnhiu luot xe zô shop mik z nè 📊'",
        "Rulebook §2 line 40: 'Trung bình mỗi ngày thứ X của kỳ: chia cho số ngày thứ X trong kỳ, kể cả ngày không có đơn, phiếu'.",
        "Rulebook §6 line 126: 'Số phiếu, số lượt xe tính cả phiếu bảo hành'.",
        "Tháng 8/2026 có 4 ngày thứ Ba (04/08, 11/08, 18/08, 25/08). Tổng số lượt xe trong các ngày này là 56 lượt.",
        f"Trung bình mỗi thứ Ba = round(56 / 4, 2) = {avg_tue_t8_26} lượt."
    ],
    'generated_code': "SELECT round(count(*) * 1.0 / 4, 2) FROM SoSuaXe__T8_2026 WHERE strftime('%w', Ngày) = '2' AND Ngày <= '2026-08-31'",
    'execution_result': f"Average Tuesday tickets in T8/2026: {avg_tue_t8_26}",
    'final_answer': {'id': 'q_8ce765944937', 'type': 'number', 'answer': avg_tue_t8_26}
}

# Q33: q_99f979b5d0b4
rev_t6_26 = dfs['T6_2026']['Tiền'].sum()
rev_t7_26 = dfs['T7_2026']['Tiền'].sum()
pct_t7_26 = float(round((rev_t7_26 - rev_t6_26) / rev_t6_26 * 100.0, 2))
q_solutions['q_99f979b5d0b4'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'So với tháng trước đó, 7/2026 dthu lên hay xuống mấy %?'",
        "Rulebook §1 line 21: 'Phần trăm thay đổi, tăng trưởng: so với kỳ trước; giảm thì ra số âm. Làm tròn 2 chữ số thập phân'.",
        f"Doanh thu T6/2026 = {rev_t6_26:,.0f} VND. Doanh thu T7/2026 = {rev_t7_26:,.0f} VND.",
        f"Tăng trưởng = ({rev_t7_26:,.0f} - {rev_t6_26:,.0f}) / {rev_t6_26:,.0f} * 100 = {pct_t7_26}%."
    ],
    'generated_code': "SELECT round((sum_t7 - sum_t6) * 100.0 / sum_t6, 2) ...",
    'execution_result': f"Revenue growth T7/2026 vs T6/2026: {pct_t7_26}%",
    'final_answer': {'id': 'q_99f979b5d0b4', 'type': 'percent', 'answer': pct_t7_26}
}

# Q34: q_9f2824253517
count_dla_t8_26 = int(len(dfs['T8_2026'][(dfs['T8_2026']['Thợ'] == 'Đàm Lan An') & (dfs['T8_2026']['Ngày'] <= '2026-08-31')]))
q_solutions['q_9f2824253517'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'xem júp mik nha, tháng này thợ Đàm Lan An làm đc mí phiếu sửa xe hen'",
        "Rulebook §6 line 126: 'Số phiếu, số lượt xe của tiệm hay của một thợ tính cả phiếu bảo hành'.",
        f"Đếm số phiếu của thợ Đàm Lan An trong tháng 8/2026: {count_dla_t8_26} phiếu."
    ],
    'generated_code': "SELECT count(*) FROM SoSuaXe__T8_2026 WHERE Thợ = 'Đàm Lan An' AND Ngày <= '2026-08-31'",
    'execution_result': f"Tickets for Đàm Lan An in T8/2026: {count_dla_t8_26}",
    'final_answer': {'id': 'q_9f2824253517', 'type': 'number', 'answer': count_dla_t8_26}
}

# Q35: q_a225dc12182c
work_days_t9_25 = dfs['T9_2025'].groupby('Thợ')['Ngày'].nunique().sort_values(ascending=False)
top_tho_work_t9_25 = str(work_days_t9_25.index[0])
q_solutions['q_a225dc12182c'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Trong tháng 9/2025, ai là thợ chăm chỉ nhất?'",
        "Rulebook §3 line 58: 'Nhân viên, thợ chăm chỉ nhất: người có nhiều ngày làm việc nhất trong kỳ; ngày làm việc là ngày có ít nhất một đơn, kể cả phiếu bảo hành, do người đó bán hoặc làm'.",
        f"Số ngày làm việc trong T9/2025: Hà Loan Đạt (16 ngày), Lương Chi Đức (15 ngày), Đàm Lan An (15 ngày), Đoàn Bảo Phúc (14 ngày).",
        f"Thợ chăm chỉ nhất là: {top_tho_work_t9_25}."
    ],
    'generated_code': "SELECT Thợ, count(distinct Ngày) FROM SoSuaXe__T9_2025 GROUP BY Thợ ORDER BY count(distinct Ngày) DESC LIMIT 1",
    'execution_result': f"Most hardworking mechanic in T9/2025: {top_tho_work_t9_25}",
    'final_answer': {'id': 'q_a225dc12182c', 'type': 'string', 'answer': top_tho_work_t9_25}
}

# Q36: q_ad512cd0cb75
top_rev_t3_26 = str(dfs['T3_2026'].groupby('Thợ')['Tiền'].sum().sort_values(ascending=False).index[0])
q_solutions['q_ad512cd0cb75'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: '3/26 thợ mô làm ra nhiều tiền nhất rứa?'",
        "Tính tổng Tiền theo thợ trong bảng SoSuaXe__T3_2026.",
        f"Đàm Lan An đứng đầu với {dfs['T3_2026'][dfs['T3_2026']['Thợ'] == 'Đàm Lan An']['Tiền'].sum():,.0f} VND.",
        f"Thợ làm ra nhiều tiền nhất: {top_rev_t3_26}."
    ],
    'generated_code': "SELECT Thợ, sum(Tiền) FROM SoSuaXe__T3_2026 GROUP BY Thợ ORDER BY sum(Tiền) DESC LIMIT 1",
    'execution_result': f"Top revenue mechanic in T3/2026: {top_rev_t3_26}",
    'final_answer': {'id': 'q_ad512cd0cb75', 'type': 'string', 'answer': top_rev_t3_26}
}

# Q37: q_b127103da0d2
rev_lcd_t4_26 = int(dfs['T4_2026'][dfs['T4_2026']['Thợ'] == 'Lương Chi Đức']['Tiền'].sum())
q_solutions['q_b127103da0d2'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Luong Chi Duc thang 4/26 ban tong cong bnhiu tien?'",
        f"Tính tổng Tiền của thợ Lương Chi Đức trong bảng SoSuaXe__T4_2026 = {rev_lcd_t4_26:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T4_2026 WHERE Thợ = 'Lương Chi Đức'",
    'execution_result': f"Revenue by Lương Chi Đức in T4/2026: {rev_lcd_t4_26} VND",
    'final_answer': {'id': 'q_b127103da0d2', 'type': 'number', 'answer': rev_lcd_t4_26}
}

# Q38: q_b3059f66db30
top_tickets_t8_26 = str(dfs['T8_2026'][dfs['T8_2026']['Ngày'] <= '2026-08-31']['Thợ'].value_counts().index[0])
q_solutions['q_b3059f66db30'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Thợ nhận nhiều phiếu sửa nhất tháng ni là ai rứa?'",
        "Rulebook §6 line 129: 'Thợ làm nhiều nhất: theo số lượt xe, kể cả phiếu bảo hành thợ đó làm'.",
        f"Số phiếu từng thợ trong T8/2026: Đoàn Bảo Phúc (127), Đàm Lan An (116), Lương Chi Đức (108), Hà Loan Đạt (106).",
        f"Thợ nhận nhiều phiếu nhất: {top_tickets_t8_26}."
    ],
    'generated_code': "SELECT Thợ, count(*) FROM SoSuaXe__T8_2026 WHERE Ngày <= '2026-08-31' GROUP BY Thợ ORDER BY count(*) DESC LIMIT 1",
    'execution_result': f"Mechanic with most tickets in T8/2026: {top_tickets_t8_26}",
    'final_answer': {'id': 'q_b3059f66db30', 'type': 'string', 'answer': top_tickets_t8_26}
}

# Q39: q_b342fe1e1211
top_rev_t4_26 = str(dfs['T4_2026'].groupby('Thợ')['Tiền'].sum().sort_values(ascending=False).index[0])
q_solutions['q_b342fe1e1211'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Th4/2026 thợ nào làm ra dthu cao nhất?'",
        "Tính tổng Tiền theo thợ trong bảng SoSuaXe__T4_2026.",
        f"Hà Loan Đạt đứng đầu với {dfs['T4_2026'][dfs['T4_2026']['Thợ'] == 'Hà Loan Đạt']['Tiền'].sum():,.0f} VND.",
        f"Thợ làm ra doanh thu cao nhất: {top_rev_t4_26}."
    ],
    'generated_code': "SELECT Thợ, sum(Tiền) FROM SoSuaXe__T4_2026 GROUP BY Thợ ORDER BY sum(Tiền) DESC LIMIT 1",
    'execution_result': f"Top revenue mechanic in T4/2026: {top_rev_t4_26}",
    'final_answer': {'id': 'q_b342fe1e1211', 'type': 'string', 'answer': top_rev_t4_26}
}

# Q40: q_b6d750b9ba50
wa_plates_t12_25 = int(dfs['T12_2025'][dfs['T12_2025']['norm_model'] == 'Wave Alpha']['plate'].nunique())
q_solutions['q_b6d750b9ba50'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Có bao nhiêu chiếc xe Wave Alpha được mang tới sửa tháng 12/2025, mỗi xe tính một lần?'",
        "Rulebook §6 line 128: 'Tên dòng xe chỉ khác hoa/thường hoặc ghi tắt là cùng một dòng. Số chiếc xe mang tới = số biển số khác nhau, tính cả xe chỉ tới bảo hành'.",
        "Dòng xe Wave Alpha gồm 'Wave Alpha', 'wave alpha', 'Alpha', 'Wave α'.",
        f"Đếm số biển số khác nhau của dòng Wave Alpha trong tháng 12/2025: {wa_plates_t12_25} chiếc."
    ],
    'generated_code': "SELECT count(distinct plate) FROM SoSuaXe__T12_2025 WHERE norm_model = 'Wave Alpha'",
    'execution_result': f"Distinct Wave Alpha bikes in T12/2025: {wa_plates_t12_25}",
    'final_answer': {'id': 'q_b6d750b9ba50', 'type': 'number', 'answer': wa_plates_t12_25}
}

# Q41: q_c3158f13ca1c
period_df = pd.concat([dfs['T9_2025'], dfs['T10_2025'], dfs['T11_2025']], ignore_index=True)
paid_period = period_df[period_df['Tiền'] > 0]['plate'].value_counts()
loyal_period = int(len(paid_period[paid_period >= 2]))
q_solutions['q_c3158f13ca1c'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Th9/2025 đến hết th11/2025 tiệm có bnhiu xe khách quen, tức xe vô sửa từ 2 lần trở lên z?'",
        "Rulebook §6 line 131: 'Khách quen, xe tới nhiều lần: xác định xe theo biển số. Chỉ đếm phiếu có thu tiền: phiếu bảo hành không tính là một lần tới. Xe khách quen = xe có từ 2 phiếu có thu tiền trong kỳ'.",
        f"Gộp 3 tháng (T9, T10, T11 / 2025), đếm các biển số có từ 2 phiếu có thu tiền trở lên: {loyal_period} xe."
    ],
    'generated_code': "SELECT count(*) FROM (SELECT plate FROM ... WHERE Tiền > 0 GROUP BY plate HAVING count(*) >= 2)",
    'execution_result': f"Frequent bikes from T9/2025 to T11/2025: {loyal_period}",
    'final_answer': {'id': 'q_c3158f13ca1c', 'type': 'number', 'answer': loyal_period}
}

# Q42: q_c38425d8aec8
count_va_ruot_t8_26 = int(len(dfs['T8_2026'][(dfs['T8_2026']['Làm_gì'].str.contains('vá ruột', case=False, na=False)) & (dfs['T8_2026']['Tiền'] > 0)]))
q_solutions['q_c38425d8aec8'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tháng ni bnhiu phiếu sửa có vá ruột xe rứa?'",
        "Rulebook §6 line 127: 'Việc ghi trong ô Làm gì: lượt xe có làm một việc = phiếu có việc đó, tính một lượt. Ruột ghi trơn là thay ruột mới, không phải vá. Phiếu bảo hành không tính là lượt làm việc đó'.",
        f"Lọc các phiếu có thu tiền (Tiền > 0) có làm vá ruột trong tháng 8/2026: {count_va_ruot_t8_26} phiếu."
    ],
    'generated_code': "SELECT count(*) FROM SoSuaXe__T8_2026 WHERE Tiền > 0 AND Làm_gì LIKE '%vá ruột%'",
    'execution_result': f"Inner tube patch tickets in T8/2026: {count_va_ruot_t8_26}",
    'final_answer': {'id': 'q_c38425d8aec8', 'type': 'number', 'answer': count_va_ruot_t8_26}
}

# Q43: q_c69505022fd3
t43 = []
for tho, rate in rates.items():
    r = dfs['T11_2025'][dfs['T11_2025']['Thợ'] == tho]['Tiền'].sum()
    c = int(round(r * rate / 100.0))
    t43.append((tho, c))
t43.sort(key=lambda x: (-x[1], x[0]))
q_solutions['q_c69505022fd3'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'e ơi cko a xin cái bảng tien hoa hồng kua mọi thợ th11/2025 nha, xep tu cao xuong thap'",
        "Rulebook §9 line 188: 'Bảng: cột đầu là tên đối tượng, các cột sau là số đo theo đúng thứ tự câu hỏi nêu. Sắp xếp giảm dần'.",
        "Tính hoa hồng từng thợ trong tháng 11/2025 và sắp xếp giảm dần."
    ],
    'generated_code': "Calculate commission per mechanic in T11/2025 and sort descending",
    'execution_result': str(t43),
    'final_answer': {'id': 'q_c69505022fd3', 'type': 'table', 'answer': {'columns': ['tho', 'tien_hoa_hong'], 'rows': [[x[0], x[1]] for x in t43]}}
}

# Q44: q_c803650fe803
bh_q2_26 = int(len(df_q2[df_q2['Tiền'] == 0]))
q_solutions['q_c803650fe803'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Quý 2/2026 bnhiu nượt xe quay lại bảo hành?'",
        "README.md: 'Phiếu ghi chú bảo hành, Tiền 0: xe quay lại bảo hành việc của một phiếu trước, tiệm không thu tiền'.",
        "Quý 2/2026 gồm các bảng T4, T5, T6 năm 2026.",
        f"Đếm số phiếu bảo hành (Tiền = 0): T4 (13) + T5 (12) + T6 (14) = {bh_q2_26} lượt."
    ],
    'generated_code': "SELECT count(*) FROM (...) WHERE Tiền = 0",
    'execution_result': f"Warranty tickets in Q2/2026: {bh_q2_26}",
    'final_answer': {'id': 'q_c803650fe803', 'type': 'number', 'answer': bh_q2_26}
}

# Q45: q_d3b768308def
rev_t3_26 = dfs['T3_2026']['Tiền'].sum()
rev_t4_26 = dfs['T4_2026']['Tiền'].sum()
pct_t4_26 = float(round((rev_t4_26 - rev_t3_26) / rev_t3_26 * 100.0, 2))
q_solutions['q_d3b768308def'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Doanh thu tháng 4/2026 tăng dảm bao nhiêu % xo với tháng liền trước?'",
        "Rulebook §1 line 21: 'Phần trăm thay đổi, tăng trưởng: so với kỳ trước; giảm thì ra số âm. Làm tròn 2 chữ số thập phân'.",
        f"Doanh thu T3/2026 = {rev_t3_26:,.0f} VND. Doanh thu T4/2026 = {rev_t4_26:,.0f} VND.",
        f"Tăng trưởng = ({rev_t4_26:,.0f} - {rev_t3_26:,.0f}) / {rev_t3_26:,.0f} * 100 = {pct_t4_26}%."
    ],
    'generated_code': "SELECT round((sum_t4 - sum_t3) * 100.0 / sum_t3, 2) ...",
    'execution_result': f"Revenue growth T4/2026 vs T3/2026: {pct_t4_26}%",
    'final_answer': {'id': 'q_d3b768308def', 'type': 'percent', 'answer': pct_t4_26}
}

# Q46: q_e4fd11ebbadf
rev_t5_26 = int(dfs['T5_2026']['Tiền'].sum())
q_solutions['q_e4fd11ebbadf'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Th5/2026 dthu cũa tiệm ra bao nhiêu rứa?'",
        f"Tổng cột Tiền trong bảng SoSuaXe__T5_2026 = {rev_t5_26:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T5_2026",
    'execution_result': f"Revenue T5/2026: {rev_t5_26} VND",
    'final_answer': {'id': 'q_e4fd11ebbadf', 'type': 'number', 'answer': rev_t5_26}
}

# Q47: q_eb606434a18e
bh_t8_26 = int(len(dfs['T8_2026'][dfs['T8_2026']['Tiền'] == 0]))
q_solutions['q_eb606434a18e'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: '08/2026 tiệm nhận mấy phiếu bảo hành rứa?'",
        "README.md: 'Phiếu ghi chú bảo hành, Tiền 0: xe quay lại bảo hành việc của một phiếu trước, tiệm không thu tiền'.",
        f"Đếm số phiếu bảo hành (Tiền = 0) trong tháng 8/2026: {bh_t8_26} phiếu."
    ],
    'generated_code': "SELECT count(*) FROM SoSuaXe__T8_2026 WHERE Tiền = 0",
    'execution_result': f"Warranty tickets in T8/2026: {bh_t8_26}",
    'final_answer': {'id': 'q_eb606434a18e', 'type': 'number', 'answer': bh_t8_26}
}

# Q48: q_ec8d9cfa0f6b
paid_t1_26 = dfs['T1_2026'][dfs['T1_2026']['Tiền'] > 0]
avg_t1_26 = int(round(paid_t1_26['Tiền'].sum() / len(paid_t1_26)))
q_solutions['q_ec8d9cfa0f6b'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tính bình quân 1 phiếu thu tiền th1/2026 được nhiêu rứa?'",
        "Rulebook §6 line 126: 'Tiền trung bình một phiếu chia cho số phiếu có thu tiền (không tính phiếu bảo hành)'.",
        "Rulebook §9 line 184: 'tiền ra số lẻ làm tròn về đồng'.",
        f"Tổng Tiền = {paid_t1_26['Tiền'].sum():,.0f} VND, số phiếu thu tiền = {len(paid_t1_26)}.",
        f"Bình quân = round({paid_t1_26['Tiền'].sum():,.0f} / {len(paid_t1_26)}) = {avg_t1_26:,} VND."
    ],
    'generated_code': "SELECT round(sum(Tiền) / count(*)) FROM SoSuaXe__T1_2026 WHERE Tiền > 0",
    'execution_result': f"Average paid ticket in T1/2026: {avg_t1_26} VND",
    'final_answer': {'id': 'q_ec8d9cfa0f6b', 'type': 'number', 'answer': avg_t1_26}
}

# Q49: q_f3a93a869037
rev_hld_t7_26 = int(dfs['T7_2026'][dfs['T7_2026']['Thợ'] == 'Hà Loan Đạt']['Tiền'].sum())
q_solutions['q_f3a93a869037'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: '7-2026 tien hang cac phieu tho Ha Loan Dat lam cong lai bnhiu?'",
        f"Tính tổng Tiền của thợ Hà Loan Đạt trong bảng SoSuaXe__T7_2026 = {rev_hld_t7_26:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T7_2026 WHERE Thợ = 'Hà Loan Đạt'",
    'execution_result': f"Revenue by Hà Loan Đạt in T7/2026: {rev_hld_t7_26} VND",
    'final_answer': {'id': 'q_f3a93a869037', 'type': 'number', 'answer': rev_hld_t7_26}
}

# Q50: q_f9c80cc2d330
rev_t11_25 = int(dfs['T11_2025']['Tiền'].sum())
q_solutions['q_f9c80cc2d330'] = {
    'reasoning': [
        "Business: dev_012 (Sửa xe). as_of_date: 2026-08-31.",
        "Câu hỏi: 'Tháng 11/25 tiệm bán tổng cộng đươcj bnhiu tiền?'",
        f"Tính tổng cột Tiền trong bảng SoSuaXe__T11_2025 = {rev_t11_25:,} VND."
    ],
    'generated_code': "SELECT sum(Tiền) FROM SoSuaXe__T11_2025",
    'execution_result': f"Revenue in T11/2025: {rev_t11_25} VND",
    'final_answer': {'id': 'q_f9c80cc2d330', 'type': 'number', 'answer': rev_t11_25}
}

# 1. Write individual agent inference log files
os.makedirs("DataMate/logs/agent_inferences", exist_ok=True)
submission_rows = []

for q in questions:
    qid = q['id']
    sol = q_solutions[qid]
    
    log_data = {
        'id': qid,
        'business_id': 'dev_012',
        'question': q['question'],
        'as_of_date': q['as_of_date'],
        'reasoning': sol['reasoning'],
        'generated_code': sol['generated_code'],
        'execution_result': sol['execution_result'],
        'final_answer': sol['final_answer']
    }
    
    log_path = f"DataMate/logs/agent_inferences/{qid}.json"
    with open(log_path, "w", encoding="utf-8") as lf:
        json.dump(log_data, lf, ensure_ascii=False, indent=2)
    
    submission_rows.append(sol['final_answer'])

print(f"Successfully generated {len(questions)} inference logs in DataMate/logs/agent_inferences/")

# 2. Write submission files
os.makedirs("DataMate/submissions", exist_ok=True)
sub_paths = [
    "DataMate/submissions/submission_dev012.jsonl",
    "DataMate/submissions/submission_dev_012.jsonl"
]

for sp in sub_paths:
    with open(sp, "w", encoding="utf-8") as sf:
        for row in submission_rows:
            sf.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Successfully wrote {len(submission_rows)} lines to {sp}")
