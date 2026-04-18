import yfinance as yf
print(yf.Ticker("XUTUM.IS").history(period="1y"))
print(yf.Ticker("XUTUM.IS").history(period="max"))
