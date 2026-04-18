import requests
import os
import psutil

BOT_TOKEN = os.environ.get("TELEGRAM_TOKEN", "8387064649:AAHXEUGXar_UiOQTBpt4HNc69RpsQutdE7w")
try:
    requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/deleteWebhook?drop_pending_updates=true")
except:
    pass

for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
    try:
        cmdline = proc.info['cmdline']
        if cmdline and 'python3' in cmdline and 'scripts/varant_bot.py' in cmdline:
            proc.kill()
    except:
        pass
