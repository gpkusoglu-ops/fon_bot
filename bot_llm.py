import os
import logging
import asyncio
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
log = logging.getLogger(__name__)

BOT_TOKEN = "8714147748:AAFeFgmfLQLJNoDO7e12U3NlhWSE7VktwsI" # LLMModelPortfoyBot
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "-5110099919")
ALLOWED_CHATS = [-1003822975626, 1255767228, -5110099919, 953899902]

async def llm_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id if update.effective_chat else int(CHAT_ID)
    if chat_id not in ALLOWED_CHATS:
        log.warning(f"Unauthorized access attempt from chat_id: {chat_id}")
        return
        
    log.info(f"Received /llm command from authorized chat: {chat_id}")
    
    await context.bot.send_message(
        chat_id=chat_id, 
        text="🤖 LLM Karar Motoru manuel olarak tetiklendi. Hazır veriler üzerinden portföy ağırlıkları hesaplanıyor..."
    )
    
    import subprocess
    subprocess.Popen(["python3", "cuzdan_bot/portfolio_manager.py"], cwd=os.path.dirname(os.path.abspath(__file__)))
    log.info("Started LLM portfolio_manager.py subprocess")

async def set_keyboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Brings up the persistent keyboard."""
    keyboard = [
        ["🤖 LLM Portföy Kararı"]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, is_persistent=True)
    await update.message.reply_text("LLM Model Portföy Paneline Hoşgeldiniz.", reply_markup=reply_markup)

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Routes button clicks to commands."""
    text = update.message.text
    if text == "🤖 LLM Portföy Kararı":
        await llm_command(update, context)

if __name__ == "__main__":
    log.info("Starting LLMModelPortfoyBot listener for /llm...")
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", set_keyboard))
    app.add_handler(CommandHandler("llm", llm_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    
    app.run_polling()
