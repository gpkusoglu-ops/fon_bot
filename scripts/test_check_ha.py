import sys
import pandas as pd
import numpy as np
import logging

sys.path.append('/Users/alimacpc/fon/scripts')
from varant_bot import check_ha, get_yfinance_ticker

# Mock the logger just to see output clearly
logging.basicConfig(level=logging.INFO)

for sym in ['XMESY', 'XILTM']:
    mapped_yf = get_yfinance_ticker(sym)
    print(f"[{sym}] mapped to Yahoo/Proxy: {mapped_yf}")
    res = check_ha(sym + '.IS')
    print(f"[{sym}] check_ha result: colors={res.get('colors')}, approved={res.get('approved')}")

# ENKAI check
res_enk = check_ha('ENKAI.IS')
print(f"[ENKAI] colors={res_enk.get('colors')}")
