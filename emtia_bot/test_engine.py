import yfinance as yf
import pandas as pd
from strategy_engine import optimize_and_analyze

data = yf.download("GC=F", period="60d", interval="1h", progress=False)
if isinstance(data.columns, pd.MultiIndex):
    data.columns = data.columns.get_level_values(0)
df = data[['Open', 'High', 'Low', 'Close', 'Volume']].dropna().tail(200)

res = optimize_and_analyze(df)
print(res)
