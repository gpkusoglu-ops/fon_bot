import yfinance as yf
tkr = yf.Ticker("XUTUM.IS")
print("INFO:", tkr.info.get("shortName", "Missing"))
print("HISTORY 5D:", len(tkr.history(period="5d")))
print("HISTORY 1MO:", len(tkr.history(period="1mo")))
