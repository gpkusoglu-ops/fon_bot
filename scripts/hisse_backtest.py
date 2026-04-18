import pandas as pd
import yfinance as yf
import numpy as np
from ta.momentum import RSIIndicator
from ta.trend import MACD
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

BIST_STOCKS = ['AKBNK', 'GARAN', 'ISCTR', 'YKBNK', 'THYAO', 'PGSUS', 'TAVHL', 'KCHOL', 'SAHOL', 'AEFES', 'ASELS', 'ASTOR', 'BIMAS', 'EKGYO', 'ENKAI', 'EREGL', 'FROTO', 'GUBRF', 'KRDMD', 'MGROS', 'PETKM', 'SASA', 'SISE', 'TCELL', 'TOASO', 'TRGYO', 'TTKOM', 'TUPRS', 'ULKER']

def calculate_heikin_ashi(df):
    ha_df = df.copy()
    ha_df['HA_Close'] = (df['Open'] + df['High'] + df['Low'] + df['Close']) / 4
    ha_open = [0.0] * len(df)
    ha_open[0] = (df['Open'].iloc[0] + df['Close'].iloc[0]) / 2
    ha_close_vals = ha_df['HA_Close'].values
    for i in range(1, len(df)):
        ha_open[i] = (ha_open[i-1] + ha_close_vals[i-1]) / 2
    ha_df['HA_Open'] = ha_open
    ha_df['HA_Trend'] = np.where(ha_df['HA_Close'] > ha_df['HA_Open'], 'GREEN', 'RED')
    
    # Calculate Trend Age
    trend_age = []
    current_age = 0
    last_color = None
    for color in ha_df['HA_Trend']:
        if color == last_color:
            current_age += 1
        else:
            current_age = 1
            last_color = color
        trend_age.append(current_age)
    ha_df['HA_Trend_Age'] = trend_age
    return ha_df

def run_backtest():
    print("🚀 BIST30 Hibrit Hisse Tarayıcı: 6 Aylık Geriye Dönük Test (Backtest) Başlıyor...\n")
    
    total_trades = 0
    total_wins = 0
    total_profit = 0.0
    long_profit = 0.0
    short_profit = 0.0
    long_trades = 0
    short_trades = 0
    
    stock_results = []
    
    for ticker in BIST_STOCKS:
        symbol = f"{ticker}.IS"
        df_1d = yf.download(symbol, period="6mo", interval="1d", progress=False)
        if df_1d.empty: continue
        if isinstance(df_1d.columns, pd.MultiIndex): df_1d.columns = df_1d.columns.droplevel(1)
        df_1d = df_1d.dropna(subset=['Close', 'Open', 'High', 'Low'])
        if df_1d.empty: continue
        ha_1d = calculate_heikin_ashi(df_1d)
        
        df_1h = yf.download(symbol, period="6mo", interval="1h", progress=False)
        if df_1h.empty: continue
        if isinstance(df_1h.columns, pd.MultiIndex): df_1h.columns = df_1h.columns.droplevel(1)
        df_1h = df_1h.dropna(subset=['Close'])
        if df_1h.empty: continue
        df_1h['RSI'] = RSIIndicator(close=df_1h['Close'], window=14).rsi()
        df_1h['MACD_Hist'] = MACD(close=df_1h['Close']).macd_diff()
        
        ha_1d['HA_Trend_Prev'] = ha_1d['HA_Trend'].shift(1)
        ha_1d['HA_Trend_Age_Prev'] = ha_1d['HA_Trend_Age'].shift(1)
        
        ha_info = ha_1d[['HA_Trend_Prev', 'HA_Trend_Age_Prev']].copy()
        ha_info.index = pd.to_datetime(ha_info.index).date
        
        df_1h['date'] = pd.to_datetime(df_1h.index).date
        merged = df_1h.join(ha_info, on='date').dropna()
        
        position = 0 
        entry_price = 0
        stock_win = 0
        stock_trades = 0
        stock_profit = 0.0
        
        for i in range(1, len(merged)):
            row = merged.iloc[i]
            
            if position == 1 and row['HA_Trend_Prev'] == 'RED':
                profit_pct = (row['Open'] - entry_price) / entry_price * 100
                total_trades += 1
                long_trades += 1
                stock_trades += 1
                if profit_pct > 0: 
                    total_wins += 1
                    stock_win += 1
                total_profit += profit_pct
                long_profit += profit_pct
                stock_profit += profit_pct
                position = 0
                
            elif position == -1 and row['HA_Trend_Prev'] == 'GREEN':
                profit_pct = (entry_price - row['Open']) / entry_price * 100
                total_trades += 1
                short_trades += 1
                stock_trades += 1
                if profit_pct > 0: 
                    total_wins += 1
                    stock_win += 1
                total_profit += profit_pct
                short_profit += profit_pct
                stock_profit += profit_pct
                position = 0
                
            if position == 0:
                if row['HA_Trend_Prev'] == 'GREEN' and row['HA_Trend_Age_Prev'] <= 3:
                    if row['RSI'] < 70 and row['MACD_Hist'] > 0:
                        position = 1
                        entry_price = row['Close']
                elif row['HA_Trend_Prev'] == 'RED' and row['HA_Trend_Age_Prev'] <= 3:
                    if row['RSI'] > 30 and row['MACD_Hist'] < 0:
                        position = -1
                        entry_price = row['Close']
                        
        if stock_trades > 0:
            stock_results.append({
                'ticker': ticker,
                'trades': stock_trades,
                'win_rate': (stock_win / stock_trades) * 100,
                'profit': stock_profit
            })
            
    stock_results.sort(key=lambda x: x['profit'], reverse=True)
    
    print("=" * 50)
    print("📊 BACKTEST SONUÇLARI (Son 6 Ay - BIST 30)")
    print("=" * 50)
    print(f"Toplam İşlem Sayısı: {total_trades}")
    print(f"Kazanma Oranı (Win Rate): %{total_wins / total_trades * 100:.2f}" if total_trades > 0 else "İşlem Yok")
    print(f"Toplam Net Kâr: %{total_profit:.2f}")
    print(f"  👉 LONG Kârı:  %{long_profit:.2f} ({long_trades} İşlem)")
    print(f"  👉 SHORT Kârı: %{short_profit:.2f} ({short_trades} İşlem)")
    print("=" * 50)
    print("🏆 EN İYİ PERFORMANS GÖSTEREN 5 HİSSE:")
    for res in stock_results[:5]:
         print(f" ⭐ {res['ticker']} -> Net Kâr: %{res['profit']:.2f} | Win Rate: %{res['win_rate']:.1f} ({res['trades']} İşlem)")
    print("=" * 50)
    print("🚑 EN KÖTÜ PERFORMANS GÖSTEREN 3 HİSSE:")
    for res in stock_results[-3:]:
         print(f" 🩸 {res['ticker']} -> Net Zarar: %{res['profit']:.2f} | Win Rate: %{res['win_rate']:.1f} ({res['trades']} İşlem)")

if __name__ == "__main__":
    run_backtest()
