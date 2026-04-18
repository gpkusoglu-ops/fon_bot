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

last_idx = -1
print("Time:", df_1d.index[last_idx])
print("Close:", df_1d['Close'].iloc[last_idx])
print("HA Open:", ha_df['HA_Open'].iloc[last_idx])
print("HA Close:", ha_df['HA_Close'].iloc[last_idx])
print("HA Low:", ha_df['HA_Low'].iloc[last_idx])

is_green_ha = ha_df['HA_Close'].iloc[last_idx] > ha_df['HA_Open'].iloc[last_idx]
print("is_green_ha:", is_green_ha)
print("ha_open <= ha_low * 1.002:", ha_df['HA_Open'].iloc[last_idx] <= ha_df['HA_Low'].iloc[last_idx] * 1.002)

srsi_buy_recent = df_1d['SRSI_Buy'].iloc[-5:].any()
print("srsi_buy_recent:", srsi_buy_recent)
print("SRSI_K:", df_1d['SRSI_K'].iloc[-5:].tolist())
print("SRSI_D:", df_1d['SRSI_D'].iloc[-5:].tolist())
print("SRSI_buy array:", df_1d['SRSI_Buy'].iloc[-5:].tolist())

print("LRSI:", float(df_1d['LRSI'].iloc[last_idx]))
