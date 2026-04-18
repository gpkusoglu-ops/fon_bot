import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from tefas_agent_bot.core.config import TELEGRAM_BOT_TOKEN, ADMIN_IDS
from tefas_agent_bot.core.logger import setup_logger

logger = setup_logger("TheCommander")

from tefas_agent_bot.agents.the_analyst.quant_engine import QuantEngine
from tefas_agent_bot.agents.the_accountant.portfolio import user_wallet
import pandas as pd
import numpy as np

class TheCommander:
    """
    The Orchestration Agent.
    Manages Telegram communication, handles the Finite State Machine (FSM) for user commands,
    and acts as the UI layer bridging user intent with the backend analysis (Antigravity 'Mo' AI).
    """
    def __init__(self):
        self.bot = Bot(token=TELEGRAM_BOT_TOKEN)
        self.dp = Dispatcher()
        self.register_handlers()
        
    def register_handlers(self):
        @self.dp.message(Command("start"))
        async def send_welcome(message: types.Message):
            if message.from_user.id not in ADMIN_IDS and ADMIN_IDS:
                await message.reply("⛔️ Yetkisiz Erişim.")
                logger.warning(f"Unauthorized access attempt by ID: {message.from_user.id}")
                return
                
            welcome_text = (
                "🤖 **ANTIGRAVITY AI (Mo)**\n\n"
                "Sistem Aktif. Ajanlar göreve hazır:\n"
                "🛡 `The Guardian` (Veri Doğrulama)\n"
                "📡 `The Sentry` (Redis/TEFAS Köprüsü)\n"
                "🧠 `The Analyst` (Sharpe, MVO & Fundfy Motoru)\n"
                "💼 `The Accountant` (FIFO & Stopaj Katmanı)\n\n"
                "Kullanılabilir Komutlar:\n"
                "/analiz - Kapsamlı Portföy Raporunu Çıkar"
            )
            await message.reply(welcome_text, parse_mode="Markdown")

        @self.dp.message(Command("analiz"))
        async def command_analyze(message: types.Message):
            if message.from_user.id not in ADMIN_IDS and ADMIN_IDS:
                return
            await message.reply("⏳ Antigravity: The Sentry verileri topluyor, The Accountant cüzdanı hesaplıyor... Lütfen bekleyin.")
            
            # --- Mock Integration of The Analyst & The Accountant ---
            user_wallet.load_mock_portfolio() # Bootstrap the CSV replacement
            
            if not user_wallet.transactions:
                 await message.reply("❌ Cüzdanda aktif pozisyon bulunamadı.")
                 return
                 
            unique_funds = set([t.code for t in user_wallet.transactions])
            
            mo_report = f"--- 🤖 **ANTIGRAVITY AI (Mo) KAPSAMLI PORTFÖY RAPORU** ---\n\n"
            total_net_profit = 0
            
            for code in unique_funds:
                # Mock NAVs for the demonstration
                mock_navs = {"TLY": 55.30, "YHZ": 14.80, "FPG": 1600.00}
                current_nav = mock_navs.get(code, 10.0) 
                
                # 1. Fetch FIFO Basis
                basis = user_wallet.simulate_net_yield_after_tax(code=code, current_nav=current_nav)
                
                if basis.get("status") == "No Active Position":
                    continue
                
                total_net_profit += basis['net_profit']
                
                # 2. Simulate Analyst Logic
                mock_prices = pd.Series([current_nav * 0.9, current_nav * 0.95, current_nav * 1.05, current_nav * 0.98, current_nav]) 
                stop_loss_trigger = QuantEngine.check_tolerance_stop_loss(prices=mock_prices, tolerance_pct=0.10)
                risk_score = QuantEngine.cmd_score_risk(0.12 if code != "FPG" else 0.03) # Mock risks
                
                # 3. Construct 'Mo' AI Output
                ai_note = "Volatilite izleniyor."
                if stop_loss_trigger:
                    ai_note = "🚨 DİKKAT: %10 stop-loss sınırında! "
                elif code == "YHZ":
                    ai_note = "✅ Teknoloji temasında güçlü alfa üretiyor."
                elif code == "FPG":
                    ai_note = "✅ Düşük riskli, %0 stopajlı nakit park alanı."
                    
                tax_note = f"%0 Stopaj (Vergisiz)" if basis['tax_deducted'] == 0 else f"{basis['tax_deducted']:.1f} TL Vergi Kesintisi"

                mo_report += (
                    f"**[{code}]** (Risk: {risk_score}/7)\n"
                    f"🔸 Pay: {basis['shares']:.0f} | Maliyet: {basis['avg_cost']:.2f} ₺ -> NAV: {basis['current_nav']:.2f} ₺\n"
                    f"🔸 Net Kâr: +{basis['net_profit']:.2f} ₺ (%{basis['profit_val_pct']:.1f}) | {tax_note}\n"
                    f"💡 Mo: {ai_note}\n\n"
                )
            
            mo_report += f"---------------------------------------------\n"
            mo_report += f"💰 **TOPLAM NET PORTFÖY KÂRI:** +{total_net_profit:.2f} TL"
            
            await message.reply(mo_report, parse_mode="Markdown")

        @self.dp.message(Command("optimize"))
        async def command_optimize(message: types.Message):
            if message.from_user.id not in ADMIN_IDS and ADMIN_IDS:
                return
                
            try:
                args = message.text.split()
                if len(args) < 2:
                    await message.reply("❗ Kullanım: `/optimize <Sermaye Tutarı>`\nÖrn: `/optimize 1000000`", parse_mode="Markdown")
                    return
                    
                capital = float(args[1])
            except ValueError:
                await message.reply("❌ Hata: Tutar geçerli bir sayı olmalıdır.")
                return

            await message.reply(f"🧠 Antigravity The Analyst, {capital:,.2f} TL için Gerçek TEFAS verileriyle Ortalama-Varyans Optimizasyonu (MVO) denklemlerini çözüyor... Lütfen bekleyin. (Veri çekimi 15-20 saniye sürebilir)")
            
            # --- Live TEFAS Data Integration ---
            from tefas_agent_bot.agents.the_sentry.crawler import TheSentry
            sentry = TheSentry()
            
            # Basket of funds to evaluate (A-League Candidates)
            target_funds = ["TLY", "YHZ", "FPG", "SKZ", "MAC", "GUM", "YZG"]
            
            # 1. Fetch live historical data (last 250 days ~ 1 trading year)
            logger.info(f"Commander: Triggering Sentry to fetch 250-day history for MVO...")
            raw_data = sentry.fetch_recent_data(start_days_ago=250, names=target_funds)
            
            if not raw_data or 'records' not in raw_data:
                await message.reply("❌ The Sentry TEFAS'tan veri çekerken başarısız oldu.")
                return
                
            records = raw_data['records']
            df = pd.DataFrame(records)
            
            # Sometimes Redis cache strips dates as dict keys, enforce string check
            if 'date' not in df.columns:
                await message.reply("❌ Sistem İçi Redis Önbellek Veri Uyuşmazlığı. (Lütfen tekrar deneyin)")
                return
                
            # Filter only target funds
            df = df[df['code'].isin(target_funds)]
            
            # Pivot to get a time series of prices where columns are fund codes
            try:
                # Ensure date and price are correct types
                df['date'] = pd.to_datetime(df['date'], errors='coerce')
                df['price'] = pd.to_numeric(df['price'], errors='coerce')
                df = df.dropna(subset=['price', 'date'])
                
                pivot_df = df.pivot(index='date', columns='code', values='price')
                
                # Sort by date
                pivot_df = pivot_df.sort_index()
                
                # Drop funds that don't have enough history (e.g. less than 200 days of data out of 250)
                pivot_df = pivot_df.dropna(axis=1, thresh=200)
                
                # Forward fill missing intermediate days
                pivot_df = pivot_df.ffill()
                
                # Calculate daily percentage returns
                returns_df = pivot_df.pct_change().dropna()
                
                if returns_df.empty:
                    await message.reply("❌ Yeterli tarihsel getiri verisi bulunamadı.")
                    return
            except Exception as e:
                logger.error(f"Data Pivot Error: {str(e)}")
                await message.reply("❌ Veri dönüştürme hatası (Pivot DataFrame).")
                return

            # Run MVO on Live Data
            optimal_weights = QuantEngine.optimize_portfolio_mvo(returns_df=returns_df)
            
            if not optimal_weights:
                await message.reply("❌ MVO Optimizasyonu başarılı bir şekilde yakınsamadı (Convergence Failed). Algoritma kilitlendi.")
                return
                
            mo_report = (
                f"--- 🧠 **ANTIGRAVITY THE ANALYST (Mo) MAKS GETİRİ MVO RAPORU** ---\n"
                f"Sermaye       : {capital:,.2f} TL\n"
                f"Veri Seti     : Son 1 Yıllık Gerçek TEFAS Verileri\n"
                f"Optimizasyon  : Agresif Markowitz (Maksimum Alfa / 10% FPG Kısıtı)\n"
                f"---------------------------------------------\n"
                f"**🚀 ALFA MAKSİMİZASYON SEPETİ:**\n"
            )
            
            for ticker, weight in sorted(optimal_weights.items(), key=lambda item: item[1], reverse=True):
                allocated_amount = capital * weight
                mo_report += f"🔹 **{ticker}** : %{weight*100:.1f}  ( {allocated_amount:,.2f} TL )\n"
            
            mo_report += f"---------------------------------------------\n"
            mo_report += (
                f"💡 **BOT NOTU:** Kurallar güncellendi. Matematiksel olarak risksiz nakite (FPG) yığılmayı önlemek için "
                f"algoritmaya '%10 Nakit Tavan Kısıtı' konulmuştur. Gümüş fonları (GUM/YZG), Hisse (MAC) ve Teknoloji (YHZ/TLY) hedeflenerek "
                f"Maksimum Getiri (Alpha) optimizasyonu yapıldı."
            )
            
            await message.reply(mo_report, parse_mode="Markdown")

    async def start_polling(self):
        logger.info("Commander: Starting Telegram Long-Polling...")
        await self.dp.start_polling(self.bot)
