import us_paper_trader
import traceback
try:
    print("KEYS BEF:", list(us_paper_trader.load_portfolio().get("daily_target_weights", {}).keys()))
    res = us_paper_trader.sync_paper_trade({'IONL': 17.857505415967097, 'HIMZ': 16.73921997458387})
    print("KEYS AFT:", list(us_paper_trader.load_portfolio().get("daily_target_weights", {}).keys()))
except Exception as e:
    traceback.print_exc()
