import os
import logging
import asyncio
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters, CallbackQueryHandler

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
log = logging.getLogger(__name__)

BOT_TOKEN = "8646677775:AAH8a8HDtN7zck6cumNdRILCf3lE6Roei20" # AliHeikinAshiBot
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "-5133329939")
ALLOWED_CHATS = [-1003822975626, 1255767228, -5110099919, 953899902, -5133329939]

async def heikin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id if update.effective_chat else int(CHAT_ID)
    if chat_id not in ALLOWED_CHATS:
        log.warning(f"Unauthorized access attempt from chat_id: {chat_id}")
        return
        
    log.info(f"Received /heikin command from authorized chat: {chat_id}")
    
    sent_msg = await context.bot.send_message(
        chat_id=chat_id, 
        text="⏳ *Heikin Ashi Makro Motoru tetiklendi.* Piyasa verileri çekiliyor... (Lütfen bekleyiniz)",
        parse_mode="Markdown"
    )
    
    try:
        with open(os.path.join(os.path.dirname(__file__), "temp_heikin_msg_id.txt"), "w") as f:
            f.write(f"{chat_id},{sent_msg.message_id}")
    except Exception as e:
        log.error(f"Failed to save temp msg id: {e}")
        
    import subprocess
    env = os.environ.copy()
    env["HEIKIN_ASHI_CHAT_ID"] = str(chat_id)
    # The bash script posts the result natively using this same bot token
    subprocess.Popen(["./heikin_ashi_run.sh"], env=env, cwd=os.path.dirname(os.path.abspath(__file__)))
    log.info("Started heikin_ashi_run.sh subprocess")
    
    # Start dynamic update task
    context.application.create_task(
        update_status_message(context, chat_id, sent_msg.message_id)
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        log.info(f"Button clicked on AliHeikinAshiBot: {query.data}")
        if query.data == 'refresh_heikin':
            await query.answer(text="Motor tetiklendi, piyasa verileri çekiliyor... (30sn sürebilir)", show_alert=False)
            
            chat_id = update.effective_chat.id if update.effective_chat else int(CHAT_ID)
            sent_msg = await context.bot.send_message(
                chat_id=chat_id, 
                text="⏳ <b>Heikin Ashi Motoru</b> tetiklendi. Seçimleriniz güncelleniyor...",
                parse_mode="HTML"
            )
            try:
                with open(os.path.join(os.path.dirname(__file__), "temp_heikin_msg_id.txt"), "w") as f:
                    f.write(f"{chat_id},{sent_msg.message_id}")
            except Exception as e:
                log.error(f"Mesaj ID kaydedilemedi: {e}")
            
            import subprocess
            script_dir = os.path.dirname(__file__)
            subprocess.Popen(
                ["nohup", "/bin/bash", "./heikin_ashi_run.sh"],
                cwd=script_dir,
                stdout=open('heikin_ashi_listener_run.log', 'a'),
                stderr=subprocess.STDOUT,
                preexec_fn=os.setpgrp
            )
            log.info("heikin_ashi_run.sh arka planda bağımsız (detached) tetiklendi.")
            
            # Start dynamic update task
            context.application.create_task(
                update_status_message(context, chat_id, sent_msg.message_id)
            )
            
        elif query.data == 'refresh_fintables':
            await query.answer(text="Fintables Veritabanı tetiklendi...", show_alert=False)
            
            chat_id = update.effective_chat.id if update.effective_chat else int(CHAT_ID)
            sent_msg = await context.bot.send_message(
                chat_id=chat_id, 
                text="⏳ <b>Fintables Veri Çekimi Başladı...</b>\nGüncel fon verileri indiriliyor, bu işlem 1-3 dakika sürebilir. Tamamlandıktan sonra Heikin Ashi Analizi butonuna basarak yeni verilerle rapor alabilirsiniz.",
                parse_mode="HTML"
            )
            
            context.application.create_task(
                run_fintables_and_notify(context, chat_id, sent_msg.message_id)
            )
            log.info("run_fintables_and_notify asyncio task olarak başlatıldı (refresh_fintables).")
            
        elif query.data == 'refresh_warrants':
            await query.answer(text="Varant Bot tetiklendi, Fintables verileri çekiliyor...", show_alert=False)
            
            chat_id = update.effective_chat.id if update.effective_chat else int(CHAT_ID)
            sent_msg = await context.bot.send_message(
                chat_id=chat_id, 
                text="⏳ <b>Varant Bot Yenileniyor...</b>\nFintables'tan güncel fiyatlar çekiliyor, lütfen bekleyiniz.",
                parse_mode="HTML"
            )
            
            # Arka planda varant botunu calistir
            import subprocess
            script_dir = os.path.dirname(__file__)
            subprocess.Popen(
                ["nohup", "python3", "scripts/varant_bot.py"],
                cwd=script_dir,
                stdout=open('varant_run.log', 'a'),
                stderr=subprocess.STDOUT,
                preexec_fn=os.setpgrp
            )
            log.info("varant_bot.py arka planda tetiklendi (refresh_warrants).")
            
        else:
            await query.answer()
    except Exception as e:
        log.error(f"Callback işlenirken hata oluştu: {e}")

async def run_fintables_and_notify(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int):
    """
    Arka planda run_fintables.py çalıştırır ve bittiğinde Telegram mesajını günceller.
    """
    import asyncio
    import subprocess
    script_dir = os.path.dirname(__file__)
    
    try:
        process = await asyncio.create_subprocess_exec(
            "python3", "run_fintables.py", "--fintables",
            cwd=script_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT
        )
        
        log_path = os.path.join(script_dir, 'fintables_fetch.log')
        with open(log_path, 'a') as log_file:
            while True:
                line = await process.stdout.readline()
                if not line:
                    break
                
                try:
                    decoded_line = line.decode('utf-8').strip()
                    log_file.write(decoded_line + '\n')
                    log_file.flush()
                    
                    if decoded_line.startswith("PROGRESS:"):
                        parts = decoded_line.split(":", 2)
                        if len(parts) >= 3:
                            percent = parts[1]
                            msg = parts[2]
                            try:
                                await context.bot.edit_message_text(
                                    chat_id=chat_id,
                                    message_id=message_id,
                                    text=f"⏳ <b>Fintables Veri Çekimi... (%{percent})</b>\n<i>{msg}</i>",
                                    parse_mode="HTML"
                                )
                            except Exception as e:
                                if "Message is not modified" not in str(e):
                                    log.error(f"Telegram edit hatası: {e}")
                except Exception as inner_e:
                    log.error(f"Satır okuma hatası: {inner_e}")
                    
        await process.wait()
        
        if process.returncode == 0:
            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text="✅ <b>Veri Çekimi Tamamlandı!</b>\nFintables verileri güncellendi. İstediğiniz zaman yeni bir '📊 Heikin Ashi Analizi' alabilirsiniz.",
                parse_mode="HTML"
            )
        else:
            await context.bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=f"❌ <b>Veri Çekimi Tamamlanamadı!</b>\nHata oluştu (Kod: {process.returncode}). Log dosyasına bakınız.",
                parse_mode="HTML"
            )
    except Exception as e:
        log.error(f"run_fintables_and_notify hatası: {e}")

async def update_status_message(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int):
    """
    Sürekli olarak temp_heikin_status.txt dosyasını okuyup Telegram mesajını günceller.
    """
    status_file = os.path.join(os.path.dirname(__file__), "temp_heikin_status.txt")
    last_status = ""
    
    # Maksimum 10 dakika boyunca takip et (sonsuz döngüye girmemesi için)
    for _ in range(300):
        await asyncio.sleep(2)
        try:
            if os.path.exists(status_file):
                with open(status_file, "r") as f:
                    current_status = f.read().strip()
                
                # Eğer "İşlem Tamamlandı" veya farklı bir bitiş keyword'ü görürse bitir
                if current_status and current_status != last_status:
                    await context.bot.edit_message_text(
                        chat_id=chat_id,
                        message_id=message_id,
                        text=f"<b>Heikin Ashi Analizi</b>\n{current_status}",
                        parse_mode="HTML"
                    )
                    last_status = current_status
                    
                    if "Seçimler yapıldı" in current_status or "Tamamlandı" in current_status:
                        break
        except Exception as e:
            log.error(f"Mesaj güncellenemedi: {e}")
            pass
async def set_keyboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Brings up the persistent keyboard."""
    from telegram import ReplyKeyboardMarkup
    keyboard = [
        ["📊 Heikin Ashi Analizi"],
        ["🔄 Sadece Bu Botu Yeniden Başlat"]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, is_persistent=True)
    await update.message.reply_text("Makro Heikin Ashi Paneline Hoşgeldiniz.", reply_markup=reply_markup)


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Routes button clicks to commands."""
    text = update.message.text
    if text == "📊 Heikin Ashi Analizi" or text == "🕯️ Heikin Ashi Analizi":
        await heikin_command(update, context)
    elif text == "🔄 Veriyi Güncelle":
        chat_id = update.effective_chat.id if update.effective_chat else int(CHAT_ID)
        sent_msg = await context.bot.send_message(
            chat_id=chat_id, 
            text="⏳ <b>Fintables Veri Çekimi Başladı...</b>\nGüncel fon verileri indiriliyor, bu işlem 1-3 dakika sürebilir. Tamamlandıktan sonra Heikin Ashi Analizi butonuna basarak yeni verilerle rapor alabilirsiniz.",
            parse_mode="HTML"
        )
        context.application.create_task(
            run_fintables_and_notify(context, chat_id, sent_msg.message_id)
        )
        log.info("run_fintables_and_notify asyncio task olarak başlatıldı (reply_keyboard).")
    elif text == "📊 Varant Analizi":
        chat_id = update.effective_chat.id if update.effective_chat else int(CHAT_ID)
        sent_msg = await context.bot.send_message(
            chat_id=chat_id, 
            text="⏳ <b>Varant Bot Yenileniyor...</b>\nFintables'tan güncel fiyatlar çekiliyor, lütfen bekleyiniz.",
            parse_mode="HTML"
        )
        import subprocess
        script_dir = os.path.dirname(__file__)
        subprocess.Popen(
            ["nohup", "python3", "scripts/varant_bot.py"],
            cwd=script_dir,
            stdout=open(os.path.join(script_dir, 'varant_run.log'), 'a'),
            stderr=subprocess.STDOUT,
            preexec_fn=os.setpgrp
        )
        log.info("varant_bot.py arka planda tetiklendi (reply_keyboard).")
    elif text == "🔄 Sadece Bu Botu Yeniden Başlat":
        # Yalnızca Ali (Admin) ID'leri için
        if update.effective_user.id in [1255767228, 953899902]:
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text="🔄 <b>Heikin Ashi Botu Yeniden Başlatılıyor!</b>\nSadece bu modül kapatılıp 2 saniye içinde hafızası temizlenmiş olarak tekrar açılacaktır...",
                parse_mode="HTML"
            )
            import subprocess
            script_dir = os.path.dirname(__file__)
            subprocess.Popen(
                ["bash", "-c", "sleep 2 && pkill -f 'bot_heikin.py' && nohup python3 bot_heikin.py > bot_heikin.out 2>&1 &"],
                cwd=script_dir,
                preexec_fn=os.setpgrp
            )
            log.info("Sadece bu bot (bot_heikin.py) baştan başlatıldı!")
        else:
            await context.bot.send_message(
                chat_id=update.effective_chat.id, 
                text="⚠️ Yetkisiz erişim denemesi: Yalnızca yöneticiler motorları yeniden başlatabilir."
            )

if __name__ == "__main__":
    log.info("Starting AliHeikinAshiBot listener for /heikin...")
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", set_keyboard))
    app.add_handler(CommandHandler("heikin", heikin_command))
    app.add_handler(CommandHandler("guncelle", heikin_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    app.add_handler(CallbackQueryHandler(button_handler))
    
    app.run_polling()
