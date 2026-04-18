import yfinance as yf
import pandas as pd
import numpy as np

def calculate_heikin_ashi(df):
    ha_df = df.copy()
    ha_df['HA_Close'] = (df['Open'] + df['High'] + df['Low'] + df['Close']) / 4
    
    ha_open = np.zeros(len(df))
    ha_open[0] = (df['Open'].iloc[0] + df['Close'].iloc[0]) / 2
    
    ha_close = ha_df['HA_Close'].values
    for i in range(1, len(df)):
        ha_open[i] = (ha_open[i-1] + ha_close[i-1]) / 2
        
    ha_df['HA_Open'] = ha_open
    ha_df['HA_High'] = ha_df[['High', 'HA_Open', 'HA_Close']].max(axis=1)
    ha_df['HA_Low'] = ha_df[['Low', 'HA_Open', 'HA_Close']].min(axis=1)
    
    ha_df['HA_Color'] = np.where(ha_df['HA_Close'] > ha_df['HA_Open'], 'Green', 'Red')
    return ha_df

stock = yf.Ticker('ENKAI.IS')
df_1d = stock.history(period="1y", auto_adjust=False)

# Let's see the last 10 daily candles
print("--- Daily Candles ---")
print(df_1d[['Open', 'High', 'Low', 'Close']].tail(10))

# Try standard Pandas 3D resample
df_3d_std = df_1d.resample('3D').agg({
    'Open': 'first',
    'High': 'max',
    'Low': 'min',
    'Close': 'last'
}).dropna()

ha_3d_std = calculate_heikin_ashi(df_3d_std)
print("\n--- 3D Heikin Ashi (Pandas Standard) ---")
print(ha_3d_std[['HA_Open', 'HA_Close', 'HA_Color']].tail(5))

# Let's try custom rolling 3-day aggregation anchored to the end (like TradingView usually does)
# TV's "3D" resolution on a daily chart usually means aggregating the last 3 days starting from today backwards.
# Actually, standard OHLC MTF resolution in PineScript is based on the calendar.
# Let's check TV Scanner API to see what the actual 3D values are for ENKAI.
