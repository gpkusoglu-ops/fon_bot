import re

with open("scripts/varant_bot.py", "r", encoding="utf-8") as f:
    text = f.read()

# Replace any literal newlines inside double-quote enclosures that start with msg +=
# Since it's only a few lines causing issues, we can just replace them directly.
text = text.replace('        msg += " <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\n"\n        for s in longs:', '        msg += "🟢 <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\\n"\n        for s in longs:')
text = text.replace('            msg += f" ├ <b>#{s[\'ticker\']}</b> ({pnl_str} Ciro)\n"\n        msg += " └────────────────\n\n"\n        has_content = True', '            msg += f" ├ <b>#{s[\'ticker\']}</b> ({pnl_str} Ciro)\\n"\n        msg += " └────────────────\\n\\n"\n        has_content = True')
text = text.replace('        msg += "🔴 <b>AÇIKTA BEKLEYEN ZARARLI/SHORT POZİSYONLAR</b>\n"\n        for s in shorts:', '        msg += "🔴 <b>AÇIKTA BEKLEYEN ZARARLI/SHORT POZİSYONLAR</b>\\n"\n        for s in shorts:')
text = text.replace('            msg += f" ├ <b>#{s[\'ticker\']}</b> ({pnl_str} Ciro)\n"\n        msg += " └────────────────\n\n"\n        has_content = True', '            msg += f" ├ <b>#{s[\'ticker\']}</b> ({pnl_str} Ciro)\\n"\n        msg += " └────────────────\\n\\n"\n        has_content = True')
text = text.replace('        msg += "💼 <b>GÜN İÇİ KAPANAN İŞLEMLER</b>\n"\n        for s in daily_closed:', '        msg += "💼 <b>GÜN İÇİ KAPANAN İŞLEMLER</b>\\n"\n        for s in daily_closed:')
text = text.replace('                msg += f" ├ <b>#{s[\'ticker\']}</b> (%+{pnl_val:.2f} Kârla TP Oldu)\n"\n            else:', '                msg += f" ├ <b>#{s[\'ticker\']}</b> (%+{pnl_val:.2f} Kârla TP Oldu)\\n"\n            else:')
text = text.replace('                msg += f" ├ <b>#{s[\'ticker\']}</b> (%{pnl_val:.2f} Zararla Stop Oldu)\n"\n        msg += " └────────────────\n\n"\n        has_content = True', '                msg += f" ├ <b>#{s[\'ticker\']}</b> (%{pnl_val:.2f} Zararla Stop Oldu)\\n"\n        msg += " └────────────────\\n\\n"\n        has_content = True')

# Let's cleanly replace the entire session_summary_job just in case
def replace_job():
    global text
    start = text.find('async def session_summary_job')
    if start == -1: return
    end = text.find('async def auto_scan_job', start)
    if end == -1: return
    
    clean_job = """async def session_summary_job(context: ContextTypes.DEFAULT_TYPE):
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
    
    msg = f"📊 <b>SEANS SONU ÖZETİ ({date_str})</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n\\n"
    
    has_content = False
    if longs:
        msg += "🟢 <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\\n"
        for s in longs:
            pnl_str = f"+%{s['pnl']:.2f}" if s.get('pnl',0) > 0 else f"%{s.get('pnl',0):.2f}"
            msg += f" ├ <b>#{s['ticker']}</b> ({pnl_str} Ciro)\\n"
        msg += " └────────────────\\n\\n"
        has_content = True
        
    if shorts:
        msg += "🔴 <b>AÇIKTA BEKLEYEN ZARARLI/SHORT POZİSYONLAR</b>\\n"
        for s in shorts:
            pnl_str = f"+%{s['pnl']:.2f}" if s.get('pnl',0) > 0 else f"%{s.get('pnl',0):.2f}"
            msg += f" ├ <b>#{s['ticker']}</b> ({pnl_str} Ciro)\\n"
        msg += " └────────────────\\n\\n"
        has_content = True
        
    if daily_closed:
        msg += "💼 <b>GÜN İÇİ KAPANAN İŞLEMLER</b>\\n"
        for s in daily_closed:
            pnl_val = s.get('pnl', 0)
            if pnl_val > 0:
                msg += f" ├ <b>#{s['ticker']}</b> (%+{pnl_val:.2f} Kârla TP Oldu)\\n"
            else:
                msg += f" ├ <b>#{s['ticker']}</b> (%{pnl_val:.2f} Zararla Stop Oldu)\\n"
        msg += " └────────────────\\n\\n"
        has_content = True
        
    if not has_content:
        msg += "Bugün hiçbir pozisyon hareketliliği yaşanmadı.\\n"
        
    try:
        await context.bot.send_message(chat_id=CHAT_ID, text=msg, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Seans özeti gönderme hatası: {e}")
        
    state["daily_closed_trades"] = []
    try:
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=4)
    except Exception: pass

"""
    text = text[:start] + clean_job + text[end:]

replace_job()

with open("scripts/varant_bot.py", "w", encoding="utf-8") as f:
    f.write(text)

import ast
try:
    ast.parse(text)
    print("SUCCESS")
except Exception as e:
    print("FAILED:", e)
