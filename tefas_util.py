from tefas import Crawler
import pandas as pd
import logging
import os
import time
import pickle
from datetime import datetime, timedelta

log = logging.getLogger("tefas_util")

CACHE_FILE = "tefas_cache.pkl"
CACHE_EXPIRY = 12 * 3600  # 12 hours

# Added as fallback/primary for 2H and 3H
YIELD_2_FILE = "fintables_mutual_yield-2.xlsx"
YIELD_3_FILE = "fintables_mutual_yield-3.xlsx"

def load_excel_yields():
    """Reads 2H and 3H yields from provided Excel files."""
    yields = {}
    
    # 2-Week (Yield-2)
    if os.path.exists(YIELD_2_FILE):
        try:
            df = pd.read_excel(YIELD_2_FILE, sheet_name="data")
            if "Kod" in df.columns and "Seçilen Aralık (%)" in df.columns:
                for _, row in df.iterrows():
                    kod = str(row["Kod"]).strip().upper()
                    val = pd.to_numeric(row["Seçilen Aralık (%)"], errors="coerce")
                    if pd.notna(val):
                        if kod not in yields: yields[kod] = {}
                        yields[kod]["2_hafta_t"] = val / 100.0
            log.info(f"Loaded 2-week data from {YIELD_2_FILE}")
        except Exception as e:
            log.warning(f"Failed to read {YIELD_2_FILE}: {e}")

    # 3-Week (Yield-3)
    if os.path.exists(YIELD_3_FILE):
        try:
            df = pd.read_excel(YIELD_3_FILE, sheet_name="data")
            if "Kod" in df.columns and "Seçilen Aralık (%)" in df.columns:
                for _, row in df.iterrows():
                    kod = str(row["Kod"]).strip().upper()
                    val = pd.to_numeric(row["Seçilen Aralık (%)"], errors="coerce")
                    if pd.notna(val):
                        if kod not in yields: yields[kod] = {}
                        yields[kod]["3_hafta_t"] = val / 100.0
            log.info(f"Loaded 3-week data from {YIELD_3_FILE}")
        except Exception as e:
            log.warning(f"Failed to read {YIELD_3_FILE}: {e}")
            
    return yields

def load_cache():
    if os.path.exists(CACHE_FILE):
        if time.time() - os.path.getmtime(CACHE_FILE) < CACHE_EXPIRY:
            try:
                with open(CACHE_FILE, "rb") as f:
                    log.info(f"Loading TEFAS data from cache ({CACHE_FILE})...")
                    return pickle.load(f)
            except Exception as e:
                log.warning(f"Failed to load cache: {e}")
    return None

def save_cache(data):
    try:
        with open(CACHE_FILE, "wb") as f:
            pickle.dump(data, f)
            log.info(f"TEFAS data saved to cache ({CACHE_FILE}).")
    except Exception as e:
        log.warning(f"Failed to save cache: {e}")

def get_closest_trading_day_price(crawler, target_date, max_lookback=10):
    for i in range(max_lookback):
        date_str = (target_date - timedelta(days=i)).strftime("%Y-%m-%d")
        log.info(f"Checking TEFAS for {date_str}...")
        df = crawler.fetch(start=date_str, end=date_str)
        if df is not None and not df.empty:
            return df
    return pd.DataFrame()

def fetch_tefas_returns_crawler(fund_codes: list[str]):
    """
    Fetches exactly 2-week and 3-week returns using extremely fast discrete dates.
    Uses a 12-hour local pickle cache for speed.
    """
    cached_results = load_cache() or []
    df_cached = pd.DataFrame(cached_results)
    
    missing_codes = fund_codes
    if not df_cached.empty and 'Kod' in df_cached.columns:
        cached_codes = set(df_cached['Kod'].tolist())
        missing_codes = [c for c in fund_codes if c not in cached_codes]
        
        if not missing_codes:
            log.info("All requested funds found in cache.")
            return df_cached[df_cached['Kod'].isin(fund_codes)]
        
        log.info(f"Cache present but missing {len(missing_codes)} funds. Fetching missing...")

    if not missing_codes:
        return df_cached[df_cached['Kod'].isin(fund_codes)] if not df_cached.empty else pd.DataFrame()

    print(f"PROGRESS:62:Hızlı TEFAS sorgusu başlatılıyor (Getiri + Cashflow) ({len(missing_codes)} eksik fon)...", flush=True)
    crawler = Crawler()
    t_now = datetime.now()
    
    print("PROGRESS:63:Mevcut gün (T) pay fiyatları TEFAS'tan çekiliyor...", flush=True)
    df_now = get_closest_trading_day_price(crawler, t_now)
    if not df_now.empty and 'date' in df_now.columns:
        actual_now_date = pd.to_datetime(df_now['date'].iloc[0])
    else:
        actual_now_date = t_now

    t_1 = actual_now_date - timedelta(days=1)
    t_7 = actual_now_date - timedelta(days=7)
    t_14 = actual_now_date - timedelta(days=14)
    t_21 = actual_now_date - timedelta(days=21)
    t_30 = actual_now_date - timedelta(days=30)
    
    print("PROGRESS:64:Haftalık (1H) getiri ve nakit akışı verileri hesaplanıyor...", flush=True)
    df_1 = get_closest_trading_day_price(crawler, t_1)
    df_7 = get_closest_trading_day_price(crawler, t_7)
    
    print("PROGRESS:66:Çoklu Zaman Dilimi (MTF: 2H ve 3H) hacimleri indiriliyor...", flush=True)
    df_14 = get_closest_trading_day_price(crawler, t_14)
    df_21 = get_closest_trading_day_price(crawler, t_21)
    
    print("PROGRESS:69:Aylık (1A) makro büyüme rasyoları cross-check ediliyor...", flush=True)
    df_30 = get_closest_trading_day_price(crawler, t_30)

    results = []
    if not df_now.empty and not df_14.empty and not df_21.empty: # Minimum requirements for core script
        # Required columns mapping
        cols = ['code', 'price', 'number_of_shares']
        merged = df_now[cols].rename(columns={'price': 'p0', 'number_of_shares': 's0'})
        
        if not df_1.empty:
            merged = merged.merge(df_1[cols].rename(columns={'price': 'p1', 'number_of_shares': 's1'}), on='code', how='inner')
        else:
            merged['s1'] = merged['s0']
            
        if not df_7.empty:
            merged = merged.merge(df_7[cols].rename(columns={'price': 'p7', 'number_of_shares': 's7'}), on='code', how='inner')
        else:
            merged['s7'] = merged['s0']
            
        merged = merged.merge(df_14[cols].rename(columns={'price': 'p14', 'number_of_shares': 's14'}), on='code', how='inner')
        merged = merged.merge(df_21[cols].rename(columns={'price': 'p21', 'number_of_shares': 's21'}), on='code', how='inner')
        
        if not df_30.empty:
            merged = merged.merge(df_30[cols].rename(columns={'price': 'p30', 'number_of_shares': 's30'}), on='code', how='inner')
        else:
            merged['s30'] = merged['s0']
            
        # Returns
        merged['2_hafta_t'] = (merged['p0'].astype(float) / merged['p14'].astype(float)) - 1
        merged['3_hafta_t'] = (merged['p0'].astype(float) / merged['p21'].astype(float)) - 1
        
        # Cash Flows (FlowRatio equivalent per timeframe) -> (Shares_Now - Shares_Past) / Shares_Past
        merged['flow_1d_t'] = (merged['s0'].astype(float) - merged['s1'].astype(float)) / merged['s1'].astype(float)
        merged['flow_1w_t'] = (merged['s0'].astype(float) - merged['s7'].astype(float)) / merged['s7'].astype(float)
        merged['flow_2w_t'] = (merged['s0'].astype(float) - merged['s14'].astype(float)) / merged['s14'].astype(float)
        merged['flow_3w_t'] = (merged['s0'].astype(float) - merged['s21'].astype(float)) / merged['s21'].astype(float)
        merged['flow_1m_t'] = (merged['s0'].astype(float) - merged['s30'].astype(float)) / merged['s30'].astype(float)
        
        # Absolute Volume Flows (TL) -> (Shares_Now - Shares_Past) * Price_Now
        merged['vol_1d_t'] = (merged['s0'].astype(float) - merged['s1'].astype(float)) * merged['p0'].astype(float)
        merged['vol_1w_t'] = (merged['s0'].astype(float) - merged['s7'].astype(float)) * merged['p0'].astype(float)
        merged['vol_2w_t'] = (merged['s0'].astype(float) - merged['s14'].astype(float)) * merged['p0'].astype(float)
        merged['vol_3w_t'] = (merged['s0'].astype(float) - merged['s21'].astype(float)) * merged['p0'].astype(float)
        merged['vol_1m_t'] = (merged['s0'].astype(float) - merged['s30'].astype(float)) * merged['p0'].astype(float)
        
        merged = merged.rename(columns={'code': 'Kod'})
        
        out_df = merged[merged['Kod'].isin(missing_codes)]
        if not out_df.empty:
            for _, row in out_df.iterrows():
                results.append({
                    "Kod": row["Kod"],
                    "2_hafta_t": row.get("2_hafta_t", pd.NA),
                    "3_hafta_t": row.get("3_hafta_t", pd.NA),
                    "flow_1d_t": row.get("flow_1d_t", pd.NA),
                    "flow_1w_t": row.get("flow_1w_t", pd.NA),
                    "flow_2w_t": row.get("flow_2w_t", pd.NA),
                    "flow_3w_t": row.get("flow_3w_t", pd.NA),
                    "flow_1m_t": row.get("flow_1m_t", pd.NA),
                    "vol_1d_t": row.get("vol_1d_t", pd.NA),
                    "vol_1w_t": row.get("vol_1w_t", pd.NA),
                    "vol_2w_t": row.get("vol_2w_t", pd.NA),
                    "vol_3w_t": row.get("vol_3w_t", pd.NA),
                    "vol_1m_t": row.get("vol_1m_t", pd.NA)
                })
            
            all_results = cached_results + results
            save_cache(all_results)
            print("PROGRESS:72:Hızlı TEFAS sorgusu (Multi-Timeframe CashFlow dahil) başarıyla tamamlandı.", flush=True)
            
            df_all = pd.DataFrame(all_results)
            return df_all[df_all['Kod'].isin(fund_codes)]

    # Hata veya veri yoksa, en azından cache'te olanları dön
    return df_cached[df_cached['Kod'].isin(fund_codes)] if not df_cached.empty else pd.DataFrame()

def enrich_with_tefas(df: pd.DataFrame, top_n: int = 50):
    """
    Enriches the dataframe candidate funds with TEFAS-sourced returns.
    Prioritizes local Excel files for 2H and 3H if available.
    """
    if df.empty: return df
    
    # 1. First, try to get 2H/3H from local Excel files (Quick & Reliable)
    excel_yields = load_excel_yields()
    if excel_yields:
        match_count = 0
        for idx, row in df.iterrows():
            kod = str(row["Kod"]).strip().upper()
            if kod in excel_yields:
                match_count += 1
                for col, val in excel_yields[kod].items():
                    target_col = col.replace("_t", "") # 2_hafta
                    if target_col not in df.columns:
                        df[target_col] = pd.Series(dtype='float64')
                    df.at[idx, target_col] = val
        log.info(f"Enriched {match_count} funds with 2H/3H from local Excel fallbacks.")
    else:
        log.info("No local Excel yield data found to enrich.")

    # 2. Then, fetch missing data via TEFAS Crawler/Cache
    candidate_codes = df.head(top_n)["Kod"].tolist()
    log.info(f"Enriching top {len(candidate_codes)} funds with TEFAS data (Caching enabled)...")
    tefas_data = fetch_tefas_returns_crawler(candidate_codes)
    
    if not tefas_data.empty:
        tefas_data = tefas_data.drop_duplicates(subset=['Kod'])
        df = df.merge(tefas_data, on="Kod", how="left")
        
        for col in ["1_hafta", "2_hafta", "3_hafta", "1_ay"]:
            t_col = col + "_t"
            if t_col in df.columns:
                # FIX: Initialize column if missing, otherwise fillna
                if col not in df.columns:
                    df[col] = df[t_col]
                else:
                    df[col] = df[col].fillna(df[t_col])
                     
        temp_cols = [c for c in df.columns if c.endswith("_t") and not (c.startswith("flow_") or c.startswith("vol_"))]
        df = df.drop(columns=temp_cols, errors="ignore")
        
    return df
