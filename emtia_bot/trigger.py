import sys
import requests
from commodity_trader import run_bot, load_config

config = load_config()
token = config.get('telegram_token')
chat_id = config.get('telegram_chat_ids')[0] if config.get('telegram_chat_ids') else None

if not chat_id:
    print("No chat id found")
    exit()

msg = "🔬 *Derin Optimizasyon Yapılıyor...*\n\n7 Emtia 2 Farklı Zaman Diliminde (15m, 4H) analiz ediliyor. Her mumda **9 Teknik Osilatör Çoğunluğu** eşleşmesi **55.296 Ayrı Parametre Kombinasyonuyla** taranıyor. Vektörel sistemin bu devasa Matrisi çözmesi ortalama 5-7 dakika sürebilir. Lütfen bekleyin... ⏳"
res_msg = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
    "chat_id": chat_id,
    "text": msg,
    "parse_mode": "Markdown"
}).json()

msg_id = res_msg.get("result", {}).get("message_id")

if msg_id:
    print("Triggered programmatic start...")
    run_bot(target_chat_id=str(chat_id), edit_msg_id=msg_id, force_optimize=True)
    requests.post(f"https://api.telegram.org/bot{token}/deleteMessage", json={"chat_id": chat_id, "message_id": msg_id})
    print("Done")
