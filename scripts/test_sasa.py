import yfinance as yf
import pandas as pd

# Let's get both adjusted and unadjusted to see what's happening to SASA
# SASA recently had a 700% stock split (Bedelsiz Sermaye Artırımı)
stock = yf.Ticker('SASA.IS')

df_adj = stock.history(period="1y", auto_adjust=True)
df_unadj = stock.history(period="1y", auto_adjust=False)

if not df_adj.empty and not df_unadj.empty:
    print(f"ADJUSTED   - Last Price: {df_adj['Close'].iloc[-1]}, EMA10: {df_adj['Close'].ewm(span=10, adjust=False).mean().iloc[-1]:.2f}")
    print(f"UNADJUSTED - Last Price: {df_unadj['Close'].iloc[-1]}, EMA10: {df_unadj['Close'].ewm(span=10, adjust=False).mean().iloc[-1]:.2f}")
    
    # TV scanner fallback
from varant_bot import fetch_tv_ha
print(f"TV Scanner: {fetch_tv_ha('SASA.IS')}")
