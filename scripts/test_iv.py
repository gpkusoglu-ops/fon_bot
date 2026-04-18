import requests
import json
url = 'https://isvarant.com/piyasa-analiz/varant-karsilastirma'
headers = { 'next-action': '7fd0669a771a0a2429e37422ea784e27c84f43fe4a', 'content-type': 'text/plain;charset=UTF-8' }
payload = '["https://api.isvarant.com/api/v1/csv/data/filters?kisaKod=TRIJW&sortBy=kisakod&pageSize=5"]'
res = requests.post(url, headers=headers, data=payload)
for line in res.text.splitlines():
    if '{"success":true' in line:
        json_part = line.split(':', 1)[1] if str(line[0]).isdigit() and str(line[1]) == ':' else line
        data = json.loads(json_part)['data']['data']
        for k, v in data[0].items():
            if 'oyn' in k.lower() or 'vol' in k.lower() or 'ort' in k.lower():
                print(f"{k}: {v}")
        break
