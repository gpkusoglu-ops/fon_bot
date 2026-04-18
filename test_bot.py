import asyncio
from telegram_llm_bot import send_latest_analysis

class MockContext:
    class Bot:
        async def send_message(self, chat_id, text, parse_mode):
            print(f"--- MOCK TELEGRAM MESSAGE ---")
            print(text)
    bot = Bot()

async def main():
    ctx = MockContext()
    await send_latest_analysis(ctx, chat_id="12345", is_stale=False)

if __name__ == "__main__":
    asyncio.run(main())
