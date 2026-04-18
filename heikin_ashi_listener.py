import logging
import os
import subprocess
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CallbackQueryHandler

# Yapılandırma
BOT_TOKEN = "8646677775:AAH8a8HDtN7zck6cumNdRILCf3lE6Roei20"

# Loglama Ayarları
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler("heikin_ashi_listener.log"),
        logging.StreamHandler()
    ]
)
log = logging.getLogger(__name__)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    
    try:
        log.info(f"Button clicked on AliHeikinAshiBot: {query.data}")
        if query.data == 'refresh_heikin':
            await query.answer(text="Motor tetiklendi, piyasa verileri çekiliyor... (30sn sürebilir)", show_alert=False)
            
            if update.effective_chat:
                sent_msg = await context.bot.send_message(
                    chat_id=update.effective_chat.id, 
                    text="⏳ <b>Heikin Ashi Motoru</b> tetiklendi. Seçimleriniz güncelleniyor...",
                    parse_mode="HTML"
                )
                try:
                    with open(os.path.join(os.path.dirname(__file__), "temp_heikin_msg_id.txt"), "w") as f:
                        f.write(f"{update.effective_chat.id},{sent_msg.message_id}")
                except Exception as e:
                    log.error(f"Mesaj ID kaydedilemedi: {e}")
            
            # Arkaplanda bash scriptini çalıştır tam bağımsız olarak (detach)
            script_dir = os.path.dirname(__file__)
            
            # Detached execution so the listener doesn't kill it or block
            subprocess.Popen(
                ["nohup", "/bin/bash", "./heikin_ashi_run.sh"],
                cwd=script_dir,
                stdout=open('heikin_ashi_listener_run.log', 'a'),
                stderr=subprocess.STDOUT,
                preexec_fn=os.setpgrp
            )
            log.info("heikin_ashi_run.sh arka planda bağımsız (detached) tetiklendi.")
        else:
            await query.answer()
            
    except Exception as e:
        log.error(f"Callback işlenirken hata oluştu: {e}", exc_info=True)
        try:
            if update.effective_chat:
                await context.bot.send_message(
                    chat_id=update.effective_chat.id, 
                    text=f"⚠️ İşlem sırasında bir hata oluştu: {e}"
                )
        except:
            pass

if __name__ == "__main__":
    log.info("Heikin Ashi Listener (AliHeikinAshiBot) başlatılıyor...")
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    
    application.add_handler(CallbackQueryHandler(button_handler))
    
    application.run_polling()
