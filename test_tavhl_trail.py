import yfinance as yf
import pandas as pd
from scripts.varant_bot import calculate_heikin_ashi, calculate_srsi, calculate_laguerre_rsi
from ta.momentum import RSIIndicator
import numpy as np

df_1d = yf.download("TAVHL.IS", period="60d", interval="1h", progress=False)
if isinstance(df_1d.columns, pd.MultiIndex): df_1d.columns = df_1d.columns.droplevel(1)
df_1d = df_1d.dropna(subset=['Close', 'Open', 'High', 'Low'])

ha_df = calculate_heikin_ashi(df_1d)
df_1d = calculate_laguerre_rsi(df_1d)
df_1d = calculate_srsi(df_1d)
df_1d['RSI'] = RSIIndicator(close=df_1d['Close'], window=14).rsi()

ha_green = ha_df['HA_Close'] > ha_df['HA_Open']
is_alt_fitilsiz = ha_green & (ha_df['HA_Open'] <= ha_df['HA_Low'] * 1.002)
ha_red = ha_df['HA_Close'] < ha_df['HA_Open']
is_ust_fitilsiz = ha_red & (ha_df['HA_Open'] >= ha_df['HA_High'] * 0.998)

srsi_buy_recent = df_1d['SRSI_Buy'].rolling(window=5, min_periods=1).max() > 0
srsi_sell_recent = df_1d['SRSI_Sell'].rolling(window=5, min_periods=1).max() > 0

state = 0
for i in range(len(df_1d)-24, len(df_1d)):
    close = float(df_1d['Close'].iloc[i])
    rsi_val = float(df_1d['RSI'].iloc[i])
    lrsi_val = float(df_1d['LRSI'].iloc[i])
    c_buy_rec = bool(srsi_buy_recent.iloc[i])
    c_sell_rec = bool(srsi_sell_recent.iloc[i])
    c_alt_fitilsiz = bool(is_alt_fitilsiz.iloc[i])
    c_ust_fitilsiz = bool(is_ust_fitilsiz.iloc[i])
    
    prev_state = state
    just_exited = None
    
    # State logic
    if state == 0:
        cond_long = ((rsi_val > 50) and c_buy_rec and (lrsi_val > 0.2) and c_alt_fitilsiz) or (rsi_val >= 70)
        cond_short = ((rsi_val < 50) and c_sell_rec and (lrsi_val < 0.8) and c_ust_fitilsiz) or (rsi_val <= 30)
        if cond_long: state = 1
        elif cond_short: state = -1
    elif state == 1:
        cond_exit = (c_sell_rec and (lrsi_val < 0.8) and rsi_val < 70) or (rsi_val < 50) or c_ust_fitilsiz
        if cond_exit: state = 0
    elif state == -1:
        cond_exit = (c_buy_rec and (lrsi_val > 0.2) and rsi_val > 30) or (rsi_val >= 50) or c_alt_fitilsiz
        if cond_exit: state = 0
        
    print(f"Time: {df_1d.index[i]} | Close: {close} | PrevState: {prev_state} | State: {state}")
