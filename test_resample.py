import yfinance as yf
import pandas as pd

df = yf.download("THYAO.IS", period="5d", interval="15m", progress=False)
if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.droplevel(1)
df = df.dropna()

print("Original 15m First 10:")
print(df.head(10)[['Open', 'High', 'Low', 'Close']])

df_resampled = df.resample('45T').agg({
    'Open': 'first',
    'High': 'max',
    'Low': 'min',
    'Close': 'last',
    'Volume': 'sum'
}).dropna()

print("\nResampled 45m First 10:")
print(df_resampled.head(10)[['Open', 'High', 'Low', 'Close']])
