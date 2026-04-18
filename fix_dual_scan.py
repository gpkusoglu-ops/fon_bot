import re
import urllib.request

with open("scripts/varant_bot.py", "r", encoding="utf-8") as f:
    text = f.read()

# 1. Modify `analyze_stock` to actually map `tf` to interval, and adapt period for 1d.
def fix_analyze_stock(content):
    start = content.find("def analyze_stock(ticker, tf='1h'):")
    end = content.find("ha_df = calculate_heikin_ashi(df_1d)", start)
    
    old_block = content[start:end]
    new_block = """def analyze_stock(ticker, tf='1h'):
    symbol = f"{ticker}.IS"
    try:
        import yfinance as yf
        import pandas as pd
        import numpy as np
        from ta.momentum import RSIIndicator
        
        # Determine period based on interval to guarantee enough bars
        # For 1d, 60d is 60 bars. For 1h, 60d is around 480 bars.
        fetch_period = "120d" if tf == "1d" else "60d"
        
        df_1d = yf.download(symbol, period=fetch_period, interval=tf, progress=False)
        if df_1d.empty: return None
        if isinstance(df_1d.columns, pd.MultiIndex): df_1d.columns = df_1d.columns.droplevel(1)
        df_1d = df_1d.dropna(subset=['Close', 'Open', 'High', 'Low'])
        if df_1d.empty: return None
        
        """
    return content.replace(old_block, new_block)

text = fix_analyze_stock(text)

# 2. Modify `run_hybrid_scan` to loop `["1h", "1d"]` and bypass `timeframes_config.json`
def fix_run_hybrid_scan(content):
    start = content.find("    total_stocks = len(BIST_STOCKS)")
    end = content.find("        # Update progress bar safely", start)
    
    old_block = content[start:end]
    
    new_block = """    timeframes_to_test = ["1h", "1d"]
    total_checks = len(BIST_STOCKS) * len(timeframes_to_test)
    
    current_check_idx = 0
    
    for tk in BIST_STOCKS:
        for tf in timeframes_to_test:
            logger.info(f"Taranıyor: {tk} ({tf})")
            res = await loop.run_in_executor(None, analyze_stock, tk, tf)
            if res:
                pt = res.get('pos_type')
                if pt == 'LONG': long_stocks.append(res)
                elif pt == 'LONG_HEDGE': hedge_stocks.append(res)
                elif pt == 'LONG_HEDGE_CLOSE': hedge_close_stocks.append(res)
                elif pt == 'LONG_EXIT': exit_stocks.append(res)
                elif pt == 'LONG_TRAIL': long_trail_stocks.append(res)
                elif pt == 'SHORT': short_stocks.append(res)
                elif pt == 'SHORT_HEDGE': short_hedge_stocks.append(res)
                elif pt == 'SHORT_HEDGE_CLOSE': short_hedge_close_stocks.append(res)
                elif pt == 'SHORT_EXIT': short_exit_stocks.append(res)
                elif pt == 'SHORT_TRAIL': short_trail_stocks.append(res)
            
            current_check_idx += 1
            idx = current_check_idx - 1
            total_stocks = total_checks # re-wire local variable just in case
"""
    return content.replace(old_block, new_block)

text = fix_run_hybrid_scan(text)

# Also fix the progress bar update text to say 1H ve 1D
text = text.replace("BIST30 Saatlik (1H) algoritma taranıyor...", "BIST30 Çoklu Zaman (1H & 1D) algoritma taranıyor...")
text = text.replace("BIST30 Saatlik (1H) Heikin Ashi", "BIST30 Çoklu Zaman (1H & 1D) Heikin Ashi")

# Also update the keys generator so that they don't overwrite each other if the same stock appears in both 1H and 1D.
def fix_keys(content):
    start = content.find('    current_keys = [f"LONG_{s[\'ticker\']}" for s in long_stocks]')
    end = content.find('            "keys": current_keys,', start)
    
    old_block = content[start:end]
    new_block = """    current_keys = [f"LONG_{s['ticker']}_{s.get('tf', '1h')}" for s in long_stocks] + \\
                   [f"LHEDGE_{s['ticker']}_{s.get('tf', '1h')}" for s in hedge_stocks] + \\
                   [f"LHEDGECLS_{s['ticker']}_{s.get('tf', '1h')}" for s in hedge_close_stocks] + \\
                   [f"LEXIT_{s['ticker']}_{s.get('tf', '1h')}" for s in exit_stocks] + \\
                   [f"SHORT_{s['ticker']}_{s.get('tf', '1h')}" for s in short_stocks] + \\
                   [f"SHEDGE_{s['ticker']}_{s.get('tf', '1h')}" for s in short_hedge_stocks] + \\
                   [f"SHEDGECLS_{s['ticker']}_{s.get('tf', '1h')}" for s in short_hedge_close_stocks] + \\
                   [f"SEXIT_{s['ticker']}_{s.get('tf', '1h')}" for s in short_exit_stocks] + \\
                   [f"LTRAIL_{s['ticker']}_{s.get('tf', '1h')}" for s in long_trail_stocks] + \\
                   [f"STRAIL_{s['ticker']}_{s.get('tf', '1h')}" for s in short_trail_stocks]
                   
    state_data = {
"""
    return content.replace(old_block, new_block)
    
text = fix_keys(text)

with open("scripts/varant_bot.py", "w", encoding="utf-8") as f:
    f.write(text)

import ast
try:
    ast.parse(text)
    print("SUCCESS")
except Exception as e:
    print("FAILED:", e)
