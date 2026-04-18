from curl_cffi import requests
url = 'https://api.isvarant.com/api/v1/wctrading/pricing'

try:
    # A dummy payload to get all pricing
    res = requests.post(url, json=[{"kisaKod":"EIIKA"}], impersonate="chrome110", timeout=15)
    print("Status:", res.status_code)
    print("Data:", res.text[:200])
except Exception as e:
    print("Err:", e)
