import yfinance as yf
import pandas as pd

stock = yf.Ticker('FROTO.IS')
# Fetch both unadjusted and adjusted data
df_adj = stock.history(period="1y", auto_adjust=True)
df_unadj = stock.history(period="1y", auto_adjust=False)

ema10_adj = df_adj['Close'].ewm(span=10, adjust=False).mean().iloc[-1]
ema10_unadj = df_unadj['Close'].ewm(span=10, adjust=False).mean().iloc[-1]

print(f"FROTO Close (Adj): {df_adj['Close'].iloc[-1]:.2f} | EMA10 (Adj): {ema10_adj:.2f}")
print(f"FROTO Close (Unadj): {df_unadj['Close'].iloc[-1]:.2f} | EMA10 (Unadj): {ema10_unadj:.2f}")

# Let's try longer histories, EMA relies heavily on historical seed values
df_5y = stock.history(period="5y")
ema10_5y = df_5y['Close'].ewm(span=10, adjust=False).mean().iloc[-1]
print(f"FROTO Close (5y History): {df_5y['Close'].iloc[-1]:.2f} | EMA10 (5y History): {ema10_5y:.2f}")

# And what about TradingView API directly?
