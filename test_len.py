import sys
sys.path.append("/Users/alimacpc/fon")
from etf_scanner_bot import fetch_and_score_etfs
msg = fetch_and_score_etfs()
print("Length of mega universe string:", len(msg))
