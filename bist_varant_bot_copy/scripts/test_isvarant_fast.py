import requests
import json

url = "https://www.isvarant.com/api/v1/wctrading/pricing"

payload = {
    # If we need body
}

headers = {
    'User-Agent': 'Mozilla/5.0'
}

print("Testing direct wctrading endpoint...")
try:
    res = requests.get(url, headers=headers, timeout=10)
    print("Status:", res.status_code)
except Exception as e:
    print("Err:", e)

