import os
from dotenv import load_dotenv

load_dotenv()

# Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ADMIN_IDS = [int(id_str) for id_str in os.getenv("ADMIN_IDS", "").split(",") if id_str]

# Redis
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))

# TTL (Time-To-Live) Strategies
TTL_PRICES_SECONDS = 30 * 60         # 30 mins
TTL_REPORTS_SECONDS = 24 * 60 * 60   # 24 hours

# July 2025 Tax Regulations
TAX_RATE_STOCK_HEAVY = 0.0          # Hisse senedi yoğun fonlar (HYF) %0
TAX_RATE_GENERAL = 0.175             # Yeni düzenleme genel stopaj %17.5

# Optimizations
RISK_FREE_RATE = 0.0                 # Turkey context assumption usually 0 or aligned with specific index
TRADING_DAYS_PER_YEAR = 252          # Annualized Sharpe constant
