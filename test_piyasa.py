from etf_scanner_bot import fetch_and_score_etfs, format_piyasa_message
df_res = fetch_and_score_etfs(scan_all=False)
if 'is_toxic' in df_res.columns:
    print(format_piyasa_message(df_res))
