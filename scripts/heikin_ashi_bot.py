import yfinance as yf
import pandas as pd
import warnings
import json
import os
import argparse
import yfinance as yf
import pandas as pd
import warnings
import json
import os
import argparse
import time
import requests
import asyncio
import subprocess
from datetime import datetime, time as dtime, timezone, timedelta
from heikin_ashi_fon import analyze_bist

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, CallbackQueryHandler, ContextTypes

warnings.filterwarnings('ignore')

TELEGRAM_BOT_TOKEN = os.getenv("HEIKIN_ASHI_BOT_TOKEN", "8646677775:AAH8a8HDtN7zck6cumNdRILCf3lE6Roei20")
TELEGRAM_CHAT_ID = os.getenv("HEIKIN_ASHI_CHAT_ID", "-5273510487")
STATE_FILE = "/Users/alimacpc/fon/ha_last_state.json"
MACRO_FILE = "/Users/alimacpc/fon/macro_state.json"

WATCHLIST = {
    "XU030.IS": "BİST 30",
    "XU100.IS": "BİST 100",
    "XUTUM.IS": "BİST Tüm",
    "BZ=F": "Brent Petrol (UKOIL)",
    "GC=F": "Altın (GOLD)",
    "SI=F": "Gümüş (SILVER)"
}

def analyze_single_symbol(symbol, name):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Heikin Ashi taraması başlatıldı ({name} - {symbol})...")
    
    result = analyze_bist(symbol)
    if not result:
        return None
        
    current_signal = result["signal_text"]
    
    # Load last state
    last_signal = None
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                state = json.load(f)
                last_signal = state.get(symbol, {}).get("last_signal")
        except: pass
        
    signal_changed = (current_signal != last_signal and "BEKLE" not in current_signal)
    
    # Save macro state
    macro_state = {}
    if os.path.exists(MACRO_FILE):
        try:
            with open(MACRO_FILE, "r") as f:
                macro_state = json.load(f)
        except: pass
        
    macro_state[symbol] = {
        "sinyal": "AL" if result["signal_al"] else ("SAT" if result["signal_sat"] else "NÖTR"),
        "ha_weekly": result.get('last_weekly_color', "Unknown"),
        "fiyat": 0,
        "tarih": result["timestamp"],
        "grafik_link": "Heikin Ashi (Local Script)",
        "indicator_sayisi": 1,
        "uyumsuzluk": False
    }
    with open(MACRO_FILE, "w") as f:
        json.dump(macro_state, f, indent=4)
        
    # Save current state
    new_state = {}
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                new_state = json.load(f)
        except: pass
        
    new_state[symbol] = {
        "last_signal": current_signal,
        "timestamp": datetime.now().isoformat()
    }
    
    with open(STATE_FILE, "w") as f:
        json.dump(new_state, f, indent=4)
        
    return {
        "result": result,
        "symbol": symbol,
        "name": name,
        "changed": signal_changed,
        "last_signal": last_signal,
        "current_signal": current_signal
    }

def format_alert_message(data):
    name = data["name"]
    symbol = data["symbol"]
    result = data["result"]
    current_signal = data["current_signal"]
    last_signal = data["last_signal"]
    
    msg = f"‼️ <b>SİNYAL DEĞİŞİMİ TESPİT EDİLDİ</b> ‼️\n\n"
    msg += f"📊 <b>{name} ({symbol}) - HTF 5 Günlük Trend Analizi</b>\n\n"
    msg += f"▪️ <b>Günlük Kapanışlar:</b>\n"
    
    history = result.get('history_5d', [])
    if history:
        for day in history:
            pct = day['pct']
            c = "🟩 AL" if day['color'] == 'Green' else "🟥 SAT"
            pct_str = f"%+{pct:.2f}" if pct > 0 else f"%{pct:.2f}"
            msg += f"   ㄴ <code>[{day['date']}]</code>: {pct_str} | {c}\n"
    else:
        msg += f"   ㄴ Günlük geçmiş hesaplanamadı.\n"
        
    w_col = result.get('last_weekly_color')
    msg += f"\nSon Haftalık Mum: <b>{'🟩 Green' if w_col == 'Green' else '🟥 Red' if w_col == 'Red' else 'Bilinmiyor'}</b>\n"
    msg += f"---------------------------------------\n"
    msg += f"YENİ SİNYAL: <b>{current_signal}</b>\n"
    msg += f"=======================================\n\n"
    
    prev_sig_str = last_signal if last_signal else "Bilinmiyor"
    msg += f"🕰 <b>Önceki Sinyal Durumu:</b>\n"
    msg += f"<i>{prev_sig_str}</i>\n"
    return msg

def format_summary_message(all_data):
    msg = "📊 <b>HEIKIN ASHI GENEL PİYASA DURUMU</b>\n\n"
    for data in all_data:
        if not data: continue
        name = data["name"]
        symbol = data["symbol"]
        current_signal = data["current_signal"]
        w_col = data["result"].get('last_weekly_color')
        w_icon = "🟩" if w_col == "Green" else "🟥" if w_col == "Red" else "⬜"
        
        # Parse the daily colors if possible to show some sparklines
        history = data["result"].get('history_5d', [])
        sparkline = ""
        if history:
            sparkline = " ".join(["🟩" if day['color'] == 'Green' else "🟥" for day in history])
            
        msg += f"▪️ <b>{name}</b> ({symbol})\n"
        msg += f"   ㄴ Sinyal: <b>{current_signal}</b>\n"
        msg += f"   ㄴ Haftalık: {w_icon} | Günlük: {sparkline}\n\n"
    
    msg += f"🕰 <i>Son Güncelleme: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</i>"
    return msg

async def daemon_task(context: ContextTypes.DEFAULT_TYPE):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Daemon Task Başladı...")
    for symbol, name in WATCHLIST.items():
        data = analyze_single_symbol(symbol, name)
        if data and data["changed"]:
            alert_msg = format_alert_message(data)
            try:
                await context.bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=alert_msg, parse_mode="HTML")
            except Exception as e:
                print(f"Telegram alert send failed: {e}")
        await asyncio.sleep(5) 

async def fintables_daily_task(context: ContextTypes.DEFAULT_TYPE):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Gece Otomatik Tefas Güncellemesi Başlatılıyor...")
    try:
        msg = await context.bot.send_message(chat_id=TELEGRAM_CHAT_ID, text="🌙 <b>Gece Otomatik Tarama Başladı</b>\n\nTefas ve Alpha King verileri senkronize ediliyor...", parse_mode="HTML")
        temp_file = os.path.join(os.path.dirname(__file__), "..", "temp_heikin_msg_id.txt")
        with open(temp_file, "w") as f:
            f.write(f"{TELEGRAM_CHAT_ID},{msg.message_id}")
            
        script_path = os.path.join(os.path.dirname(__file__), "tefas_fon_secici.py")
        subprocess.Popen(["python3", script_path])
    except Exception as e:
        print(f"Gece tarama hatası: {e}")

async def guncelle_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    msg = await context.bot.send_message(chat_id=chat_id, text="🔄 <b>Tefas ve Alpha Verileri Senkronize Ediliyor...</b>\n\nBu işlem 1-2 dakika sürebilir, lütfen bekleyin. ⏳", parse_mode="HTML")
    
    temp_file = os.path.join(os.path.dirname(__file__), "..", "temp_heikin_msg_id.txt")
    with open(temp_file, "w") as f:
        f.write(f"{chat_id},{msg.message_id}")
        
    script_path = os.path.join(os.path.dirname(__file__), "tefas_fon_secici.py")
    subprocess.Popen(["python3", script_path])

async def refresh_fintables_btn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "refresh_fintables":
        chat_id = query.message.chat_id
        msg = await query.edit_message_text("🔄 <b>Tefas ve Alpha Verileri Senkronize Ediliyor...</b>\n\nBu işlem 1-2 dakika sürebilir, lütfen bekleyin. ⏳", parse_mode="HTML")
        
        temp_file = os.path.join(os.path.dirname(__file__), "..", "temp_heikin_msg_id.txt")
        with open(temp_file, "w") as f:
            f.write(f"{chat_id},{msg.message_id}")
            
        script_path = os.path.join(os.path.dirname(__file__), "tefas_fon_secici.py")
        subprocess.Popen(["python3", script_path])

async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = await update.message.reply_text("🔄 Analiz başlatılıyor, lütfen bekleyin...", parse_mode="HTML")
    
    all_data = []
    for symbol, name in WATCHLIST.items():
        data = analyze_single_symbol(symbol, name)
        all_data.append(data)
        
    final_msg = format_summary_message(all_data)
    
    keyboard = [[InlineKeyboardButton("🔄 Analiz Yenile", callback_data="refresh_heikin")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await msg.edit_text(text=final_msg, parse_mode="HTML", reply_markup=reply_markup)

async def refresh_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "refresh_heikin":
        await query.edit_message_text("🔄 Güncel veriler çekiliyor...", parse_mode="HTML")
        
        all_data = []
        for symbol, name in WATCHLIST.items():
            data = analyze_single_symbol(symbol, name)
            all_data.append(data)
            
        final_msg = format_summary_message(all_data)
        
        keyboard = [[InlineKeyboardButton("🔄 Analiz Yenile", callback_data="refresh_heikin")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        # Sadece yazı değiştiyse api hata fırlatabilir (BadRequest: Message is not modified), bu yüzden deniyoruz
        try:
            await query.edit_message_text(text=final_msg, parse_mode="HTML", reply_markup=reply_markup)
        except Exception as e:
            if "Message is not modified" in str(e):
                pass
            else:
                print(f"Refresh Error: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--daemon", action="store_true", help="Arkaplanda çalıştır (Saat başı liste tarar ve bot dinler)")
    args = parser.parse_args()
    
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("heikin", start_cmd))
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("guncelle", guncelle_cmd))
    app.add_handler(CallbackQueryHandler(refresh_button, pattern="^refresh_heikin$"))
    app.add_handler(CallbackQueryHandler(refresh_fintables_btn, pattern="^refresh_fintables$"))
    
    if args.daemon:
        print("Bot arkaplan modunda ve dinliyor...")
        job_queue = app.job_queue
        # Run every 1 hour (3600 seconds) for Heikin Ashi alerts
        job_queue.run_repeating(daemon_task, interval=3600, first=10)
        
        # Gece Otomatik Güncelleme: Her gece saat 01:00'da (Türkiye Saati: UTC+3)
        tz_tr = timezone(timedelta(hours=3))
        t = dtime(hour=1, minute=0, tzinfo=tz_tr)  # 01:00 AM
        job_queue.run_daily(fintables_daily_task, time=t)
        
        app.run_polling()
    else:
        print("Uyarı: Bu betiği cron üzerinden çağırıyorsanız, --daemon flag'i ile çalıştırmalısınız. Eski polling çakışmasını engellemek için Sadece Komut modunda polling iptal edildi.")
