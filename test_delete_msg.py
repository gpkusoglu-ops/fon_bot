import sys
import os

sys.path.append("/Users/alimacpc/fon")
sys.path.append("/Users/alimacpc/fon/scripts")

import requests
import json
import tefas_fon_secici

# Generate a temporary message on the real Telegram channel to get a real message_id
BOT_TOKEN = tefas_fon_secici.HEIKIN_ASHI_BOT_TOKEN
CHAT_ID = tefas_fon_secici.HEIKIN_ASHI_CHAT_ID

resp = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json={"chat_id": CHAT_ID, "text": "⏳ Test Loading Message..."})
msg_id = resp.json()["result"]["message_id"]

print(f"Created real telegram message {msg_id}")

# Write to temp file just like heikin_ashi_listener.py does
with open(os.path.join("/Users/alimacpc/fon", "temp_heikin_msg_id.txt"), "w") as f:
    f.write(f"{CHAT_ID},{msg_id}")

print("Triggering the delete logic in tefas_fon_secici...")
# Use check_msg.py to intercept the REAL long telegram message, but allow the deleteMessage to go through
import check_msg
