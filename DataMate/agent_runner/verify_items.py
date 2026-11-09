import sqlite3
import pandas as pd
import re

conn = sqlite3.connect("DataMate/databases/original/public_test/dev_002.sqlite")

def extract_main_item(prod_str):
    if '+' in prod_str:
        return prod_str.split('+', 1)[0].strip()
    return prod_str.strip()

# Check BanHang_T3_2025 for Nước ép cam (M)
df_t3 = pd.read_sql("SELECT * FROM BanHang_T3_2025 WHERE Mã_đơn_hàng != 'Mã đơn hàng'", conn)
df_t3['main_item'] = df_t3['Tên_sản_phẩm'].apply(extract_main_item)
cam_items = df_t3[df_t3['main_item'].str.lower().str.contains('cam')]['main_item'].unique()
print("Cam items in T3_2025:", cam_items)

# Check BanHang_T2_2025 for Cà phê sữa (M)
df_t2 = pd.read_sql("SELECT * FROM BanHang_T2_2025 WHERE Mã_đơn_hàng != 'Mã đơn hàng'", conn)
df_t2['main_item'] = df_t2['Tên_sản_phẩm'].apply(extract_main_item)
cf_items = df_t2[df_t2['main_item'].str.lower().str.contains('sữa')]['main_item'].unique()
print("Sữa items in T2_2025:", cf_items)

# Check BanHang_T4_2026 for Latte (M)
df_t4 = pd.read_sql("SELECT * FROM BanHang_T4_2026 WHERE Mã_đơn_hàng != 'Mã đơn hàng'", conn)
df_t4['main_item'] = df_t4['Tên_sản_phẩm'].apply(extract_main_item)
latte_items = df_t4[df_t4['main_item'].str.lower().str.contains('latte')]['main_item'].unique()
print("Latte items in T4_2026:", latte_items)
