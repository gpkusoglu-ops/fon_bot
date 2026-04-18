import requests
import json

# Can we get the price from investing.com search endpoint?
url = "https://api.investing.com/api/search/v2/search"

params = {
    'q': 'EIIKA',
    'limit': 5,
    'type': 'equities'
}

headers = {
    'User-Agent': 'Mozilla/5.0'
}

try:
    res = requests.get(url, params=params, headers=headers, timeout=5)
    print("Investing API status:", res.status_code)
    try:
        data = res.json()
        print("Data:", json.dumps(data, indent=2)[:500])
    except:
        print("No JSON")
except Exception as e:
    print("Investing Error:", e)
