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

# Load SQLite database
conn = sqlite3.connect("DataMate/databases/original/public_test/dev_002.sqlite")
cursor = conn.cursor()
tables = [r[0] for r in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() if r[0].startswith("BanHang")]

print(f"Loading {len(tables)} tables...")
dfs = []
for t in tables:
    dfs.append(pd.read_sql(f"SELECT * FROM `{t}`", conn))
df_raw = pd.concat(dfs, ignore_index=True)
df_raw = df_raw[df_raw['Mã_đơn_hàng'] != 'Mã đơn hàng'].copy()

# Deduplicate identical rows within the same order (Rulebook §8, line 160)
subset_cols = ['Mã_đơn_hàng', 'Ngày_đặt_hàng', 'Trạng_thái_đơn_hàng', 'Tên_khách_hàng', 'Tên_sản_phẩm', 'Số_lượng_sản_phẩm', 'Giá_sản_phẩm', 'Tổng_tiền', 'Đơn_vị_tính']
df_raw = df_raw.drop_duplicates(subset=subset_cols, keep='first').copy()

# Clean fields
df_raw['revenue_line'] = df_raw['Tổng_tiền'].apply(parse_money)
df_raw['qty_line'] = df_raw['Số_lượng_sản_phẩm'].apply(parse_qty)
df_raw['date_order'] = df_raw['Ngày_đặt_hàng'].str.strip()

# Order status mapping
order_statuses = df_raw.groupby('Mã_đơn_hàng')['Trạng_thái_đơn_hàng'].first()
# Cancelled: 'Đã hủy'
cancelled_order_ids = set(order_statuses[order_statuses.str.lower().str.contains(r'hủy|huỷ')].index)
# Returned: 'Đã hoàn hàng' / 'trả hàng'
returned_order_ids = set(order_statuses[order_statuses.str.lower().str.contains(r'hoàn hàng|trả')].index)

invalid_order_ids = cancelled_order_ids.union(returned_order_ids)

print(f"Total orders: {len(order_statuses)}")
print(f"Cancelled orders: {len(cancelled_order_ids)}")
print(f"Returned orders: {len(returned_order_ids)}")
print(f"Valid orders: {len(order_statuses) - len(invalid_order_ids)}")

# Flag valid orders
df_raw['is_valid_order'] = ~df_raw['Mã_đơn_hàng'].isin(invalid_order_ids)
df_raw['is_cancelled_order'] = df_raw['Mã_đơn_hàng'].isin(cancelled_order_ids)
df_raw['is_returned_order'] = df_raw['Mã_đơn_hàng'].isin(returned_order_ids)

# Parse items & toppings
# For any row with ' + ', split into main item and topping
def extract_main_item(prod_str):
    if '+' in prod_str:
        return prod_str.split('+', 1)[0].strip()
    return prod_str.strip()

df_raw['main_item_name'] = df_raw['Tên_sản_phẩm'].apply(extract_main_item)

# Unit conversion
# Bánh croissant / Bánh tiramisu: 1 hộp = 6 cái
def get_base_units(prod_name, qty, dvt):
    dvt_str = str(dvt).strip().lower()
    p_lower = prod_name.lower()
    if 'croissant' in p_lower or 'tiramisu' in p_lower:
        if 'hộp' in dvt_str or 'hop' in dvt_str:
            return qty * 6
    return qty

df_raw['qty_base'] = df_raw.apply(lambda r: get_base_units(r['main_item_name'], r['qty_line'], r['Đơn_vị_tính']), axis=1)

print("Data processing pipeline ready.")
