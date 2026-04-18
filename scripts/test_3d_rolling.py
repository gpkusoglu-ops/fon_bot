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

# Approach 1: Pandas Standard Resample
df_3d_std = df_1d.resample('3D').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
ha_3d_std = calculate_heikin_ashi(df_3d_std)

# Approach 2: Rolling 3-Trading-Day backwards
# Label groups of 3 starting from the end
block_ids = (len(df_1d) - 1 - np.arange(len(df_1d))) // 3
df_1d['block'] = block_ids
df_3d_rolling = df_1d.groupby('block').agg({
    'Open': 'first',
    'High': 'max',
    'Low': 'min',
    'Close': 'last'
}).sort_index(ascending=False)
# Fix the index to be the actual last date of each block for clarity
df_3d_rolling.index = df_1d.groupby('block').apply(lambda x: x.index[-1]).sort_index(ascending=False)

ha_3d_rolling = calculate_heikin_ashi(df_3d_rolling)

print("--- Pandas Expiration (Standard 3D) ---")
print(ha_3d_std[['HA_Open', 'HA_Close', 'HA_Color']].tail(3))

print("\n--- TradingView Emulation (3-Trading-Day Rolling Backwards) ---")
print(ha_3d_rolling[['HA_Open', 'HA_Close', 'HA_Color']].tail(3))

