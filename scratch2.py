from etf_scanner_bot import *
import json
df = fetch_and_score_etfs()
candidates = df[df.apply(lambda r: True, axis=1)].copy() # fake candidates
lst = candidates['Kod'].tolist()
print(type(lst), type(lst[0]), lst[:5])
try:
    json.dumps({'test': lst})
    print("Serialization success")
except Exception as e:
    print("Serialization failed", e)
