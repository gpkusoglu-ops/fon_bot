import pandas as pd
from datetime import datetime, timedelta
import sys

def get_df():
    try:
        from scripts.tefas_fon_secici import fetch_tefas_data_with_cache
        df_all = fetch_tefas_data_with_cache(days_back=1)
        print("COLUMNS IN DF_ALL:")
        for col in df_all.columns:
            print(f" - {col}")
    except Exception as e:
        print(f"Error: {e}")

get_df()
