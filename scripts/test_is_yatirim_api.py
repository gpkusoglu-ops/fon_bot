import requests

url = "https://www.isyatirim.com.tr/_layouts/15/IsYatirim.Website/Common/Data.aspx/HisseTekil"
# Example of known Is Yatirim API parameters
params = {
    'hisse': 'EIIKA',
    'maliTabloYili1': '2023',
    'maliTabloDonemi1': '12',
    'maliTabloYili2': '2023',
    'maliTabloDonemi2': '9'
}

try:
    res = requests.get(url, params=params, timeout=10)
    print("Status:", res.status_code)
    try:
        data = res.json()
        print("Keys:", data.keys() if isinstance(data, dict) else type(data))
        print("Sample data:", str(data)[:300])
    except Exception as e:
        print("Not json:", e, res.text[:200])
except Exception as e:
    print("Err:", e)
