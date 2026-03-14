import pandas as pd
import streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import os

# --- KONFIGURASI ---
st.set_page_config(page_title="Quick Analytics & Cache", layout="wide")
CACHE_FILE = "local_omset_cache.csv"

# --- FUNGSI AMBIL DATA ---
def fetch_data():
    # Pastikan file kunci_akses.json ada di folder yang sama
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    creds = ServiceAccountCredentials.from_json_keyfile_name("kunci_akses.json", scope)
    client = gspread.authorize(creds)
    
    # Buka spreadsheet dan sheet 'omset'
    sh = client.open_by_key('1BKgc0XcUCizeO5nWNBANZHCchVmZmjNkb_O0lmzND3c')
    worksheet = sh.worksheet('omset')
    
    # Ambil semua data
    data = worksheet.get_all_values()
    df = pd.DataFrame(data[1:], columns=data[0])
    return df

# --- LOGIKA CACHE ---
if os.path.exists(CACHE_FILE):
    st.sidebar.success("✅ Menggunakan Data dari Local Cache")
    df_raw = pd.read_csv(CACHE_FILE)
else:
    st.sidebar.warning("⏳ Cache tidak ditemukan. Mengunduh dari Google Sheets...")
    df_raw = fetch_data()
    df_raw.to_csv(CACHE_FILE, index=False)
    st.sidebar.success("💾 Data berhasil disimpan ke Cache Lokal")

# Tombol Refresh Cache
if st.sidebar.button("🔄 Perbarui Data (Refresh Cache)"):
    if os.path.exists(CACHE_FILE):
        os.remove(CACHE_FILE)
    st.rerun()

# --- PEMBERSIHAN DATA (Cleaning) ---
df = df_raw.copy()
df.columns = [c.strip() for c in df.columns]

# Konversi Tanggal (Kolom TGL - Kolom E)
df['DATE_DT'] = pd.to_datetime(df['TGL'], dayfirst=True, errors='coerce')
df = df.dropna(subset=['DATE_DT'])

# Konversi Angka
for col in ['NET_AMOUNT', 'HPP1']:
    df[col] = pd.to_numeric(df[col].astype(str).str.replace('.', '').str.replace(',', '.'), errors='coerce').fillna(0)

# Filter Periode: Feb 2025 sd Maret 2026
df = df[(df['DATE_DT'] >= '2025-02-01') & (df['DATE_DT'] <= '2026-03-31')]
df = df.sort_values('DATE_DT')
df['BULAN'] = df['DATE_DT'].dt.strftime('%Y-%m')

# --- DISPLAY UI ---
st.title("📊 Laporan Penjualan & Margin")

# 1. GRAFIK TIME SERIES OMSET
st.subheader("📈 Tren Omset Bulanan (Feb 2025 - Mar 2026)")
omset_trend = df.groupby('BULAN')['NET_AMOUNT'].sum().reset_index()
st.line_chart(data=omset_trend, x='BULAN', y='NET_AMOUNT')

# 2. TABEL MARGIN PER BULAN
st.subheader("📋 Ringkasan Margin Bulanan")
margin_table = df.groupby('BULAN').agg({
    'NET_AMOUNT': 'sum',
    'HPP1': 'sum'
}).reset_index()
margin_table['MARGIN_RP'] = margin_table['NET_AMOUNT'] - margin_table['HPP1']
margin_table['MARGIN_%'] = (margin_table['MARGIN_RP'] / margin_table['NET_AMOUNT'] * 100).fillna(0)

# Formatting Rupiah untuk Tampilan Tabel
disp_table = margin_table.copy()
for col in ['NET_AMOUNT', 'HPP1', 'MARGIN_RP']:
    disp_table[col] = disp_table[col].apply(lambda x: f"Rp {x:,.0f}")
disp_table['MARGIN_%'] = disp_table['MARGIN_%'].apply(lambda x: f"{x:.2f}%")
st.table(disp_table)

# 3. TABEL DATA MENTAH (Tampil dari Sheet Omset)
st.divider()
st.subheader("📄 Data Mentah (Sheet Omset)")
st.write(f"Menampilkan {len(df_raw)} baris data dari cache.")
st.dataframe(df_raw.head(1000)) # Tampilkan 1000 baris pertama untuk performa
