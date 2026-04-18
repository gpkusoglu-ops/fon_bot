import pandas as pd
from tefas_fon_secici import load_fund_data
from alpha_rank_engine import execute_alpha_engine

df = load_fund_data()[0]
alpha_engine_df = execute_alpha_engine()

kod = "TLY"
print("Alpha Engine DF Has TLY?", "TLY" in alpha_engine_df['Kod'].values)
if not alpha_engine_df.empty:
    m_row = alpha_engine_df[alpha_engine_df['Kod'] == kod]
    print(m_row)
