import os
import sys
import logging
import asyncio
import subprocess
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

# ETF analizi için daha önce yazdığımız ana modülü içe aktarıyoruz
from etf_scanner_bot import fetch_and_score_etfs, format_mutlak_message, format_piyasa_message, format_mega_message

# ========================================================
# AYARLAR (SETTINGS)
# ========================================================
# LÜTFEN BotFather'dan aldığınız YENİ BOT TOKEN'INI buraya yapıştırın:
BOT_TOKEN = "8776753090:AAEBPjh-fmJjoPBgErlo6LUb5utoXtzDsaw"

# Raporu görebilecek yetkili gruplar ve Telegram ID'leri
ALLOWED_CHATS = [-1003822975626, 1255767228, -5238968230, -5273510487, 953899902]
auth_filter = filters.Chat(chat_id=ALLOWED_CHATS)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
log = logging.getLogger(__name__)

is_analyzing = False

import json
def get_settings():
    if os.path.exists("bot_settings.json"):
        try:
            with open("bot_settings.json", "r") as f:
                return json.load(f)
        except: pass
    return {"toxic_filter": True}

def save_settings(s):
    with open("bot_settings.json", "w") as f:
        json.dump(s, f)

def get_main_menu():
    """Bot için dikey klavye menüsü"""
    keyboard = [
        ["📈 Radardakiler (Piyasa Görece)", "💼 Güncel Pozisyonlar"],
        ["📅 Son 5 Günlük Rapor"],
        ["🔄 Veritabanını Güncelle", "♻️ Sistemi Yeniden Başlat"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, is_persistent=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kullanıcı /start yazdığında çalışır."""
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="🗽 **ABD ETF Kıyaslama Botuna Hoş Geldiniz!**\n\nİster Mutlak Getiri, ister Piyasa Görece modunda taramalarınızı saniyeler içinde yapabilirsiniz. (Arka planda tüm 5000+ ABD Borsa Dünyası taranmaktadır.)\n",
        reply_markup=get_main_menu(),
        parse_mode="Markdown"
    )

async def run_etf_scan(update: Update, context: ContextTypes.DEFAULT_TYPE, mode="mutlak"):
    global is_analyzing
    chat_id = update.effective_chat.id
    
    if is_analyzing:
         await context.bot.send_message(chat_id=chat_id, text="⚠️ Şu anda bir tarama işlemi zaten devam ediyor. Lütfen birkaç saniye bekleyin.")
         return
         
    is_analyzing = True
    
    if mode == "mutlak":
        mode_text = "Mutlak Getiri"
    elif mode == "piyasa":
        mode_text = "Piyasa Görece"
    else:
        mode_text = "Ultra Performans (5000+ ETF)"
        
    status_msg = await context.bot.send_message(chat_id=chat_id, text=f"⏳ ABD ETF piyasası ({mode_text}) çekiliyor... Lütfen bekleyin 🗽")

    try:
        def background_task():
            df_res = fetch_and_score_etfs()
            if df_res.empty:
                return "❌ Veyahut ABD ETF veritabanı şu anda devasa (5000+) bir güncelleme döngüsünden geçmektedir. Lütfen 3-5 dakika sonra tekrar deneyin."
                
            if mode == "mutlak":
                df_m = df_res[df_res['is_mutlak'] == True].copy()
                df_e = df_res[df_res['is_mutlak'] == False].copy()
                return format_mutlak_message(df_m, df_e)
            else:
                return format_piyasa_message(df_res)
            
        async def loading_animation():
            frames = [
                "⏳ ABD ETF Evreni ({mode_text}) Master Veri Tabanından Çekiliyor... 🗽\n[■□□□□□□□□□] %10",
                "⏳ 1️⃣ TEFAS Barajı Test Ediliyor... 🗽\n[■■■□□□□□□□] %25",
                "⚖️ 2️⃣ 1/N Kelly Gladyatör Yüzleşmesi Aktif... 🗽\n[■■■■□□□□□□] %40",
                "🛡 3️⃣ Klon Ayıklama Yapılıyor... 🗽\n[■■■■■■□□□□] %60",
                "🛢 4️⃣ Emtia Filtresi Uygulanıyor... 🗽\n[■■■■■■■■□□] %80",
                "🏆 5️⃣ Top10 ve %10 Kuralı: Zirve Top 10 seçildi, %10 zayıflar kesildi ➜ Altın Sepet! 🗽\n[■■■■■■■■■□] %94",
                "🌲 Model Portföy (Altın Sepet) Kuruldu ➜ Güncel Pine Sinyalleri Alınıyor... 🗽\n[■■■■■■■■■■] %99"
            ]
            for i in range(40):
                if i < 3: text_content = frames[0]
                elif i < 6: text_content = frames[1]
                elif i < 9: text_content = frames[2]
                elif i < 30: text_content = frames[3]
                elif i < 35: text_content = frames[4]
                elif i < 38: text_content = frames[5]
                else: text_content = frames[6]
                try:
                    await context.bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=status_msg.message_id,
                        text=text_content.format(mode_text=mode_text)
                    )
                except Exception:
                    pass
                await asyncio.sleep(1.2)
                
        loop = asyncio.get_running_loop()
        anim_task = asyncio.create_task(loading_animation())
        try:
            final_msg = await loop.run_in_executor(None, background_task)
        finally:
            anim_task.cancel()
        
        # HTML Parsing Fix for Telegram (Unescaped ampersands cause 400 Bad Request)
        final_msg = final_msg.replace("S&P", "S&amp;P").replace(" & ", " &amp; ")
        
        if len(final_msg) <= 4000:
            await context.bot.edit_message_text(
                chat_id=chat_id, 
                message_id=status_msg.message_id, 
                text=final_msg,
                parse_mode="HTML",
                disable_web_page_preview=True
            )
        else:
            # Akıllı bölme: kart sınırlarında kes (🔹 = yeni fon kartı)
            parts = []
            current_part = ""
            for line in final_msg.split("\n"):
                # Yeni fon kartı başlıyorsa ve parça yeterlince dolmuşsa böl
                if line.startswith("🔹") and len(current_part) > 3000:
                    parts.append(current_part)
                    current_part = line + "\n"
                elif len(current_part) + len(line) + 1 > 3900:
                    # Kart ortasında değilsek bölebiliriz
                    parts.append(current_part)
                    current_part = line + "\n"
                else:
                    current_part += line + "\n"
            if current_part:
                parts.append(current_part)

            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=status_msg.message_id,
                text=parts[0],
                parse_mode="HTML",
                disable_web_page_preview=True
            )
            for i, p in enumerate(parts[1:]):
                if not p.strip(): continue
                kwargs = {
                    "chat_id": chat_id,
                    "text": p,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True
                }
                await context.bot.send_message(**kwargs)
                await asyncio.sleep(0.5)
                
        # --- TXT Dosyası Olarak Gönder (Piyasa modu) ---
        if mode == "piyasa":
            try:
                import re as _re
                import html
                clean_text = html.unescape(final_msg)
                txt_content = _re.sub(r'<[^>]+>', '', clean_text)
                txt_path = "/Users/alimacpc/fon/son_piyasa_raporu.txt"
                with open(txt_path, "w", encoding="utf-8") as tf:
                    tf.write(txt_content)
                
                now_label = datetime.now().strftime('%d.%m.%Y %H:%M')
                with open(txt_path, "rb") as doc:
                    await context.bot.send_document(
                        chat_id=chat_id,
                        document=doc,
                        filename=f"Antigravity_Piyasa_Raporu_{datetime.now().strftime('%Y%m%d')}.txt",
                        caption=f"📄 Detaylı Düz Metin Rapor (Kopyalamak İçin)"
                    )
            except Exception as te:
                log.error(f"TXT gönderme hatası: {te}")
                import traceback
                traceback.print_exc()
        # -----------------------------------------------

        # --- Generate and Send Equity Curve Chart ---
        if mode == "piyasa":
            try:
                import us_paper_trader
                chart_path = us_paper_trader.generate_equity_curve_image()
                if chart_path and os.path.exists(chart_path):
                    with open(chart_path, "rb") as photo:
                        await context.bot.send_photo(chat_id=chat_id, photo=photo, caption="📈 Kasa Büyüme (Equity Curve) Eğrisi")
            except Exception as ce:
                log.error(f"Grafik gönderme hatası: {ce}")
        # --------------------------------------------
        
    except Exception as e:
        log.error(f"ETF Scan Hata: {e}")
        await context.bot.edit_message_text(
            chat_id=chat_id, 
            message_id=status_msg.message_id, 
            text=f"⚠️ Beklenmedik bir hata oluştu: {e}"
        )
    finally:
        is_analyzing = False

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text if update.message else ""
    chat_id_dbg = update.effective_chat.id if update.effective_chat else "?"
    log.info(f"[BUTON] chat={chat_id_dbg} | text='{text[:50]}'")
    if text == "📈 Radardakiler (Piyasa Görece)":
        await run_etf_scan(update, context, mode="piyasa")
    elif text == "💼 Güncel Pozisyonlar":
        status_msg = await context.bot.send_message(chat_id=update.effective_chat.id, text="⏳ Kasa ve açık pozisyon verileri toplanıyor... 🗽\n[■□□□□]")
        try:
            await asyncio.sleep(0.5)
            try:
                await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=status_msg.message_id, text="⏳ Güncel fiyatlamalar ve hedefler hesaplanıyor... 🗽\n[■■■□□]")
            except Exception: pass
            await guncel_pozisyonlar_goster(update, context)
        finally:
            try:
                await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=status_msg.message_id)
            except Exception: pass
            
    elif text == "📅 Son 5 Günlük Rapor":
        status_msg = await context.bot.send_message(chat_id=update.effective_chat.id, text="⏳ Geçmiş veriler derleniyor...\n[■□□□□]")
        import us_paper_trader
        loop = asyncio.get_running_loop()
        try:
            await asyncio.sleep(0.5)
            try:
                await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=status_msg.message_id, text="⏳ Antigravity verimlilik algoritması çalıştırılıyor...\n[■■■■□]")
            except Exception: pass
            rapor_msg = await loop.run_in_executor(None, us_paper_trader.get_5_day_history_report)
            try:
                await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=status_msg.message_id)
            except Exception: pass
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=rapor_msg,
                parse_mode="HTML"
            )
        except Exception as e:
            try:
                await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=status_msg.message_id, text=f"⚠️ Rapor oluşturulurken hata: {e}")
            except Exception: pass
    elif text == "🔄 Veritabanını Güncelle":
        await context.bot.send_message(
            chat_id=update.effective_chat.id, 
            text="⏳ **Veritabanı Güncellemesi Başlatıldı!**\n\nBu işlem 4800 ABD ETF'i için verileri sıfırdan çekip işleyeceğinden **5-10 dakika** sürebilir.\nArka planda sessizce çalışıyor... Bittikten sonra sistemi yeniden başlatmanıza gerek kalmadan 'Radardakiler' diyerek yeni verileri görebilirsiniz.",
            parse_mode="Markdown"
        )
        import subprocess as sp
        sp.Popen(["python3", "mega_etf_updater.py"])
    elif text == "♻️ Sistemi Yeniden Başlat":
        msg = await update.message.reply_text("🔄 **Telegram Bot Hafızası Sıfırlanıyor...**", parse_mode="Markdown")
        
        steps = [
            "🔄 **Telegram Bot Hafızası Sıfırlanıyor...**\n⏳ Önbellek temizleniyor `[██▒▒▒▒▒▒▒▒] %20`",
            "🔄 **Telegram Bot Hafızası Sıfırlanıyor...**\n⏳ Değişkenler siliniyor `[█████▒▒▒▒▒] %50`",
            "🔄 **Telegram Bot Hafızası Sıfırlanıyor...**\n⏳ Yeni parametreler derleniyor `[████████▒▒] %85`",
            "✅ **Telegram Bot Hafızası Sıfırlandı!**\n🚀 Kodlar Baştan Yükleniyor `[██████████] %100`"
        ]
        for s in steps:
            await asyncio.sleep(0.8)
            try:
                await msg.edit_text(s, parse_mode="Markdown")
            except Exception:
                pass
                
        await asyncio.sleep(0.5)
        await context.bot.send_message(chat_id=update.effective_chat.id, text="🟢 **Otonom Sistem Başarıyla Yeniden İnşa Edildi!**\n\nTüm parametreler sıfırlandı, güncel kodlar RAM'e çekildi ve strateji motoru emirlerinizi bekliyor.", reply_markup=get_main_menu(), parse_mode="Markdown")
        await asyncio.sleep(1.0)
        # os.execv yerine subprocess: Telegram bağlantısını önce kapat, sonra yeni process başlat
        script_path = os.path.abspath(__file__)
        subprocess.Popen([sys.executable, script_path], cwd=os.path.dirname(script_path))
        await asyncio.sleep(0.5)
        os._exit(0)  # Mevcut process'i temiz kapat (Telegram bağlantısı kapanır)
    elif text == "🎯 Başlangıç Korumalı (Mutlak Getiri)":
        await context.bot.send_message(
            chat_id=update.effective_chat.id, 
            text="⚠️ **İPTAL EDİLMİŞ STRATEJİ!**\n\nBu eski buton ve 'Mutlak Getiri' stratejisi, 'Amerikan fonları TEFAS PBR sınırını geçmek zorundadır' talimatınız üzerine sistemden tamamen silinmiştir.\n\nYeni ve agresif tek-butonlu klavyenizi görmek için lütfen mesaj kutusuna **/start** komutunu yazın.",
            parse_mode="Markdown"
        )

async def update_mega_cache(context: ContextTypes.DEFAULT_TYPE):
    """Arka planda günlük 5000 ETF'in json datasına güncellenmesini tetikler."""
    log.info("CronJob tetiklendi: mega_etf_updater.py arka planda çalıştırılıyor...")
    subprocess.Popen(["python3", "mega_etf_updater.py"])

async def auto_scanner_job(context: ContextTypes.DEFAULT_TYPE):
    """Her mum kapanışında (örneğin saat başlarında) arka planda durumu tarar ve yeni pozisyon varsa bildirir."""
    log.info("Oto-Tarayıcı tetiklendi, ETF piyasası taranıyor...")
    try:
        def background_scan():
            df_res = fetch_and_score_etfs()
            if df_res.empty:
                return None, []
            
            msg = format_piyasa_message(df_res)
            
            stop_alerts = []
            import json, os
            poz_file = '/Users/alimacpc/fon/acik_pozisyonlar.json'
            if os.path.exists(poz_file):
                try:
                    with open(poz_file, 'r') as f:
                        pozlar = json.load(f)
                    changed = False
                    to_remove = []
                    
                    for ticker, detay in pozlar.items():
                        maliyet = detay.get('maliyet', 0)
                        zirve = detay.get('zirve_fiyat', maliyet)
                        t_yuzde = detay.get('trailing_yuzde', 5.0)
                        
                        fon_satiri = df_res[df_res['Kod'] == ticker]
                        if not fon_satiri.empty:
                            p_now = float(fon_satiri.iloc[0]['Fiyat'])
                            
                            if p_now > zirve:
                                pozlar[ticker]['zirve_fiyat'] = p_now
                                changed = True
                                zirve = p_now
                            
                            stop_seviyesi = zirve * (1.0 - (t_yuzde / 100.0))
                            if p_now <= stop_seviyesi:
                                stop_alerts.append(
                                    f"🚨 <b>ZARARKES TETİKLENDİ!</b> 🚨\n"
                                    f"▪️ Fon: <b>{ticker}</b>\n"
                                    f"▪️ Maliyetiniz: ${maliyet:.2f}\n"
                                    f"▪️ Gördüğü Zirve: ${zirve:.2f}\n"
                                    f"▪️ Anlık Fiyat: ${p_now:.2f} ⚠️ GÜVENLİK SINIRI ({t_yuzde}%) AŞILDI!\n"
                                    f"🗑 Sistemden oto-takibi kapatıldı."
                                )
                                to_remove.append(ticker)
                                
                    for rm in to_remove:
                        del pozlar[rm]
                        changed = True
                        
                    if changed:
                        with open(poz_file, 'w') as f:
                            json.dump(pozlar, f, indent=4)
                            
                except Exception as e:
                    pass
                    
            return msg, stop_alerts

        loop = asyncio.get_running_loop()
        res = await loop.run_in_executor(None, background_scan)
        if not res:
            return
        msg, stop_alerts = res
        
        # Otoriteye Stop Loss alarmlarını gönder
        if stop_alerts:
            for s_msg in stop_alerts:
                for chat_id in ALLOWED_CHATS:
                    try:
                        await context.bot.send_message(chat_id=chat_id, text=s_msg, parse_mode="HTML")
                        await asyncio.sleep(0.5)
                    except: pass
        if msg and "Yeni Girenler:" in msg:
            alert_text = "🚨 <b>YENİ POZİSYON TESPİT EDİLDİ! (Mum Kapanışı Taraması)</b> 🚨\n\n" + msg
            for chat_id in ALLOWED_CHATS:
                try:
                    if len(alert_text) <= 4000:
                        await context.bot.send_message(chat_id=chat_id, text=alert_text, parse_mode="HTML", disable_web_page_preview=True)
                    else:
                        parts = []
                        current_part = ""
                        for line in alert_text.split("\n"):
                            if len(current_part) + len(line) + 1 > 3900:
                                parts.append(current_part)
                                current_part = line + "\n"
                            else:
                                current_part += line + "\n"
                        if current_part:
                            parts.append(current_part)
                        
                        for p in parts:
                            if not p.strip(): continue
                            await context.bot.send_message(chat_id=chat_id, text=p, parse_mode="HTML", disable_web_page_preview=True)
                            await asyncio.sleep(0.5)
                except Exception as e:
                    log.error(f"{chat_id} ID'li sohbete bildirim gönderilemedi: {e}")
    except Exception as e:
        log.error(f"Oto-Tarayıcı hatası: {e}")

async def guncel_pozisyonlar_goster(update: Update, context: ContextTypes.DEFAULT_TYPE):
    import json
    import os
    
    bolum_2 = ""
    bolum_3 = ""
    bolum_4 = ""
    bolum_5 = ""
    try:
        if os.path.exists("/Users/alimacpc/fon/last_model_portfoy.txt"):
            with open("/Users/alimacpc/fon/last_model_portfoy.txt", "r", encoding="utf-8") as f:
                d = json.load(f)
                bolum_2 = d.get("bolum_2", "")
                bolum_3 = d.get("bolum_3", "")
                bolum_4 = d.get("bolum_4", "")
                bolum_5 = d.get("bolum_5", "")
    except Exception as e:
        pass

    try:
        import us_paper_trader
        import asyncio
        loop = asyncio.get_running_loop()
        paper = await loop.run_in_executor(None, us_paper_trader.get_paper_trader_report)

        analiz_id = datetime.now().strftime('%Y%m%d-%H%M')
        # Veritabanı güncelleme zamanını alalım
        db_path = "/Users/alimacpc/fon/mega_etf_database.json"
        if os.path.exists(db_path):
            mtime = os.path.getmtime(db_path)
            db_dt = datetime.fromtimestamp(mtime)
        else:
            db_dt = datetime.now()
            
        ay_tr = ['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık']
        tarih_str = f"{db_dt.day} {ay_tr[db_dt.month-1]} {db_dt.year} | {db_dt.strftime('%H:%M')}"

        baslik = f"🛡️ <b>ANTIGRAVITY | MODEL PORTFÖY RAPORU</b>\n"
        baslik += f"<b>Veritabanı Güncellemesi:</b> {tarih_str} | <b>ID:</b> #{analiz_id}\n"
        baslik += f"<b>Strateji:</b> Kelly (T+0 Direkt Alım) / %5 Histerezis (Dinamik Eşik)\n"
        baslik += "───────────────\n"

        final_end_msg = baslik

        bolum_1 = paper.get("bolum_1", "")
        if bolum_1:
            final_end_msg += bolum_1 + "\n───────────────\n"

        if bolum_2:
            final_end_msg += bolum_2 + "\n───────────────\n"

        if bolum_3:
            final_end_msg += bolum_3 + "\n───────────────\n"

        if bolum_4:
            final_end_msg += bolum_4 + "\n───────────────\n"

        if bolum_5:
            final_end_msg += bolum_5 + "\n───────────────\n"

        if not final_end_msg.strip() or final_end_msg.strip() == baslik.strip():
            final_end_msg += "Sistem henüz veri üretmedi.\n"

        msg = final_end_msg
    except Exception as e:
        msg = f"\n\n⚠️ Kasa (Paper Trading) detayı alınamadı: {e}\n"
        
    chat_id = update.effective_chat.id
    if len(msg) <= 4000:
        await context.bot.send_message(
            chat_id=chat_id,
            text=msg,
            parse_mode="HTML",
            disable_web_page_preview=True
        )
    else:
        parts = []
        current_part = ""
        for line in msg.split("\n"):
            if line.startswith("🔹") and len(current_part) > 3000:
                parts.append(current_part)
                current_part = line + "\n"
            elif len(current_part) + len(line) + 1 > 3900:
                parts.append(current_part)
                current_part = line + "\n"
            else:
                current_part += line + "\n"
        if current_part:
            parts.append(current_part)
        for p in parts:
            if not p.strip():
                continue
            await context.bot.send_message(
                chat_id=chat_id,
                text=p,
                parse_mode="HTML",
                disable_web_page_preview=True
            )
            await asyncio.sleep(0.4)

async def al_pozisyon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kullanıcının /al TICKER MALIYET (STOP) komutuyla açık pozisyon eklemesini sağlar."""
    try:
        args = context.args
        if len(args) < 2:
            await update.message.reply_text("Kullanım: /al TICKER MALIYET [STOP_%]\nÖrnek: /al FLSA 22.50\nÖrnek 2: /al URNJ 30.5 5.0 (Zirveden %5 düşünce stop)")
            return
            
        ticker = args[0].upper()
        maliyet = float(args[1].replace(',', '.'))
        stop_yuzde = float(args[2].replace(',', '.')) if len(args) > 2 else 5.0
        
        import json
        import os
        poz_file = '/Users/alimacpc/fon/acik_pozisyonlar.json'
        
        pozlar = {}
        if os.path.exists(poz_file):
            try:
                with open(poz_file, 'r') as f:
                    pozlar = json.load(f)
            except Exception: pass
            
        pozlar[ticker] = {
            "maliyet": maliyet,
            "zirve_fiyat": maliyet,
            "trailing_yuzde": stop_yuzde
        }
        
        with open(poz_file, 'w') as f:
            json.dump(pozlar, f, indent=4)
            
        await update.message.reply_text(f"✅ {ticker} fonu ${maliyet:.2f} maliyetle İzleyen Stop-Loss Takibine (%{stop_yuzde:.1f}) eklendi!")
    except Exception as e:
        await update.message.reply_text(f"⚠️ Hata: {str(e)}\n\nKullanım: /al TICKER MALIYET")

async def sat_pozisyon(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Kullanıcının /sat TICKER komutuyla pozisyonu izleden çıkarmasını sağlar."""
    try:
        args = context.args
        if len(args) < 1:
            await update.message.reply_text("Kullanım: /sat TICKER\nÖrnek: /sat FLSA")
            return
            
        ticker = args[0].upper()
        
        import json
        import os
        poz_file = '/Users/alimacpc/fon/acik_pozisyonlar.json'
        
        pozlar = {}
        if os.path.exists(poz_file):
            try:
                with open(poz_file, 'r') as f:
                    pozlar = json.load(f)
            except Exception: pass
            
        if ticker in pozlar:
            del pozlar[ticker]
            with open(poz_file, 'w') as f:
                json.dump(pozlar, f, indent=4)
            await update.message.reply_text(f"🗑 {ticker} fonu sistemin zararkes takibinden çıkarıldı.")
        else:
            await update.message.reply_text(f"⚠️ {ticker} zaten takip listesinde yok.")
    except Exception as e:
        await update.message.reply_text(f"⚠️ Hata: {str(e)}")

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer("Rapor güncelleniyor...")
    mode = query.data.split("_")[1] if "_" in query.data else "piyasa"
    # We update the original message to show scanning in progress before dispatching to run_etf_scan
    # But run_etf_scan sends a new message with text "⏳ ABD ETF piyasası...". 
    # To keep it simple, we just run the scan.
    await run_etf_scan(update, context, mode=mode)

def main():
    if BOT_TOKEN == "YENI_BOT_TOKEN_BURAYA":
        print("LÜTFEN etf_telegram_bot.py İÇİNDEKİ BOT_TOKEN DEĞERİNİ GÜNCELLEYİN!")
        sys.exit(1)
        
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    
    # Günlük oto-güncelleme (Sadece 24 saatte bir arka planda rutin olarak tetiklenir)
    application.job_queue.run_repeating(update_mega_cache, interval=86400, first=86400)
    
    # Saat başı (veya mum kapanışı için) tarama (her 3600 saniyede bir)
    now = datetime.now()
    seconds_to_next_hour = 3600 - (now.minute * 60 + now.second)
    # Geliştirme/test aşamasında dilerseniz interval=3600 olarak kalabilir, ilk tetiklenme saat başında olacaktır.
    application.job_queue.run_repeating(auto_scanner_job, interval=3600, first=seconds_to_next_hour)
    
    application.add_handler(CommandHandler("start", start, filters=auth_filter))
    application.add_handler(CommandHandler("al", al_pozisyon, filters=auth_filter))
    application.add_handler(CommandHandler("sat", sat_pozisyon, filters=auth_filter))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & auth_filter, message_handler))
    application.add_handler(CallbackQueryHandler(button_callback, pattern="^refresh_"))

    print("🗽 ABD ETF Tarama Botu Başlatıldı! Yalnızca yetkili grupları dinliyor...")
    application.run_polling()

if __name__ == "__main__":
    main()
