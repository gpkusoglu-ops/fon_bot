import os
import json
import requests
import datetime
import pandas as pd
import yfinance as yf

# Environment variables
HEIKIN_ASHI_BOT_TOKEN = os.getenv("HEIKIN_ASHI_BOT_TOKEN")
HEIKIN_ASHI_CHAT_ID = os.getenv("HEIKIN_ASHI_CHAT_ID")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEMORY_FILE = os.path.join(BASE_DIR, "reports", "piyasa_son_oneri.txt")

TICKERS = {
    "XU100.IS": "BİST100 (Türkiye)",
    "GC=F": "Altın (Ons)",
    "BZ=F": "Petrol (Brent)",
    "^GSPC": "S&P 500 (ABD)"
}

def calculate_heikin_ashi(df):
    """Calculates Heikin Ashi candles."""
    ha_df = df.copy()
    ha_df['HA_Close'] = (ha_df['Open'] + ha_df['High'] + ha_df['Low'] + ha_df['Close']) / 4
    
    ha_df['HA_Open'] = 0.0
    ha_df.loc[ha_df.index[0], 'HA_Open'] = (ha_df['Open'].iloc[0] + ha_df['Close'].iloc[0]) / 2
    for i in range(1, len(ha_df)):
        ha_df.loc[ha_df.index[i], 'HA_Open'] = (ha_df['HA_Open'].iloc[i-1] + ha_df['HA_Close'].iloc[i-1]) / 2
        
    ha_df['HA_High'] = ha_df[['High', 'HA_Open', 'HA_Close']].max(axis=1)
    ha_df['HA_Low'] = ha_df[['Low', 'HA_Open', 'HA_Close']].min(axis=1)
    
    ha_df['Color'] = ha_df.apply(lambda row: "🟩 AL" if row['HA_Close'] > row['HA_Open'] else "🟥 SAT", axis=1)
    ha_df['Pct_Change'] = ha_df['Close'].pct_change() * 100
    
    return ha_df

def run_market_analysis():
    print("Market Analysis Bot Started...")
    
    # 1. Fetch Data & Calculate HA
    history_days = 15 # Fetch more to have stable HA open prices
    results = {}
    
    for ticker, name in TICKERS.items():
        try:
            df = yf.download(ticker, period=f"{history_days}d", progress=False)
            if df.empty:
                continue
            
            # Reformat yfinance multiindex columns if they exist in latest yf versions
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
                
            ha_df = calculate_heikin_ashi(df)
            
            # Keep only the last 5 days
            last_5 = ha_df.tail(5).copy()
            results[ticker] = {
                "name": name,
                "data": last_5
            }
        except Exception as e:
            print(f"Error fetching {ticker}: {e}")
            
    # 2. Add VIX
    vix_val = 20.0
    try:
        vix_df = yf.download("^VIX", period="5d", progress=False)
        if isinstance(vix_df.columns, pd.MultiIndex):
             vix_df.columns = vix_df.columns.get_level_values(0)
        vix_val = float(vix_df["Close"].iloc[-1])
    except Exception as e:
        print(f"VIX error: {e}")
        
    # 3. Format the Message
    msg = "📊 *PİYASA ANALİZİ (HTF - 5 Günlük Trend)*\n\n"
    
    v_sentiment = "Sakin" if vix_val < 20 else ("Nötr / Kâr Satışı" if vix_val < 30 else "Panik / Korku")
    msg += f"📡 *Market Sentiment:* VIX {vix_val:.2f} | Radar: {v_sentiment}\n\n"
    
    bist_last_color = "Nötr"
    
    for ticker, info in results.items():
        msg += f"▪️ *{info['name']}*\n"
        df_5 = info['data']
        
        # Reverse to show newest first!
        df_reversed = df_5.iloc[::-1]
        
        for idx, row in df_reversed.iterrows():
            date_str = idx.strftime("%d.%m")
            pct = row['Pct_Change']
            color = row['Color']
            
            pct_formatted = f"%+{pct:.2f}" if pct > 0 else f"%{pct:.2f}"
            if pd.isna(pct): pct_formatted = "%0.00"
                
            msg += f"   ㄴ `[{date_str}]`: {pct_formatted} | {color}\n"
            
            if ticker == "XU100.IS" and idx == df_reversed.index[0]:
                bist_last_color = color
                
        msg += "\n"
        
    # 4. Read Previous Recommendation
    prev_oneri = "Henüz önceki gün raporu bulunmuyor."
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                prev_oneri = f.read().strip()
        except: pass
        
    # 5. Generate Current Recommendation Strategy
    aksiyon = ""
    if vix_val >= 30:
        aksiyon = "🔴 KRİTİK RİSK: Global korku endeksi (VIX) çok yüksek. Nakit oranını artırıp defansif PPF/Borçlanma fonlarında beklemek en güvenlisi."
    elif "🟥" in bist_last_color:
        aksiyon = "🟡 DİKKAT: BİST100 kısa vadeli trendi SAT yönünde. Hisse fonlarında kademeli alım yapılabilir ancak yüklü giriş riskli. Temkinli olunmalı."
    elif "🟩" in bist_last_color:
        if vix_val < 20:
             aksiyon = "🟢 POZİTİF İVME: BİST100 güçlü trendde ve global piyasa sakin. Hisse ve Değişken fon ağırlığı korunarak momentum değerlendirilebilir."
        else:
             aksiyon = "🟡 KARIŞIK GÖRÜNÜM: BİST100 AL sinyalinde olsa da global piyasa hareketli. Kâr realizasyonu (Take Profit) seviyelerine dikkat edilmeli."
    else:
        aksiyon = "⚪ NÖTR: Piyasa yön arayışında. Dengeli bir model portföy dağılımı sürdürülmeli."
        
    # Appending tracking
    msg += f"🎯 *GÜNCEL AKSİYON PLANI*\n{aksiyon}\n\n"
    msg += f"🕰 *ÖNCEKİ GÜNÜN ÖNERİSİ*\n_{prev_oneri}_\n"
    
    # Save the new recommendation for tomorrow
    os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            f.write(aksiyon)
    except Exception as e:
        print(f"Error writing memory: {e}")
        
    print("\n--- MESSAGE PREVIEW ---")
    print(msg)
    print("-----------------------\n")
    
    # Send to Telegram
    if not HEIKIN_ASHI_BOT_TOKEN or not HEIKIN_ASHI_CHAT_ID:
        print("Telegram Push Canceled: HEIKIN_ASHI_BOT_TOKEN or HEIKIN_ASHI_CHAT_ID is missing.")
        return
        
    url = f"https://api.telegram.org/bot{HEIKIN_ASHI_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": HEIKIN_ASHI_CHAT_ID,
        "text": msg,
        "parse_mode": "Markdown"
    }
    
    resp = requests.post(url, json=payload, timeout=10)
    if resp.status_code == 200:
        print("Message pushed to Telegram.")
    else:
        print(f"Telegram API Error: {resp.text}")

if __name__ == "__main__":
    run_market_analysis()
