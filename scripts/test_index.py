import yfinance as yf
import pandas as pd
import numpy as np

df_1d = yf.Ticker('ENKAI.IS').history(period="30d")
block_ids = (len(df_1d) - 1 - np.arange(len(df_1d))) // 3
df_3d_temp = df_1d.copy()
df_3d_temp['block'] = block_ids
df_3d = df_3d_temp.groupby('block').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).sort_index(ascending=False)

dates = df_3d_temp.reset_index().groupby('block')['Date'].last().sort_index(ascending=False).values
df_3d.index = dates
print(df_3d.tail())
