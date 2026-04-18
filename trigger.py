import urllib.request
import urllib.parse
import json
import time

TOKEN = "8245584928:AAH1eQIwj-dRltORel_vyGDlRAk9IVr582g"
CHAT_ID = "-5273510487"

def send_message(text):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    data = urllib.parse.urlencode({'chat_id': CHAT_ID, 'text': text, 'parse_mode': 'HTML'}).encode('ascii')
    req = urllib.request.Request(url, data=data)
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read())

def edit_message(message_id, text):
    url = f"https://api.telegram.org/bot{TOKEN}/editMessageText"
    data = urllib.parse.urlencode({'chat_id': CHAT_ID, 'message_id': message_id, 'text': text, 'parse_mode': 'HTML'}).encode('ascii')
    req = urllib.request.Request(url, data=data)
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read())
    except Exception as e:
        print(f"Edit failed: {e}")

resp = send_message("🔄 <b>Telegram Bot Hafızası Sıfırlanıyor...</b>")
message_id = resp['result']['message_id']
time.sleep(0.8)

steps = [
    "🔄 <b>Telegram Bot Hafızası Sıfırlanıyor...</b>\n⏳ Önbellek temizleniyor <code>[██▒▒▒▒▒▒▒▒] %20</code>",
    "🔄 <b>Telegram Bot Hafızası Sıfırlanıyor...</b>\n⏳ Değişkenler siliniyor <code>[█████▒▒▒▒▒] %50</code>",
    "🔄 <b>Telegram Bot Hafızası Sıfırlanıyor...</b>\n⏳ Yeni parametreler derleniyor <code>[████████▒▒] %85</code>",
    "✅ <b>Telegram Bot Hafızası Sıfırlandı!</b>\n🚀 Kodlar Baştan Yükleniyor <code>[██████████] %100</code>"
]

for s in steps:
    edit_message(message_id, s)
    time.sleep(0.8)

