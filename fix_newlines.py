import re

with open("scripts/varant_bot.py", "r", encoding="utf-8") as f:
    text = f.read()

# Fix broken string literals across the file where `\n` was literally parsed
import ast
try:
    ast.parse(text)
    print("Syntax OK")
except SyntaxError as e:
    print(f"Fixing Syntax Errors...")

# Since it is hard to regex replace literal broken strings, 
# let's write a targeted regex that looks for physical newlines inside strings that end with "
# Actually, the string doesn't end with ", the quote is at the beginning, and python tells us it's an EOL literal.
# For example: 
# msg += "🟢 <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>
# "
pattern = r'(".*?)(\n\s*")'
# Wait, the `\n` is physically INSIDE the string, breaking it!
def replace_broken_strings(text):
    lines = text.split('\n')
    fixed_lines = []
    i = 0
    while i < len(lines):
        line = lines[i]
        # Check if line contains a string that isn't closed
        # Very brittle if we don't know the exact string!
        
        # Let's just fix the SEANS ÖZETİ blocks by replacing the entire functions!
        i += 1
    return text

# A better way is to just find the functions and replace them!
import ast

def fix_file():
    with open("scripts/varant_bot.py", "r") as f:
        content = f.read()
    
    # We will find the entire broken blocks and replace them.
    # Block 1: Handler for "📊 Seans Özeti" OR "🚨 VIOP Bot Status"
    # It starts at `if text == "📊 Seans Özeti" or text == "🚨 VIOP Bot Status":`
    # and ends at `elif text in ["🚀 Algoritmayı Çalıştır (Tara)", "🔄 Verileri Güncelle", "🚀 Hisse Fırsatlarını Tara"]:`
    
    start_str1 = 'if text == "�� Seans Özeti" or text == "🚨 VIOP Bot Status":'
    end_str1 = '    elif text in ["🚀 Algoritmayı Çalıştır (Tara)", "🔄 Verileri Güncelle", "🚀 Hisse Fırsatlarını Tara"]:'
    
    part1 = content.split(start_str1)[0]
    part_rest = content.split(start_str1)[1]
    part2 = part_rest.split(end_str1)[1]
    
    fixed_handler = """if text == "📊 Seans Özeti" or text == "🚨 VIOP Bot Status":
        logger.info("On-demand Seans Özeti tetiklendi.")
        import json
        import os
        from datetime import datetime
        import pytz
        
        state_file = "varant_state.json"
        
        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                longs = state.get("long", [])
                shorts = state.get("short", [])
                daily_closed = state.get("daily_closed_trades", [])
        except Exception:
            longs, shorts, daily_closed = [], [], []
            
        turkey_tz = pytz.timezone('Europe/Istanbul')
        date_str = datetime.now(turkey_tz).strftime('%d.%m.%Y - %H:%M')
        
        msg = f"📊 <b>SEANS ÖZETİ (ON-DEMAND) - {date_str}</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n\\n"
        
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
            msg += "⚠️ Bugün hiçbir pozisyon hareketliliği yaşanmadı ve elinizde açık işlem yok.\\n"
            
        try:
            from telegram import ReplyKeyboardMarkup
            reply_markup = ReplyKeyboardMarkup(
                [["🚀 Algoritmayı Çalıştır (Tara)", "💼 Güncel Radar"], ["📊 Seans Özeti"]],
                resize_keyboard=True,
                is_persistent=True
            )
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="HTML", reply_markup=reply_markup)
        except Exception as e: 
            logger.error(f"Seans özeti gönderme hatası: {e}")
            
"""
    
    content = part1 + fixed_handler + end_str1 + part2
    
    # Block 2: session_summary_job
    start_str2 = 'async def session_summary_job(context: ContextTypes.DEFAULT_TYPE):'
    end_str2 = 'async def auto_scan_job(context: ContextTypes.DEFAULT_TYPE):'
    
    part1 = content.split(start_str2)[0]
    part_rest = content.split(start_str2)[1]
    part2 = part_rest.split(end_str2)[1]
    
    fixed_summary = """async def session_summary_job(context: ContextTypes.DEFAULT_TYPE):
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
        msg += "�� <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\\n"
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
    content = part1 + fixed_summary + end_str2 + part2
    
    with open("scripts/varant_bot.py", "w") as f:
        f.write(content)
        
fix_file()
