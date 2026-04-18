import yfinance as yf
import pandas as pd
import numpy as np
from scripts.varant_bot import calculate_heikin_ashi, calculate_srsi, calculate_laguerre_rsi, get_trend_age

ticker = "TAVHL.IS"
df_1d = yf.download(ticker, period="60d", interval="1h", progress=False)
if isinstance(df_1d.columns, pd.MultiIndex): df_1d.columns = df_1d.columns.droplevel(1)
df_1d = df_1d.dropna(subset=['Close', 'Open', 'High', 'Low'])
ha_df = calculate_heikin_ashi(df_1d)
df_1d = calculate_laguerre_rsi(df_1d)
df_1d = calculate_srsi(df_1d)

state = 0
for i in range(5, len(df_1d)):
    rsi = df_1d['RSI'].iloc[i] if 'RSI' in df_1d.columns else 50 # wait we need RSI!
