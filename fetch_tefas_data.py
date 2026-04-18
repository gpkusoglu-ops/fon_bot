import sqlite3
import pandas as pd
from datetime import datetime, timedelta
from tefas import Crawler
import logging
import math
import os

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
log = logging.getLogger("tefas_db")

DB_PATH = os.path.join(os.path.dirname(__file__), "tefas_history.db")
crawler = Crawler()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS fund_prices (
            kod TEXT,
            date DATE,
            price REAL,
            UNIQUE(kod, date)
        )
    ''')
    # Create an index for fast querying by code and date
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_kod_date ON fund_prices(kod, date)')
    conn.commit()
    conn.close()

def get_latest_date():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('SELECT MAX(date) FROM fund_prices')
    result = cursor.fetchone()[0]
    conn.close()
    return result

def save_to_db(df):
    if df is None or df.empty:
        return
    
    # Sadece kod, tarih ve fiyat sütunlarını al
    if not all(col in df.columns for col in ['code', 'date', 'price']):
        log.warning("Required columns missing from TEFAS data. Skipping save.")
        return
        
    df_clean = df[['code', 'date', 'price']].copy()
    df_clean['code'] = df_clean['code'].astype(str).str.strip().str.upper()
    df_clean['date'] = pd.to_datetime(df_clean['date']).dt.strftime('%Y-%m-%d')
    df_clean['price'] = pd.to_numeric(df_clean['price'], errors='coerce')
    df_clean = df_clean.dropna(subset=['price'])
    
    conn = sqlite3.connect(DB_PATH)
    # REPLACE or IGNORE depending on if we want to overwrite. UPDATE ON CONFLICT is good.
    # df.to_sql is easier, but standard SQLite upsert is better
    
    records = list(df_clean.itertuples(index=False, name=None))
    cursor = conn.cursor()
    cursor.executemany('''
        INSERT OR REPLACE INTO fund_prices (kod, date, price) 
        VALUES (?, ?, ?)
    ''', records)
    conn.commit()
    conn.close()
    log.info(f"Saved {len(records)} price records to database.")

def fetch_chunk(start_str, end_str):
    log.info(f"Fetching TEFAS data from {start_str} to {end_str}...")
    try:
        df = crawler.fetch(start=start_str, end=end_str)
        save_to_db(df)
        return True
    except Exception as e:
        log.error(f"Error fetching TEFAS data for {start_str} - {end_str}: {e}")
        return False

def update_db(days_history=400, chunk_size=30):
    init_db()
    latest_date_str = get_latest_date()
    t_now = datetime.now()
    
    if latest_date_str:
        start_date = datetime.strptime(latest_date_str, '%Y-%m-%d') + timedelta(days=1)
        log.info(f"Database has data up to {latest_date_str}. Fetching new data from {start_date.strftime('%Y-%m-%d')}.")
    else:
        start_date = t_now - timedelta(days=days_history)
        log.info(f"Database is empty. Initializing {days_history} days of historical data from {start_date.strftime('%Y-%m-%d')}.")

    if start_date.date() > t_now.date():
        log.info("Database is completely up to date. No new data to fetch.")
        return

    # Fetch in chunks to avoid overwhelming the slow TEFAS API and parsing RAM
    current_start = start_date
    while current_start.date() <= t_now.date():
        current_end = current_start + timedelta(days=chunk_size - 1)
        if current_end.date() > t_now.date():
            current_end = t_now
            
        success = fetch_chunk(current_start.strftime('%Y-%m-%d'), current_end.strftime('%Y-%m-%d'))
        if not success:
            log.warning("Chunk failed. Continuing to next chunk...")
            
        current_start = current_end + timedelta(days=1)

if __name__ == "__main__":
    update_db()
