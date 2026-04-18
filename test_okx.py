import requests
import pandas as pd
import time
def fetch_okx(symbol, interval, days):
    bar_map = {"15m": "15m", "1h": "1H"}
    bar = bar_map.get(interval, "1H")
    limit = days * 24 * (4 if interval == "15m" else 1)
    all_candles = []
    after = ""
    while len(all_candles) < limit:
        url = f"https://www.okx.com/api/v5/market/history-candles?instId={symbol}&bar={bar}&limit=100"
        if after: url += f"&after={after}"
        res = requests.get(url).json()
        if res.get('code') != '0' or not res.get('data'): break
        data = res['data']
        all_candles.extend(data)
        after = data[-1][0]
        time.sleep(0.1)
    if not all_candles: return pd.DataFrame()
    df = pd.DataFrame(all_candles, columns=['ts', 'open', 'high', 'low', 'close', 'vol', 'volCcy', 'volCcyQuote', 'confirm'])
    df['ts'] = pd.to_datetime(df['ts'].astype(int), unit='ms')
    df.set_index('ts', inplace=True)
    df.sort_index(inplace=True)
    return df

df = fetch_okx("XAU-USDT-SWAP", "1h", 1)
print(df.tail(3))
