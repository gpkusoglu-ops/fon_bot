from scripts.varant_bot import analyze_ticker, get_yfinance_ticker

print("Ticker mapping XGIDA.IS:", get_yfinance_ticker("XGIDA.IS"))
res = analyze_ticker("XGIDA.IS")
print("analyze_ticker result:", res)
