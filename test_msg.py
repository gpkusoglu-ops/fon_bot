import etf_scanner_bot
import pandas as pd
df = etf_scanner_bot.fetch_and_score_etfs()
print(etf_scanner_bot.format_piyasa_message(df))
