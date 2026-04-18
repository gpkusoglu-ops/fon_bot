import asyncio
from telegram import Bot

async def main():
    bot = Bot("8776753090:AAEBPjh-fmJjoPBgErlo6LUb5utoXtzDsaw")
    try:
        with open("/Users/alimacpc/fon/son_piyasa_raporu.txt", "w") as f:
            f.write("test rapor")
        with open("/Users/alimacpc/fon/son_piyasa_raporu.txt", "rb") as f:
            await bot.send_document(chat_id=953899902, document=f, filename="test.txt")
        print("OK")
    except Exception as e:
        print("ERROR:", str(e))

asyncio.run(main())
