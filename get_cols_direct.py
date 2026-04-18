import pandas as pd
import json

try:
    with open('/Users/alimacpc/fon/data/last_tefas_fetch.json', 'r') as f:
        data = json.load(f)
        df_all = pd.DataFrame(data)
        print("COLUMNS:")
        for col in df_all.columns:
            print(f"- {col}")
except Exception as e:
    print(e)
