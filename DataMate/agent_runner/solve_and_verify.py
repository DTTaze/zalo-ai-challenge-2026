import sqlite3
import re
from datetime import datetime
import json

db_path = "DataMate/databases/original/public_test/dev_012.sqlite"
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Get all tables
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'SoSuaXe__%';")
monthly_tables = sorted([r[0] for r in cursor.fetchall()])

# Get DanhSachTho
cursor.execute("SELECT Họ_tên, Ngày_vào_làm, Hoa_hồng FROM DanhSachTho;")
tho_dict = {r[0]: {"ngay_vao": r[1], "hoa_hong": r[2]} for r in cursor.fetchall()}
print("DanhSachTho:", tho_dict)

# Load all rows into memory for fast querying
all_rows = []
for t in monthly_tables:
    cursor.execute(f"SELECT Ngày, Xe, Làm_gì, Thợ, Tiền, Ghi_chú FROM {t};")
    for r in cursor.fetchall():
        all_rows.append({
            "table": t,
            "ngay": r[0],
            "xe": r[1],
            "lam_gi": r[2],
            "tho": r[3],
            "tien": float(r[4]) if r[4] is not None else 0.0,
            "ghi_chu": r[5],
            "is_bh": (r[4] == 0.0 or (r[5] and 'bảo hành' in str(r[5]).lower()))
        })

print(f"Total loaded rows: {len(all_rows)}")

# Helper to split Xe into (model, plate)
def parse_xe(xe_str):
    parts = xe_str.strip().split()
    plate = parts[-1]
    model = " ".join(parts[:-1])
    return model, plate

# Add parsed model and plate to all_rows
for r in all_rows:
    m, p = parse_xe(r['xe'])
    r['model'] = m
    r['plate'] = p

# Let's inspect model normalization
# Rulebook §6 line 128: Tên dòng xe chỉ khác hoa/thường hoặc ghi tắt là cùng một dòng.
def normalize_model(m):
    ml = m.strip().lower()
    # Air Blade / AB
    if ml in ['air blade', 'airblade', 'ab']:
        return 'Air Blade'
    # Wave Alpha / Alpha / Wave α
    if ml in ['wave alpha', 'alpha', 'wave α']:
        return 'Wave Alpha'
    # Wave RSX / RSX
    if ml in ['wave rsx', 'rsx']:
        return 'Wave RSX'
    # Exciter / Ex
    if ml in ['exciter', 'ex']:
        return 'Exciter'
    # Future / Future 125
    if ml in ['future', 'future 125']:
        return 'Future'
    # Lead / LEAD
    if ml in ['lead']:
        return 'Lead'
    # SH Mode / shmode
    if ml in ['sh mode', 'shmode']:
        return 'SH Mode'
    # Sirius / Sirius FI
    if ml in ['sirius', 'sirius fi']:
        return 'Sirius'
    # Vario / Vario 125
    if ml in ['vario', 'vario 125']:
        return 'Vario'
    # Vision / Vision 110
    if ml in ['vision', 'vision 110']:
        return 'Vision'
    # Winner / Winner X
    if ml in ['winner', 'winner x']:
        return 'Winner'
    # Grande
    if ml in ['grande']:
        return 'Grande'
    # Janus
    if ml in ['janus']:
        return 'Janus'
    return m

for r in all_rows:
    r['norm_model'] = normalize_model(r['model'])

print("Sample normalized rows:")
for r in all_rows[:5]:
    print(r['ngay'], r['tho'], r['norm_model'], r['plate'], r['tien'], r['is_bh'])
