import asyncio
from telegram.ext import ApplicationBuilder
from etf_scanner_bot import fetch_and_score_etfs, format_piyasa_message

def split_message(text, chunk_size=4000):
    paragraphs = text.split('\n')
    chunks = []
    current_chunk = ""
    for p in paragraphs:
        if len(current_chunk) + len(p) + 1 > chunk_size:
            chunks.append(current_chunk)
            current_chunk = p + "\n"
        else:
            current_chunk += p + "\n"
    if current_chunk:
        chunks.append(current_chunk)
    return chunks

async def main():
    bot = ApplicationBuilder().token("8776753090:AAEBPjh-fmJjoPBgErlo6LUb5utoXtzDsaw").build().bot
    print("Veritabanı okunuyor...")
    df_res = fetch_and_score_etfs()
    print("Mesaj oluşturuluyor...")
    msg = format_piyasa_message(df_res)
    chat_id = 953899902
    print(f"Telegram'a gönderiliyor... (ID: {chat_id})")
    for chunk in split_message(msg):
        await bot.send_message(chat_id=chat_id, text=chunk, parse_mode='HTML', disable_web_page_preview=True)
        await asyncio.sleep(0.5)
    print("Gönderildi!")

if __name__ == "__main__":
    asyncio.run(main())
