import requests
import json

symbols = ["BIST:FROTO"]
url = "https://scanner.tradingview.com/turkey/scan"
payload = {
    "symbols": {"tickers": symbols},
    "columns": ["open", "high", "low", "close", "EMA10", "Volatility.D", "MACD.macd", "RSI"]
}

try:
    res = requests.post(url, json=payload, headers={'User-Agent': 'Mozilla/5.0'}, timeout=5)
    data = res.json()
    print(json.dumps(data, indent=2))
except Exception as e:
    print("Error:", e)
