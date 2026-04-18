from etf_scanner_bot import *
import json
df = fetch_and_score_etfs()

candidates = df[df.apply(is_portfoy_eligible, axis=1)].sort_values(by="Toplam Puan", ascending=True).copy()
candidates.reset_index(drop=True, inplace=True)
now_str_kelly = datetime.now().strftime('%Y-%m-%d')
kelly_history_file = "/Users/alimacpc/fon/kelly_history.json"
kelly_history = {}
if os.path.exists(kelly_history_file):
    try:
        with open(kelly_history_file, 'r', encoding='utf-8') as f:
            kelly_history = json.load(f)
    except Exception:
        pass
    
kelly_history[now_str_kelly] = candidates['Kod'].tolist()

sorted_kelly_dates = sorted(kelly_history.keys())
if len(sorted_kelly_dates) > 7: 
    for d in sorted_kelly_dates[:-7]:
        del kelly_history[d]
        
try:
    with open(kelly_history_file, 'w', encoding='utf-8') as f:
        json.dump(kelly_history, f, ensure_ascii=False, indent=2)
    print("SUCCESS")
except Exception as e:
    import traceback
    traceback.print_exc()

