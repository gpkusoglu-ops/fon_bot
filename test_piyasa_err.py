import etf_scanner_bot
df = etf_scanner_bot.fetch_and_score_etfs()
try:
    print(etf_scanner_bot.format_piyasa_message(df))
except Exception as e:
    import traceback
    traceback.print_exc()
