import os
import logging
import asyncio
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

# We import the heavy lifting functions from telegram_llm_bot to avoid code duplication
from telegram_llm_bot import run_analysis_task, send_latest_analysis

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
log = logging.getLogger(__name__)
BOT_TOKEN = "8735391611:AAEb5enKfbC5Atz9aS4ueu66pUdzYBvUYgg" # AliFonTaramaBot
CHAT_ID = int(os.getenv("TELEGRAM_CHAT_ID", "-5134406240"))
ALLOWED_CHATS = [-1003822975626, 1255767228, -5110099919, 953899902, -5134406240]

async def tefas_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id if update.effective_chat else CHAT_ID
        
    log.info(f"Received /tefas or /fintables command from chat: {chat_id}")
    
    await context.bot.send_message(
        chat_id=chat_id, 
        text="🔄 Fintables'tan güncel veriler çekilip analiz ediliyor... (1-2 dakika sürebilir)"
    )
    
    try:
        # Run the heavy lifting imported from the main logic script
        await run_analysis_task(context, chat_id=chat_id)
    except Exception as e:
        log.error(f"Error during Fintables logic: {e}")
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"❌ Analiz sırasında bir hata oluştu: {str(e)}"
        )

async def set_keyboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Brings up the persistent keyboard."""
    keyboard = [
        ["📊 Fon Analiz (Tefas & Fintables)"]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, is_persistent=True)
    await update.message.reply_text("Fon Analiz Tarama Paneline Hoşgeldiniz.", reply_markup=reply_markup)

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Routes button clicks to commands."""
    text = update.message.text
    log.info(f"Received text message: {text} from chat_id: {update.effective_chat.id}")
    if text == "📊 Fon Analiz (Tefas & Fintables)":
        await tefas_command(update, context)
    else:
        # Fallback to single fund search if it is a 3-letter code
        import tekli_fon_bot
        await tekli_fon_bot.handle_message(update, context)
        
async def debug_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    log.info(f"Received unknown command: {update.message.text} from chat_id: {update.effective_chat.id}")

if __name__ == "__main__":
    log.info("Starting AliFonTaramaBot listener for /tefas, /fintables and single fund searches...")
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", set_keyboard))
    app.add_handler(CommandHandler("tefas", tefas_command))
    app.add_handler(CommandHandler("fintables", tefas_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    app.add_handler(MessageHandler(filters.COMMAND, debug_command)) # Catch anything else
    
    app.run_polling()
