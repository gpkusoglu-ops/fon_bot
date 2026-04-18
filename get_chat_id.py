import requests

TOKEN = "8646677775:AAH8a8HDtN7zck6cumNdRILCf3lE6Roei20"
url = f"https://api.telegram.org/bot{TOKEN}/getUpdates"

response = requests.get(url).json()

if response.get("ok"):
    updates = response.get("result", [])
    if not updates:
        print("Telegram'dan henüz bir mesaj gelmedi. Lütfen yeni kurduğunuz gruba 'merhaba' yazın veya /start gönderin.")
    else:
        for update in updates:
            if "message" in update:
                chat = update["message"]["chat"]
                print(f"Chat Bulundu! Tipi: {chat['type']}, Başlık/İsim: {chat.get('title', chat.get('first_name', 'Bilinmiyor'))}, ID: {chat['id']}")
            elif "my_chat_member" in update:
                chat = update["my_chat_member"]["chat"]
                print(f"Grup Ekleme İşlemi! Tipi: {chat['type']}, Başlık: {chat.get('title', 'Bilinmiyor')}, ID: {chat['id']}")
else:
    print(f"Hata: {response}")
