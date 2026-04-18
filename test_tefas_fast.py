import time
from datetime import datetime, timedelta
import pandas as pd
from tefas import Crawler

c = Crawler()

def get_closest_trading_day_price(target_date, max_lookback=5):
    for i in range(max_lookback):
        date_str = (target_date - timedelta(days=i)).strftime("%Y-%m-%d")
        print(f"Checking TEFAS for {date_str}...")
        df = c.fetch(start=date_str, end=date_str)
        if df is not None and not df.empty:
            return df
    return pd.DataFrame()

t_now = datetime.now()
t_14 = t_now - timedelta(days=14)
t_21 = t_now - timedelta(days=21)

t0 = time.time()
print("Fetching exact discrete dates from TEFAS...")
df_now = get_closest_trading_day_price(t_now)
df_14 = get_closest_trading_day_price(t_14)
df_21 = get_closest_trading_day_price(t_21)
t1 = time.time()

print(f"Total time for discrete fetch: {t1-t0:.2f} seconds")

if not df_now.empty and not df_14.empty and not df_21.empty:
    merged = df_now[['code', 'price']].rename(columns={'price': 'p0'})
    merged = merged.merge(df_14[['code', 'price']].rename(columns={'price': 'p14'}), on='code', how='inner')
    merged = merged.merge(df_21[['code', 'price']].rename(columns={'price': 'p21'}), on='code', how='inner')
    
    # Calculate returns
    merged['2_hafta_t'] = (merged['p0'].astype(float) / merged['p14'].astype(float)) - 1
    merged['3_hafta_t'] = (merged['p0'].astype(float) / merged['p21'].astype(float)) - 1
    
    merged = merged.rename(columns={'code': 'Kod'})
    print("\nCalculated exactly 2-week and 3-week metrics for all funds natively:")
    print(merged[merged['Kod'].isin(["MAC", "NNF", "HKH", "TCD"])])
