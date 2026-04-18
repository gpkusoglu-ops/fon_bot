import pandas as pd
import glob
import os
import re
from kelly_backtester import run_kelly_backtest, load_price_history

def show_winning_log():
    files = glob.glob("/Users/alimacpc/fon/Fintables_Analiz_Raporu_*.xlsx")
    date_pattern = r'Fintables_Analiz_Raporu_(\d{4}-\d{2}-\d{2})\.xlsx'
    
    signal_dates = []
    t_data_cache = {}
    
    for f in files:
        match = re.search(date_pattern, f)
        if match:
            date_str = match.group(1)
            signal_dates.append((pd.to_datetime(date_str), f))
            try:
                t_data_cache[f] = pd.read_excel(f)
            except:
                pass
            
    signal_dates.sort(key=lambda x: x[0])
    prices_df = load_price_history()

    # Winning params: Basket: 2, FlowMin: 0.9, ZMax: 3.0
    print("=== 1 MİLYON TL T+1 VALÖR KAZANAN STRATEJİ TRADE LOG ===")
    run_kelly_backtest(
        t_data_cache=t_data_cache, 
        signal_dates=signal_dates, 
        prices_df=prices_df,
        sharpe_mult=1.0, 
        flow_ratio_min=0.9, 
        zskor_max=3.0, 
        max_basket_size=2, 
        verbose=True
    )

if __name__ == "__main__":
    show_winning_log()
