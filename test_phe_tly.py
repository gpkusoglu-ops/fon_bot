import pandas as pd
import requests

from fon_filtre import filtrele

print("Fetching from Fintables API via custom script...")
url = "https://fintables.com/api/funds/screener/"
payload = {"page": 1, "columns": ["price", "return_1w", "return_1m", "return_3m", "return_6m", "return_1y", "return_ytd", "sharpe", "beta", "z_score", "volume"]}
headers = {"Content-Type": "application/json"}
try:
    response = requests.post(url, json=payload, headers=headers, timeout=15)
    data = response.json()
    items = data.get("data", [])
    print(f"Total funds fetched: {len(items)}")
    df = pd.DataFrame(items)
    if 'code' in df.columns:
        df = df.rename(columns={'code': 'Kod'})
        for kod in ['PHE', 'TLY']:
            res = df[df['Kod'] == kod]
            if not res.empty:
                print(f"--> {kod} exists in Fintables Screener API")
                print(res[['Kod', 'name', 'return_1w', 'return_1m']].to_string(index=False))
            else:
                print(f"--> {kod} DOES NOT EXIST in Fintables Screener API!")
except Exception as e:
    print(f"API Error: {e}")
