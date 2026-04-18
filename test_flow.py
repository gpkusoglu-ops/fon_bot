import tefas_util
import pandas as pd

codes = ['PHE', 'TLY']
df = tefas_util.fetch_tefas_returns_crawler(codes)
print(df)
