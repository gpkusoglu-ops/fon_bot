import os

with open("scripts/varant_bot.py", "r", encoding="utf-8") as f:
    content = f.read()

# Locate where it was chopped off.
chop_idx = content.find("    state_data = {")

if chop_idx != -1:
    content = content[:chop_idx]

tail_code = """    state_data = {
        "keys": current_keys,
        "long": long_stocks, 
        "hedge": hedge_stocks, 
        "hedge_close": hedge_close_stocks,
        "exit": exit_stocks, 
        "short": short_stocks, 
        "s_hedge": short_hedge_stocks, 
        "s_hedge_close": short_hedge_close_stocks,
        "s_exit": short_exit_stocks, 
        "l_trail": long_trail_stocks, 
        "s_trail": short_trail_stocks
    }
    
    if is_auto:
        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                old_keys = state.get("keys", [])
                daily_closed_trades = state.get("daily_closed_trades", [])
        except Exception:
            daily_closed_trades = []
            old_keys = []
            
        for s in exit_stocks + short_exit_stocks + hedge_close_stocks + short_hedge_close_stocks + long_trail_stocks + short_trail_stocks:
            if not any(dc.get('ticker') == s['ticker'] and dc.get('pos_type') == s['pos_type'] for dc in daily_closed_trades):
                daily_closed_trades.append(s)
                
        state_data["daily_closed_trades"] = daily_closed_trades
                
        new_entries = set(current_keys) - set(old_keys)
        if not new_entries:
            try:
                with open(state_file, 'w') as f:
                    json.dump(state_data, f, indent=4)
            except Exception: pass
            return

    try:
        with open(state_file, 'w') as f:
            json.dump(state_data, f, indent=4)
    except Exception: pass

    if not current_keys:
        if is_auto: return
        msg = (
            "🎯 <b>QUANT VARANT RADARI</b>\\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━\\n\\n"
            "⚠️ <b>SİNYAL BULUNAMADI</b>\\n\\n"
            "SRSI & LRSI algoritmalarında net bir formasyon oluşmadı.\\n\\n"
            "<i>Piyasa yatay seyrediyor veya indikatörler nötr durumda.</i>"
        )
    else:
        now_str = datetime.now().strftime("%d.%m.%Y - %H:%M")
        title_prefix = "🤖 <b>OTOMATİK ÇOKLU ZAMAN TARAMA</b>\\n\\n" if is_auto else ""
        msg = (
            f"{title_prefix}"
            f"🎯 <b>QUANT VARANT RADARI (ALGO ON)</b>\\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
            f"📊 <b>Strateji:</b> Alt Fitilsiz HA + SRSI(14,3,3) + LRSI + %5 İz Süren\\n"
            f"⏱ <b>Zaman:</b> {now_str}\\n\\n"
        )
        
        if long_stocks:
            msg += "✅ <b>GÜÇLÜ ALIM SİNYALİ (CALL AL)</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
            for s in long_stocks:
                msg += f"🟢 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\\n"
                msg += f" ├ 📈 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Boğa Bölgesi)\\n"
                msg += f" ├ 🌊 <b>Laguerre (FE):</b> {s['lrsi']:.2f} (>0.2 Onay)\\n"
                msg += f" └ 🔥 <b>Bildirim:</b> Portföyün %25'iyle CALL Varantı alımı yapılabilir.\\n\\n"
                
        if hedge_stocks:
            msg += "🛡 <b>DÜZELTME UYARISI (HEDGE PUT AL)</b>\\n(RSI>50 Trendinde Geçici Kırılım Belirti)\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
            for s in hedge_stocks:
                msg += f"🟡 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\\n"
                msg += f" ├ 📉 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Aşırı Alım)\\n"
                msg += f" ├ 🌊 <b>Laguerre (FE):</b> {s['lrsi']:.2f} (<0.8 Sapma)\\n"
                msg += f" └ 🛡 <b>Bildirim:</b> Call pozisyonunu %100 korumak için, sepetin %50'si kadar PUT Varantı ile Hedge yapılsın.\\n\\n"
                
        if exit_stocks:
            msg += "🚨 <b>TREND ÇÖKTÜ - ACİL ÇIKIŞ (STOP-LOSS/EXIT)</b>\\n(İndikatörler tamamen patladı veya Kırmızı Mum Geldi)\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
            for s in exit_stocks:
                msg += f"🔴 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\\n"
                msg += f" ├ 💰 <b>Kapanış Kâr/Zarar:</b> %{s.get('pnl', 0):.2f}\\n"
                msg += f" ├ 🔼 <b>Ulaşılan Max Kâr:</b> %{s.get('peak_pnl', 0):.2f}\\n"
                msg += f" ├ 🔽 <b>Ulaşılan Max Dip:</b> %{s.get('dip_pnl', 0):.2f}\\n"
                msg += f" ├ 📉 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Ayı Bölgesi)\\n"
                msg += f" └ ⚠️ <b>Bildirim:</b> POZİSYONU TAMAMEN SAT / HİÇBİR ŞEY TUTMA.\\n\\n"
                
        if hedge_close_stocks:
            msg += "🟢 <b>HEDGE KAPAT / TREND DEVAM EDİYOR</b>\\n(Düzeltme bitti, trend yukarı yönlü kalktı)\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
            for s in hedge_close_stocks:
                msg += f"✅ <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\\n"
                msg += f" ├ 💰 <b>Hedge Kâr/Zarar:</b> %{s.get('pnl', 0):.2f}\\n"
                msg += f" └ 🛡 <b>Bildirim:</b> PUT Varantlarını (Hedge) Zarar/Kar bakmadan elden çıkar, CALL ları tutmaya devam et.\\n\\n"
                
        if long_trail_stocks:
            msg += "🤑 <b>%5 İZ SÜREN STOP PATLADI (KÂR AL - TP)</b>\\n(Trend Yeşil, ancak tepe %5 eridi! Kârı Kilitle!)\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
            for s in long_trail_stocks:
                msg += f"💼 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\\n"
                msg += f" ├ 💰 <b>Kapanış Kârı:</b> %{s.get('pnl', 0):.2f}\\n"
                msg += f" ├ 🚀 <b>Görülmüş Olan Max Kâr:</b> %{s.get('peak_pnl', 0):.2f}\\n"
                msg += f" └ 🎯 <b>Bildirim:</b> TP (Take Profit) Noktasına Çarptı. BAŞARILI BİR TRADE! Nakite geç.\\n\\n"
                
        if short_stocks:
            msg += "🔥 <b>GÜÇLÜ SATIŞ SİNYALİ (PUT AL / AÇIĞA SAT)</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
            for s in short_stocks:
                msg += f"🔻 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\\n"
                msg += f" ├ 📉 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Ayı Bölgesi)\\n"
                msg += f" └ ⚠️ <b>Bildirim:</b> Çok Ciddi Düşüş İhtimali, PUT Varantı Onaylandı.\\n\\n"

    try:
        from telegram import ReplyKeyboardMarkup
        reply_markup = ReplyKeyboardMarkup(
            [["🚀 Algoritmayı Çalıştır (Tara)", "💼 Güncel Radar"], ["📊 Seans Özeti"]],
            resize_keyboard=True,
            is_persistent=True
        )
        if not is_auto and loading_msg:
            await context.bot.delete_message(chat_id=chat_id, message_id=loading_msg.message_id)
            
        await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="HTML", reply_markup=reply_markup)
    except Exception as e:
        logger.error(f"Telegram mesaj gönderme hatası: {e}")

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    chat_id = update.effective_chat.id
    logger.info(f"COMMAND TRIGGERED IN CHAT ID: {chat_id}")
    
    if text == "📊 Seans Özeti" or text == "🚨 VIOP Bot Status":
        logger.info("On-demand Seans Özeti tetiklendi.")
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
                msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> ({pnl_str} Ciro)\\n"
            msg += " └────────────────\\n\\n"
            has_content = True
            
        if daily_closed:
            msg += "💼 <b>GÜN İÇİ KAPANAN İŞLEMLER</b>\\n"
            for s in daily_closed:
                pnl_val = s.get('pnl', 0)
                if pnl_val > 0:
                    msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> (%+{pnl_val:.2f} Kârla TP Oldu)\\n"
                else:
                    msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> (%{pnl_val:.2f} Zararla Stop Oldu)\\n"
            msg += " └────────────────\\n\\n"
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
            logger.error(f"Seans özeti gönderme hatası: {e}")
            
    elif text == "💼 Güncel Radar":
        state_file = "varant_state.json"
        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                longs = state.get("long", [])
                hedges = state.get("hedge", [])
                exits = state.get("exit", [])
        except Exception:
            longs, hedges, exits = [], [], []
            
        if not longs and not hedges and not exits:
            msg = "⚠️ <b>Şu anda modelin radarında güncel pozisyon raporu bulunmuyor.</b>"
        else:
            now_str = datetime.now().strftime("%d.%m.%Y - %H:%M")
            msg = (
                f"💼 <b>GÜNCEL HİSSE POZİSYONLARI (RADAR)</b>\\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
                f"⏱ <b>Zaman:</b> {now_str}\\n\\n"
            )
            
            if longs:
                msg += "✅ <b>RADARDA OLAN (CALL) FIRSATLAR</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
                for s in longs:
                    msg += f"🟢 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\\n"
                    msg += f" ├ 💰 <b>Anlık Kâr/Zarar:</b> %{s.get('pnl', 0):.2f}\\n"
                    msg += f" ├ 📈 <b>RSI(14):</b> %{s.get('rsi_1d', 0):.1f}\\n"
                    msg += f" └ 🚀 <b>Laguerre:</b> {s.get('lrsi', 1.0):.2f}\\n\\n"
                    
        try:
            from telegram import ReplyKeyboardMarkup
            reply_markup = ReplyKeyboardMarkup(
                [["🚀 Algoritmayı Çalıştır (Tara)", "💼 Güncel Radar"], ["📊 Seans Özeti"]],
                resize_keyboard=True,
                is_persistent=True
            )
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="HTML", reply_markup=reply_markup)
        except Exception as e:
            logger.error(f"Telegram mesaj hatası: {e}")

    elif text in ["🚀 Algoritmayı Çalıştır (Tara)", "🔄 Verileri Güncelle", "🚀 Hisse Fırsatlarını Tara"]:
        await run_hybrid_scan(context, chat_id, is_auto=False)

async def check_stagnation_job(context: ContextTypes.DEFAULT_TYPE):
    # Devre dısı birakıldı cunku sadece 1h - 1d dual scan isteildi
    pass

async def session_summary_job(context: ContextTypes.DEFAULT_TYPE):
    logger.info("Seans sonu özeti tetiklendi.")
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
            msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> ({pnl_str} Ciro)\\n"
        msg += " └────────────────\\n\\n"
        has_content = True
        
    if daily_closed:
        msg += "💼 <b>GÜN İÇİ KAPANAN İŞLEMLER</b>\\n"
        for s in daily_closed:
            pnl_val = s.get('pnl', 0)
            if pnl_val > 0:
                msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> (%+{pnl_val:.2f} Kârla TP Oldu)\\n"
            else:
                msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> (%{pnl_val:.2f} Zararla Stop Oldu)\\n"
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

async def auto_scan_job(context: ContextTypes.DEFAULT_TYPE):
    logger.info("Zamanlanmış otomatik tarama başlatılıyor...")
    await run_hybrid_scan(context, chat_id=CHAT_ID, is_auto=True)

def start_bot():
    logger.info("BistVarantBot Hybrid Engine (Dual-Scan) başlatılıyor...")
    application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    
    application.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), message_handler))
    
    import datetime as dt_lib
    import pytz
    turkey_tz = pytz.timezone('Europe/Istanbul')
    
    t1 = dt_lib.time(hour=9, minute=55, tzinfo=turkey_tz)
    t2 = dt_lib.time(hour=11, minute=30, tzinfo=turkey_tz)
    t3 = dt_lib.time(hour=14, minute=30, tzinfo=turkey_tz)
    t4 = dt_lib.time(hour=16, minute=30, tzinfo=turkey_tz)
    
    application.job_queue.run_daily(auto_scan_job, time=t1)
    application.job_queue.run_daily(auto_scan_job, time=t2)
    application.job_queue.run_daily(auto_scan_job, time=t3)
    application.job_queue.run_daily(auto_scan_job, time=t4)
    
    stagnation_time = dt_lib.time(hour=1, minute=0, tzinfo=turkey_tz)
    application.job_queue.run_daily(check_stagnation_job, time=stagnation_time)
    
    eod_time = dt_lib.time(hour=18, minute=20, tzinfo=turkey_tz)
    application.job_queue.run_daily(session_summary_job, time=eod_time)
    
    application.run_polling()

if __name__ == '__main__':
    start_bot()
"""

with open("scripts/varant_bot.py", "w", encoding="utf-8") as f:
    f.write(content + tail_code)
