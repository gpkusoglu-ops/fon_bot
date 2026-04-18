import yfinance as yf
import sys
sys.path.append("/Users/alimacpc/fon/scripts")
from heikin_ashi_fon import calculate_heikin_ashi
daily = yf.download("XU100.IS", period="15d", interval="1d", progress=False)
ha = calculate_heikin_ashi(daily)
print(ha[['Open', 'Close', 'HA_Open', 'HA_Close', 'HA_Color']].tail(5))
