import sys
import os

sys.path.append("/Users/alimacpc/fon")
sys.path.append("/Users/alimacpc/fon/scripts")

import tefas_fon_secici
import requests

original_post = requests.post

# Clear the file first
with open("/Users/alimacpc/fon/latest_telegram_msg.txt", "w", encoding="utf-8") as f:
    f.write("")

def mock_post(url, data=None, json=None, **kwargs):
    text = None
    if data and "text" in data: text = data["text"]
    elif json and "text" in json: text = json["text"]
        
    if text:
        with open("/Users/alimacpc/fon/latest_telegram_msg.txt", "a", encoding="utf-8") as f:
            f.write(text + "\n\n---CHUNK_SPLIT---\n\n")
    class MockResponse:
        status_code = 200
        def json(self): return {}
    return MockResponse()

requests.post = mock_post
tefas_fon_secici.select_top_funds()
