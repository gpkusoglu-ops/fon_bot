with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

import_block = "from ta.momentum import RSIIndicator\nimport os\nimport json"
text = text.replace("from ta.momentum import RSIIndicator", import_block)

resample_map_block = """
RESAMPLE_MAP = {
    '30m': '30min',
    '45m': '45min',
    '1h': '60min',
    '2h': '120min',
    '3h': '180min',
    '4h': '240min',
}
"""
text = text.replace("BIST_STOCKS = [", resample_map_block + "\nBIST_STOCKS = [")

# Update analyze_stock definition
text = text.replace("def analyze_stock(ticker):", "def analyze_stock(ticker, tf='1h'):")

old_fetch = """        df_1d = yf.download(f"{ticker}.IS", period="60d", interval="1h", progress=False)
        if isinstance(df_1d.columns, pd.MultiIndex):
            df_1d.columns = df_1d.columns.droplevel(1)
        df_1d = df_1d.dropna(subset=['Close', 'Open', 'High', 'Low'])"""

new_fetch = """        if tf == '1d':
            df_1d = yf.download(f"{ticker}.IS", period="60d", interval="1d", progress=False)
        else:
            base_interval = "15m" if tf not in ["1h"] else "1h"
            df_base = yf.download(f"{ticker}.IS", period="60d", interval=base_interval, progress=False)
            if isinstance(df_base.columns, pd.MultiIndex): df_base.columns = df_base.columns.droplevel(1)
            df_base = df_base.dropna(subset=['Close', 'Open', 'High', 'Low'])
            
            if tf in RESAMPLE_MAP and base_interval == "15m":
                df_1d = df_base.resample(RESAMPLE_MAP[tf]).agg({
                    'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'
                }).dropna(subset=['Close', 'Open', 'High', 'Low'])
            else:
                df_1d = df_base
                
        if isinstance(df_1d.columns, pd.MultiIndex):
            df_1d.columns = df_1d.columns.droplevel(1)
            
        df_1d = df_1d.dropna(subset=['Close', 'Open', 'High', 'Low'])"""
        
text = text.replace(old_fetch, new_fetch)

# In analyze_stock return obj
text = text.replace("'ticker': ticker,", "'ticker': ticker, 'tf': tf,")

# Update run_hybrid_scan
old_scan = """    for idx, tk in enumerate(BIST_STOCKS):
        logger.info(f"Taranıyor: {tk}")
        res = await loop.run_in_executor(None, analyze_stock, tk)"""
        
new_scan = """    timeframes = {}
    if os.path.exists("timeframes_config.json"):
        try:
            with open("timeframes_config.json", "r") as f:
                timeframes = json.load(f)
        except: pass

    for idx, tk in enumerate(BIST_STOCKS):
        logger.info(f"Taranıyor: {tk}")
        tf = timeframes.get(tk, "1h")
        res = await loop.run_in_executor(None, analyze_stock, tk, tf)"""
text = text.replace(old_scan, new_scan)

# Update Telegram strings
text = text.replace("🟢 <b>#{s['ticker']}</b>", "🟢 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>")
text = text.replace("🟡 <b>#{s['ticker']}</b>", "🟡 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>")
text = text.replace("🔴 <b>#{s['ticker']}</b>", "🔴 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>")
text = text.replace("🔻 <b>#{s['ticker']}</b>", "🔻 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>")

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
