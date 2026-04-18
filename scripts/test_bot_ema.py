import yfinance as yf

ticker = 'FROTO.IS'
stock = yf.Ticker(ticker)
df_1d = stock.history(period="1y")

close_1d = df_1d['Close']
last_close_1d = close_1d.iloc[-1]
ema10_1d = close_1d.ewm(span=10, adjust=False).mean().iloc[-1]

print(f"{ticker} -> YFinance Last Close: {last_close_1d:.2f}")
print(f"{ticker} -> YFinance EMA10: {ema10_1d:.2f}")
print(f"Is Close > EMA10? {last_close_1d > ema10_1d}")
