import re

with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

stagnation_block = """
def check_if_stagnant_and_heal(ticker, current_tf):
    ticker_is = f"{ticker}.IS"
    try:
        import yfinance as yf
        import pandas as pd
        if current_tf == '1d':
            df = yf.download(ticker_is, period="60d", interval="1d", progress=False)
        else:
            base_interval = "15m" if current_tf not in ["1h"] else "1h"
            df_base = yf.download(ticker_is, period="60d", interval=base_interval, progress=False)
            if isinstance(df_base.columns, pd.MultiIndex): df_base.columns = df_base.columns.droplevel(1)
            df_base = df_base.dropna(subset=['Close'])
            
            if df_base.empty: return current_tf
            
            if current_tf in RESAMPLE_MAP and base_interval == "15m":
                first_idx = df_base.index[0]
                custom_origin = first_idx.replace(hour=6, minute=30, second=0, microsecond=0)
                df = df_base.resample(RESAMPLE_MAP[current_tf], origin=custom_origin).agg({
                    'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'
                }).dropna(subset=['Close'])
            else:
                df = df_base
                
        if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.droplevel(1)
        df = df.dropna(subset=['Close'])
        if len(df) < 20: return current_tf
        
        import optimizer
        _, _, _, _, ltd = optimizer.simulate_strategy(df)
        
        cutoff = pd.Timestamp.now() - pd.Timedelta(days=14)
        ltd_naive = ltd.tz_localize(None) if (ltd and hasattr(ltd, 'tzinfo') and ltd.tzinfo is not None) else ltd
        cutoff_naive = cutoff.tz_localize(None) if (cutoff and hasattr(cutoff, 'tzinfo') and cutoff.tzinfo is not None) else cutoff
        
        if not ltd_naive or ltd_naive < cutoff_naive:
            new_tf = optimizer.optimize_single(ticker)
            return new_tf if new_tf else current_tf
            
        return current_tf
    except Exception as e:
        logger.error(f"Stagnation check failed for {ticker}: {e}")
        return current_tf

async def check_stagnation_job(context: ContextTypes.DEFAULT_TYPE):
    logger.info("Stagnation (uyku/hareketsizlik) kontrolü başlıyor...")
    
    timeframes = {}
    import os
    import json
    if os.path.exists("timeframes_config.json"):
        try:
            with open("timeframes_config.json", "r") as f:
                timeframes = json.load(f)
        except: pass
        
    import asyncio
    loop = asyncio.get_running_loop()
    
    changed = False
    for tk in BIST_STOCKS:
        current_tf = timeframes.get(tk, "1h")
        new_tf = await loop.run_in_executor(None, check_if_stagnant_and_heal, tk, current_tf)
        
        if new_tf and new_tf != current_tf:
            timeframes[tk] = new_tf
            changed = True
            msg = f"⏳ <b>#{tk}</b> mevcut <b>{current_tf}</b> grafiğinde 14 gündür sinyal üretemediği için (hareketsiz kaldığı için) sistem otomatik olarak daha aktif olan <b>{new_tf}</b> grafiğine geçirildi!"
            await context.bot.send_message(chat_id=CHAT_ID, text=msg, parse_mode="HTML")
            
    if changed:
        with open("timeframes_config.json", "w") as f:
            json.dump(timeframes, f, indent=4)
        logger.info("Stagnation düzeltmeleri config dosyasına kaydedildi.")

"""

if "def check_if_stagnant_and_heal" not in text:
    old_def = "async def auto_scan_job(context: ContextTypes.DEFAULT_TYPE):"
    text = text.replace(old_def, stagnation_block + old_def)

# Add to job queue
old_job = "app.job_queue.run_repeating(auto_scan_job, interval=3600, first=seconds_to_wait)"
new_job = """app.job_queue.run_repeating(auto_scan_job, interval=3600, first=seconds_to_wait)
    import datetime as dt_lib
    import pytz
    turkey_tz = pytz.timezone('Europe/Istanbul')
    t = dt_lib.time(hour=1, minute=0, tzinfo=turkey_tz)
    app.job_queue.run_daily(check_stagnation_job, time=t)"""

if "app.job_queue.run_daily(check_stagnation_job" not in text:
    text = text.replace(old_job, new_job)

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
