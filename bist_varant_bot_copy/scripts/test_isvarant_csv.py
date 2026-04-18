import requests

url = "https://isvarant.com/csv/export"

# Try simple get
headers = {
    'User-Agent': 'Mozilla/5.0'
}

try:
    res = requests.get(url, headers=headers, timeout=10)
    print("Status:", res.status_code)
    print("Content preview:", res.text[:300])
except Exception as e:
    print("Err:", e)
