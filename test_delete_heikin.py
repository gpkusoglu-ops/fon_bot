import os
import requests
import traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HEIKIN_ASHI_BOT_TOKEN = "8646677775:AAH8a8HDtN7zck6cumNdRILCf3lE6Roei20"

temp_file = os.path.join(BASE_DIR, "temp_heikin_msg_id.txt")
print(f"File exists: {os.path.exists(temp_file)}")
if os.path.exists(temp_file):
    try:
        with open(temp_file, "r") as f:
            content = f.read().strip()
        print(f"Content: {content}")
        if "," in content:
            cid, mid = content.split(",", 1)
            print(f"CID: {cid}, MID: {mid}")
            resp = requests.post(
                f"https://api.telegram.org/bot{HEIKIN_ASHI_BOT_TOKEN}/deleteMessage",
                json={"chat_id": cid, "message_id": int(mid)},
                timeout=5
            )
            print(f"Status Code: {resp.status_code}")
            print(f"Response: {resp.text}")
        else:
            print("No comma in content.")
    except Exception as e:
        print(f"Exception: {e}")
        traceback.print_exc()
