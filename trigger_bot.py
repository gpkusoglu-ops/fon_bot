import sys
import asyncio
from telegram.ext import Application
import telegram_bot

async def main():
    bot_token = telegram_bot.BOT_TOKEN
    chat_id = -1003805144093
    app = Application.builder().token(bot_token).build()
    
    class DummyContext:
        def __init__(self, bot):
            self.bot = bot

    context = DummyContext(app.bot)
    
    print("Triggering analysis report to chat:", chat_id)
    await telegram_bot.send_latest_analysis(context, chat_id, is_stale=False)
    print("Sent successfully.")

if __name__ == "__main__":
    asyncio.run(main())
