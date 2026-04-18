import etf_scanner_bot
import warnings
warnings.filterwarnings('ignore')
df = etf_scanner_bot.fetch_and_score_etfs()
print("Return type:", type(df))
