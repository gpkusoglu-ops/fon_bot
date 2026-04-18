import yfinance as yf
import pandas as pd

df = yf.download("XU030.IS", period="5d", interval="15m", progress=False)
if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.droplevel(1)
df = df.dropna(subset=['Close'])

# Find the first valid market day start
# BIST opens at 09:30 UTC+3, which is 06:30 UTC
df_res = df.resample('45min', origin='start').agg({'Open': 'first', 'Close': 'last'}).dropna()

print("Resampled start origins:")
print(df_res.head(10))

# Try custom origin
first_day = df.index[0]
custom_origin = first_day.replace(hour=df.index[0].hour, minute=30, second=0, microsecond=0)
df_res2 = df.resample('45min', origin=custom_origin).agg({'Open': 'first', 'Close': 'last'}).dropna()

print("\nCustom Origin explicitly mapped to 09:30 Local:")
print(df_res2.head(10))
