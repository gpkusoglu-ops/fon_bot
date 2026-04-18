import pandas as pd
import numpy as np
import glob
import os
import re
from datetime import datetime, timedelta
import sqlite3

def load_price_history(db_path="/Users/alimacpc/fon/tefas_history.db"):
    """Loads fund prices from sqlite database if available to compute exact forward returns."""
    if not os.path.exists(db_path):
        print(f"Birim fiyat DB bulunamadı: {db_path}")
        return None
    try:
        conn = sqlite3.connect(db_path)
        query = "SELECT kod, date, price FROM fund_prices"
        df = pd.read_sql_query(query, conn)
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date')
        conn.close()
        return df
    except Exception as e:
        print(f"DB Okuma Hatası: {e}")
        return None

def get_forward_return(prices_df, fund_code, start_date, end_date):
    """Calculates the pure return of a fund between two dates using unit prices."""
    if prices_df is None: return 0.0
    
    fund_data = prices_df[prices_df['kod'] == fund_code]
    if fund_data.empty: return 0.0
    
    # Get price strictly <= start_date (latest available before start)
    start_slice = fund_data[fund_data['date'] <= start_date]
    if start_slice.empty: return 0.0
    p_start = start_slice.iloc[-1]['price']
    
    # Get price strictly <= end_date (latest available before end)
    end_slice = fund_data[fund_data['date'] <= end_date]
    if end_slice.empty: return 0.0
    p_end = end_slice.iloc[-1]['price']
    
    if p_start <= 0: return 0.0
    return (p_end - p_start) / p_start

def run_kelly_backtest(t_data_cache, signal_dates, prices_df, sharpe_mult, flow_ratio_min, zskor_max, max_basket_size=3, verbose=False):
    if len(signal_dates) < 2:
        print("Yeterli geçmiş veri (Aşama T0 ve T1) bulunamadı.")
        return 0, 0
    
    capital = 1000000.0
    equity_curve = [capital]
    dates_tracked = [signal_dates[0][0]]
    
    held_funds = [] # Portfolio held from previous day's decision (1-day Valor)
    
    for i in range(len(signal_dates) - 1):
        t0_date, t0_file = signal_dates[i]
        t1_date, t1_file = signal_dates[i+1] # Next available rebalance day
        if verbose: print(f"\n--- 🗓️ TARİH: {t0_date.strftime('%Y-%m-%d')} -> {t1_date.strftime('%Y-%m-%d')} ---")
        
        # 1. Simulate Forward PnL using the funds WE ALREADY HOLD (T-1 decision)
        step_pnl = 0.0
        if held_funds:
            weight_per_fund = 1.0 / len(held_funds) 
            if verbose: print(f"💰 Taşınan (Valörlü) Fonlar: {', '.join(held_funds)}")
            
            # OPTIMIZATION: Read T1 Excel ONCE per day, not per fund
            t1_returns_dict = {}
            df_t1 = t_data_cache.get(t1_file)
            if df_t1 is not None:
                if '1_hafta' in df_t1.columns:
                    t1_returns_dict = df_t1.set_index('Kod')['1_hafta'].to_dict()
                elif 'Haftalık Getiri (%)' in df_t1.columns: # Support new Fintables format
                    t1_returns_dict = df_t1.set_index('Kod')['Haftalık Getiri (%)'].to_dict()
            
            for fund in held_funds:
                ret = get_forward_return(prices_df, fund, t0_date, t1_date)
                if ret == 0.0:
                   # Fast O(1) dictionary lookup instead of slow pd.read_excel & boolean mask
                   ret_val = t1_returns_dict.get(fund)
                   if ret_val is not None:
                       try:
                           ret = float(ret_val) / 100.0
                       except:
                           pass
                
                if verbose: print(f"  > {fund} Valörlü Getiri: %{ret*100:.2f}")
                step_pnl += (ret * weight_per_fund)
        else:
            if verbose: print("🛏️ Nakitte (CASH) bekleniyor, getiri: %0.00")
            
        # Update Capital
        capital = capital * (1 + step_pnl)
        if verbose: print(f"💵 Dönem Sonu Kasa: {capital:,.0f} TL (Dönem Kârı: %{step_pnl*100:.2f})")
        equity_curve.append(capital)
        dates_tracked.append(t1_date)
        
        # 2. Read T0 Signals for TOMORROW'S portfolio (T+1 Valor Target)
        df = t_data_cache.get(t0_file)
        if df is None:
            held_funds = [] # Error reading, move to cash
            continue
            
        # 3. Apply Core Filters
        for col in ["1_hafta", "1_ay", "zskor_1ay", "FlowRatio", "sharpe_orani", "maksimum_kayip_52_hafta"]:
            if col not in df.columns:
                df[col] = 0.0
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
            
        toxic_funds = ['GUK', 'GUM'] # Hardcoded blockers from telegram_bot.py
        
        pool = df[
            (df["zskor_1ay"] < zskor_max) & 
            (df["FlowRatio"] >= flow_ratio_min) &
            (df["1_hafta"] > 0) &
            (df["maksimum_kayip_52_hafta"] >= -5.0) &
            (~df["Kod"].isin(toxic_funds))
        ].copy()
        
        # Ensure rank_score exists for sorting (LOWER is better)
        if "rank_score_w1_m1" not in pool.columns:
            pool["rank_score_w1_m1"] = 9999.0
        pool["rank_score_w1_m1"] = pd.to_numeric(pool["rank_score_w1_m1"], errors="coerce").fillna(9999.0)
        pool.loc[pool["rank_score_w1_m1"] <= 0, "rank_score_w1_m1"] = 9999.0
        
        # Exact Heikin Bot sorting logic
        pool = pool.sort_values(by=["rank_score_w1_m1", "1_ay"], ascending=[True, False]).head(max_basket_size)
        # 4. Generate Target Portfolio 
        if pool.empty:
            held_funds = []
            if verbose: print(f"🛒 Bugün Sonu Emir Yok. Yarına Nakite Dönülüyor.\n")
        else:
            held_funds = pool['Kod'].tolist()
            weight_pct = 100.0 / len(held_funds) if len(held_funds) > 0 else 0.0
            if verbose: 
                print(f"🛒 Bugün T0 Kapanış Emri (Yarın Gerçekleşecek Sepet): {', '.join(held_funds)}")
                for _, row in pool.iterrows():
                    print(f"      📌 {row['Kod']} -> Ağırlık: %{weight_pct:.2f} | Getiri(1A): %{row['1_ay']:.2f} | Sıcak Para(Flow): {row['FlowRatio']:.2f} | Z-Skor: {row['zskor_1ay']:.2f} | Max Kayıp: %{row['maksimum_kayip_52_hafta']:.2f}")
                print("")
        
    total_ret = (capital - 1000000.0) / 1000000.0
    
    # Calculate Max Drawdown
    peak = equity_curve[0]
    max_dd = 0.0
    for value in equity_curve:
        if value > peak:
            peak = value
        dd = (peak - value) / peak
        if dd > max_dd:
            max_dd = dd
            
    return total_ret, max_dd

if __name__ == "__main__":
    print("# SAF VERİ ÖLÇÜTLERİYLE KAPSAMLI OPTİMİZASYON VE TRADE LOGLARI")
    print("Sermaye: 1,000,000 TL | T+1 Valör Simülasyonu Açık\n")
    
    # PRE-LOAD AND CACHE ALL DATA EXTERNALLY
    files = glob.glob("/Users/alimacpc/fon/Fintables_Analiz_Raporu_*.xlsx")
    date_pattern = r'Fintables_Analiz_Raporu_(\d{4}-\d{2}-\d{2})\.xlsx'
    
    signal_dates = []
    t_data_cache = {}
    
    for f in files:
        match = re.search(date_pattern, f)
        if match:
            date_str = match.group(1)
            signal_dates.append((pd.to_datetime(date_str), f))
            try:
                t_data_cache[f] = pd.read_excel(f)
            except:
                pass
            
    signal_dates.sort(key=lambda x: x[0])
    prices_df = load_price_history()
    
    flow_ratios_to_test = [0.5, 0.7, 0.8, 0.9] 
    zskor_limits_to_test = [2.5, 3.0, 3.5]
    basket_sizes = [2, 3, 5]
    
    results = []
    
    for b in basket_sizes:
        for f in flow_ratios_to_test:
            for z in zskor_limits_to_test:
                print(f"\n========================================================")
                print(f"## TEST PARAMETRELERİ: FlowRatio > {f} | Z-Skor < {z} | Sepet: {b} Fon")
                print(f"========================================================")
                ret, dd = run_kelly_backtest(
                    t_data_cache=t_data_cache, 
                    signal_dates=signal_dates, 
                    prices_df=prices_df,
                    sharpe_mult=1.0, 
                    flow_ratio_min=f, 
                    zskor_max=z, 
                    max_basket_size=b, 
                    verbose=True
                )
                results.append({
                    "Basket": b,
                    "FlowMin": f,
                    "ZMax": z,
                    "Return": ret,
                    "Drawdown": dd
                })
                print(f"\n=> Dönem Sonu Getiri: %{ret*100:.2f} | Max Drawdown: -%{dd*100:.2f}\n")
                
    results.sort(key=lambda x: (x["Return"], -x["Drawdown"]), reverse=True)
    
    print("\n# 🏆 OPTİMİZASYON LİDERLİK TABLOSU (TÜM SONUÇLAR)")
    for i, r in enumerate(results):
        print(f"{i+1}. Sepet: {r['Basket']} Fon | FlowRatio > {r['FlowMin']} | Z-Score < {r['ZMax']} => Getiri: %{r['Return']*100:.2f} | Drawdown: -%{r['Drawdown']*100:.2f}")
