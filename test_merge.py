import pandas as pd
import tefas_util

# create dummy df with just Kod
df = pd.DataFrame({'Kod': ['AAK', 'AAL', 'AAS', 'AAV', 'ACC']})
df = tefas_util.enrich_with_tefas(df, top_n=5)
print("After enrich_with_tefas, cols are:")
print(df.columns.tolist())
