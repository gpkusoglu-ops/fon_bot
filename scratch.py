from etf_scanner_bot import *
df = fetch_and_score_etfs()
format_piyasa_message(df)
print("Done")
