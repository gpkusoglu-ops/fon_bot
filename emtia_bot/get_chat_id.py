import requests

token = "8524483889:AAGVm_F8gi9_vhSEITYj0reY0CztokuF5sI"
url = f"https://api.telegram.org/bot{token}/getUpdates"

try:
    response = requests.get(url).json()
    if 'result' in response and len(response['result']) > 0:
        updates = response['result']
        for update in reversed(updates): # En son mesaja bak
            if 'message' in update:
                chat_id = update['message']['chat']['id']
                first_name = update['message']['chat'].get('first_name', 'User')
                text = update['message'].get('text', '')
                print(f"BULUNDU! Chat ID: {chat_id} | İsim: {first_name} | Mesaj: {text}")
                break
    else:
        print("Henüz bota bir mesaj gelmemiş veya güncellemeler silinmiş.")
except Exception as e:
    print(f"Hata: {e}")
