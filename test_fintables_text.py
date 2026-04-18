import json

with open('kap_akis_cache.json') as f:
    data = json.load(f)

for f_code, info in data.items():
    for item in info['items']:
        if "HEDEF" in item.get('code', ''):
            print(f"[{f_code}] RAW TEXT for {item['title']}")
            print("Company:", item['company'])
            print("Code:", item['code'])
            print("---")
