import sys
import pandas as pd
sys.path.append("/Users/alimacpc/fon")
from etf_scanner_bot import fetch_and_score_etfs
print("Testing...")
msg = fetch_and_score_etfs()
print("Success!")
