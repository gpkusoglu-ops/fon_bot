import re

with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

# 1. Replace the keyboard button text globally
text = text.replace('"🚨 VIOP Bot Status"', '"📊 Seans Özeti"')

# 2. Extract the summary logic so it can be called on-demand
# Replace the handler logic for the old VIOP Bot Status
old_viop_handler = """    if text == "📊 Seans Özeti":
        msg = (
            "🚨 <b>VIOP ÖNCÜ RADAR SİSTEMİ BİLGİSİ</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "VIOP botu TradingView üzerinde barındırılmaktadır ve 7/24 uykusuz çalışarak formasyonları analiz eder.\n\n"
            "Manuel bir taramaya ihtiyacı yoktur, balina sinyali geldiğinde otomatik düşer. 🐳🎯"
        )
        try:
            from telegram import ReplyKeyboardMarkup
            reply_markup = ReplyKeyboardMarkup(
                [["🚀 Algoritmayı Çalıştır (Tara)", "💼 Güncel Radar"], ["📊 Seans Özeti"]],
                resize_keyboard=True,
                is_persistent=True
            )
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="HTML", reply_markup=reply_markup)
        except: pass"""

new_summary_handler = """    if text == "📊 Seans Özeti":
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
        
        msg = f"📊 <b>SEANS ÖZETİ (ON-DEMAND) - {date_str}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        
        has_content = False
        if longs:
            msg += "🟢 <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\n"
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
            msg += "⚠️ Bugün hiçbir pozisyon hareketliliği yaşanmadı ve elinizde açık işlem yok."
            
        try:
            from telegram import ReplyKeyboardMarkup
            reply_markup = ReplyKeyboardMarkup(
                [["🚀 Algoritmayı Çalıştır (Tara)", "💼 Güncel Radar"], ["📊 Seans Özeti"]],
                resize_keyboard=True,
                is_persistent=True
            )
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="HTML", reply_markup=reply_markup)
        except Exception as e: 
            logger.error(f"Seans özeti gönderme hatası: {e}")"""

text = text.replace(old_viop_handler, new_summary_handler)

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
