import yfinance as yf
import pandas as pd
import warnings
import json
import os
import argparse
from datetime import datetime
from ta.trend import EMAIndicator

warnings.filterwarnings('ignore')

def calculate_heikin_ashi(df):
    ha_df = df.copy()
    ha_df['HA_Close'] = (df['Open'] + df['High'] + df['Low'] + df['Close']) / 4
    
    # Initialize HA_Open
    ha_df['HA_Open'] = 0.0
    ha_df['HA_Open'].iloc[0] = (df['Open'].iloc[0] + df['Close'].iloc[0]) / 2
    
    # Calculate HA_Open iteratively
    for i in range(1, len(df)):
        ha_df['HA_Open'].iloc[i] = (ha_df['HA_Open'].iloc[i-1] + ha_df['HA_Close'].iloc[i-1]) / 2
        
    ha_df['HA_High'] = ha_df[['High', 'HA_Open', 'HA_Close']].max(axis=1)
    ha_df['HA_Low'] = ha_df[['Low', 'HA_Open', 'HA_Close']].min(axis=1)
    
    import numpy as np
    ha_df['HA_Color'] = np.where(ha_df['HA_Close'] > ha_df['HA_Open'], 'Green', 'Red')
    return ha_df

def analyze_bist(symbol="XU100.IS"):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {symbol} verileri çekiliyor...")
    
    proxy_map = {
        "XBLSM.IS": "TTE",   # Teknoloji
        "XGMYO.IS": "RYF"    # GYO
    }

    try:
        if symbol in proxy_map:
            import sqlite3
            proxy_fund = proxy_map[symbol]
            db_path = os.path.join(os.path.dirname(__file__), "..", "tefas_history.db")
            conn = sqlite3.connect(db_path)
            query = f"SELECT date, price as Close, price as Open, price as High, price as Low FROM fund_prices WHERE kod='{proxy_fund}' ORDER BY date ASC"
            daily_data = pd.read_sql_query(query, conn)
            conn.close()
            
            if daily_data.empty:
                print(f"Hata: {symbol} (Proxy: {proxy_fund}) tefas_history.db bulunamadı.")
                return None
                
            daily_data['date'] = pd.to_datetime(daily_data['date'])
            daily_data.set_index('date', inplace=True)
            
            # Resample proxy data to weekly
            weekly_data = daily_data.resample('W').last().dropna()
            
        else:
            # Fetch daily data via yfinance for normal indices
            daily_data = yf.download(symbol, period="1y", interval="1d", progress=False)
            if daily_data.empty:
                print(f"Hata: {symbol} için yfinance verisi alınamadı.")
                return None
            # Fix for yfinance multi-index columns in newer versions
            if isinstance(daily_data.columns, pd.MultiIndex):
                daily_data.columns = [col[0] for col in daily_data.columns]
                
            # Fetch weekly data
            weekly_data = yf.download(symbol, period="2y", interval="1wk", progress=False)
            if isinstance(weekly_data.columns, pd.MultiIndex):
                weekly_data.columns = [col[0] for col in weekly_data.columns]
            
    except Exception as e:
        print(f"YFinance Bağlantı Hatası: {e}")
        return None

    # Calculate Heikin Ashi
    ha_daily = calculate_heikin_ashi(daily_data)
    ha_weekly = calculate_heikin_ashi(weekly_data)
    
    if len(ha_daily) < 2 or len(ha_weekly) < 2:
        print(f"Hata: {symbol} için Heikin Ashi hesaplanacak yeterli veri yok (En az 2 mum gerekli).")
        return None
    
    # Extract Raw Price Change
    try:
        # Daily Return
        if len(daily_data) >= 2:
            last_close = daily_data['Close'].iloc[-1]
            prev_close = daily_data['Close'].iloc[-2]
            daily_pct = ((last_close - prev_close) / prev_close) * 100
        else:
            last_close = 0
            daily_pct = 0
            
        # Weekly Return
        if len(weekly_data) >= 2:
            last_w_close = weekly_data['Close'].iloc[-1]
            prev_w_close = weekly_data['Close'].iloc[-2]
            weekly_pct = ((last_w_close - prev_w_close) / prev_w_close) * 100
        else:
            weekly_pct = 0
    except:
        last_close = 0
        daily_pct = 0
        weekly_pct = 0

    print(f"Daily Pct: %{daily_pct:.2f} | Weekly Pct: %{weekly_pct:.2f} | Last Close: {last_close:.2f}")

    # Check Daily (Last 2 completed candles, or last completed + current)
    # yfinance includes the current day as the last row if market is open
    last_daily_color = ha_daily['HA_Color'].iloc[-1]
    prev_daily_color = ha_daily['HA_Color'].iloc[-2]
    
    daily_green = last_daily_color == 'Green'
    prev_daily_green = prev_daily_color == 'Green'
    consecutive_2_daily_green = daily_green and prev_daily_green
    
    # Check Weekly
    last_weekly_color = ha_weekly['HA_Color'].iloc[-1]
    weekly_green = last_weekly_color == 'Green'
    
    # Signal Logic
    hisse_fonu_al = consecutive_2_daily_green and weekly_green
    
    # Exit Logic (2 Daily Red)
    daily_red = last_daily_color == 'Red'
    prev_daily_red = prev_daily_color == 'Red'
    consecutive_2_daily_red = daily_red and prev_daily_red
    
    try:
        ha_daily['Pct_Change'] = daily_data['Close'].pct_change() * 100
        last_5_days = []
        for idx, row in ha_daily.tail(5).iloc[::-1].iterrows():
            last_5_days.append({
                "date": idx.strftime("%d.%m"),
                "pct": float(row['Pct_Change']) if pd.notna(row['Pct_Change']) else 0.0,
                "color": row['HA_Color']
            })
    except Exception as e:
        last_5_days = []

    print("\n========= HEIKIN ASHI ANALİZİ =========")
    print(f"Son Haftalık Mum: {last_weekly_color}")
    print(f"Son Günlük Mum: {last_daily_color}")
    print(f"Bir Önceki Günlük Mum: {prev_daily_color}")
    print("---------------------------------------")
    
    signal = "BEKLE (Nötr)"
    if hisse_fonu_al:
        signal = "🟢 AL / ÖNER (Hisse Fonu)"
    elif consecutive_2_daily_red:
        signal = "🔴 SAT / ÇIKIŞ (Hisse Fonu Dahil Tüm Riskli Varlıklar)"
        
    print(f"SONUÇ SİNYALİ: {signal}")
    print("=======================================\n")
    
    return {
        "symbol": symbol,
        "daily_green_2x": consecutive_2_daily_green,
        "weekly_green": weekly_green,
        "signal_al": hisse_fonu_al,
        "signal_sat": consecutive_2_daily_red,
        "signal_text": signal,
        "last_weekly_color": last_weekly_color,
        "last_daily_color": last_daily_color,
        "prev_daily_color": prev_daily_color,
        "history_5d": last_5_days,
        "fiyat": float(last_close) if pd.notna(last_close) else 0.0,
        "getiri": float(daily_pct) if pd.notna(daily_pct) else 0.0,
        "getiri_1h": float(weekly_pct) if pd.notna(weekly_pct) else 0.0,
        "timestamp": datetime.now().isoformat()
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", type=str, default="XU100.IS", help="BIST sembolü (Örn: XU100.IS)")
    parser.add_argument("--save", action="store_true", help="Sonucu macro_state.json dosyasına kaydet")
    args = parser.parse_args()
    
    result = analyze_bist(args.symbol)
    
    if result and args.save:
        # Load existing state
        state_file = os.path.join(os.path.dirname(__file__), "..", "macro_state.json")
        try:
            with open(state_file, "r") as f:
                state = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            state = {}
            
        state[args.symbol] = {
            "sinyal": "AL" if result["signal_al"] else ("SAT" if result["signal_sat"] else "NÖTR"),
            "fiyat": result["fiyat"] if "fiyat" in result else 0.0,
            "getiri": result["getiri"] if "getiri" in result else 0.0,
            "getiri_1h": result["getiri_1h"] if "getiri_1h" in result else 0.0,
            "tarih": result["timestamp"],
            "ha_weekly": result["last_weekly_color"],
            "ha_daily_1": result["last_daily_color"],  # Last completed daily
            "ha_daily_2": result["prev_daily_color"],  # Previous completed daily
            "grafik_link": "Heikin Ashi (Local Script)"
        }
        
        with open(state_file, "w") as f:
            json.dump(state, f, indent=4)
        print(f"Durum {os.path.abspath(state_file)} dosyasına kaydedildi. ({args.symbol} -> {state[args.symbol]['sinyal']})")
