import asyncio
from telegram import Bot
import us_paper_trader
import os

async def main():
    bot = Bot("8776753090:AAEBPjh-fmJjoPBgErlo6LUb5utoXtzDsaw")
    chat_id = 953899902
    
    try:
        await bot.send_message(chat_id=chat_id, text="🚀 (Sistemden Tetiklendi) Kasa ve konum verileri güncelleniyor...")
        paper = us_paper_trader.get_paper_trader_report()
        msg = "💵 **Operasyonel Güncel Kasa (Paper Trader)**\n\n"
        msg += paper.get("kasa_blogu", "")
        await bot.send_message(chat_id=chat_id, text=msg, parse_mode="HTML")
        
        await bot.send_message(chat_id=chat_id, text="🚀 (Sistemden Tetiklendi) 5 Günlük Performans Analizi Derleniyor...")
        report_5 = us_paper_trader.get_5_day_history_report()
        await bot.send_message(chat_id=chat_id, text=report_5, parse_mode="HTML")
        
        chart_path = us_paper_trader.generate_equity_curve_image()
        if chart_path and os.path.exists(chart_path):
            with open(chart_path, "rb") as f:
                await bot.send_photo(chat_id=chat_id, photo=f, caption="📈 Antigravity Equity Curve")
                
        print("✅ Reports sent successfully to Telegram")
    except Exception as e:
        print("❌ Error:", e)

asyncio.run(main())
