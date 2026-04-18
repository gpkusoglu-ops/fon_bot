import re

with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

# 1. Update state_data loading to include daily_closed_trades
replace_old_state = """        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                old_keys = state.get("keys", [])
        except Exception:"""

replace_new_state = """        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                old_keys = state.get("keys", [])
                daily_closed_trades = state.get("daily_closed_trades", [])
        except Exception:
            daily_closed_trades = []"""

text = text.replace(replace_old_state, replace_new_state)

# 2. Append newly identified exits to daily_closed_trades
append_logic = """        state_data = {
            "keys": current_keys, 
            "long": long_stocks, 
            "hedge": hedge_stocks, 
            "hedge_close": hedge_close_stocks,
            "exit": exit_stocks,
            "short": short_stocks,
            "short_hedge": short_hedge_stocks,
            "short_hedge_close": short_hedge_close_stocks,
            "short_exit": short_exit_stocks,
            "long_trail": long_trail_stocks,
            "short_trail": short_trail_stocks,
            "daily_closed_trades": daily_closed_trades
        }"""
        
old_state_data = """        state_data = {
            "keys": current_keys, 
            "long": long_stocks, 
            "hedge": hedge_stocks, 
            "hedge_close": hedge_close_stocks,
            "exit": exit_stocks,
            "short": short_stocks,
            "short_hedge": short_hedge_stocks,
            "short_hedge_close": short_hedge_close_stocks,
            "short_exit": short_exit_stocks,
            "long_trail": long_trail_stocks,
            "short_trail": short_trail_stocks
        }"""
        
text = text.replace(old_state_data, append_logic)

# Right before `new_entries = set(current_keys) - set(old_keys)`, we append the current exit stocks.
# Since exit_stocks will only be present on the exact moment they trigger, we can just append them.
inject_closed_trades = """        
        # Append today's exited trades
        for s in exit_stocks + short_exit_stocks + hedge_close_stocks + short_hedge_close_stocks + long_trail_stocks + short_trail_stocks:
            # check to avoid duplicates in case of edge anomalies
            if not any(dc.get('ticker') == s['ticker'] and dc.get('pos_type') == s['pos_type'] for dc in daily_closed_trades):
                daily_closed_trades.append(s)
                
        new_entries = set(current_keys) - set(old_keys)"""

text = text.replace("        new_entries = set(current_keys) - set(old_keys)", inject_closed_trades)

# 3. Write the session_summary_job function
session_summary_func = """
async def session_summary_job(context: ContextTypes.DEFAULT_TYPE):
    logger.info("Seans sonu özeti tetiklendi.")
    import json
    import os
    from datetime import datetime
    import pytz
    
    state_file = "varant_state.json"
    if not os.path.exists(state_file): return
    
    try:
        with open(state_file, 'r') as f:
            state = json.load(f)
            longs = state.get("long", [])
            shorts = state.get("short", [])
            daily_closed = state.get("daily_closed_trades", [])
    except Exception as e:
        logger.error(f"Seans özeti okuma hatası: {e}")
        return
        
    turkey_tz = pytz.timezone('Europe/Istanbul')
    date_str = datetime.now(turkey_tz).strftime('%d.%m.%Y')
    
    msg = f"📊 <b>SEANS SONU ÖZETİ ({date_str})</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    
    has_content = False
    if longs:
        msg += "�� <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\n"
        for s in longs:
            pnl_str = f"+%{s['pnl']:.2f}" if s.get('pnl',0) > 0 else f"%{s.get('pnl',0):.2f}"
            msg += f" ├ <b>#{s['ticker']}</b> ({pnl_str} Ciro)\n"
        msg += " └────────────────\n\n"
        has_content = True
        
    if shorts:
        msg += "🔴 <b>AÇIKTA BEKLEYEN ZARARLI/SHORT POZİSYONLAR</b>\n"
        for s in shorts:
            pnl_str = f"+%{s['pnl']:.2f}" if s.get('pnl',0) > 0 else f"%{s.get('pnl',0):.2f}"
            msg += f" ├ <b>#{s['ticker']}</b> ({pnl_str} Ciro)\n"
        msg += " └────────────────\n\n"
        has_content = True
        
    if daily_closed:
        msg += "💼 <b>GÜN İÇİ KAPANAN İŞLEMLER</b>\n"
        for s in daily_closed:
            pnl_val = s.get('pnl', 0)
            if pnl_val > 0:
                msg += f" ├ <b>#{s['ticker']}</b> (%+{pnl_val:.2f} Kârla TP Oldu)\n"
            else:
                msg += f" ├ <b>#{s['ticker']}</b> (%{pnl_val:.2f} Zararla Stop Oldu)\n"
        msg += " └────────────────\n\n"
        has_content = True
        
    if not has_content:
        msg += "Bugün hiçbir pozisyon hareketliliği yaşanmadı."
        
    try:
        await context.bot.send_message(chat_id=CHAT_ID, text=msg, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Seans özeti gönderme hatası: {e}")
        
    # Clear daily_closed_trades for the next day
    state["daily_closed_trades"] = []
    try:
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=4)
    except Exception as e:
        logger.error(f"Seans özeti sonrası state temizleme hatası: {e}")

"""
# append function if not exist
if "async def session_summary_job" not in text:
    old_def = "async def auto_scan_job(context: ContextTypes.DEFAULT_TYPE):"
    text = text.replace(old_def, session_summary_func + old_def)

# 4. Schedule the job at 18:20
job_schedule = """    t = dt_lib.time(hour=1, minute=0, tzinfo=turkey_tz)
    app.job_queue.run_daily(check_stagnation_job, time=t)"""
    
new_job_schedule = """    t = dt_lib.time(hour=1, minute=0, tzinfo=turkey_tz)
    app.job_queue.run_daily(check_stagnation_job, time=t)
    
    t_summary = dt_lib.time(hour=18, minute=20, tzinfo=turkey_tz)
    app.job_queue.run_daily(session_summary_job, time=t_summary)"""

if "app.job_queue.run_daily(session_summary_job" not in text:
    text = text.replace(job_schedule, new_job_schedule)

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
