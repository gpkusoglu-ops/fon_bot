import pandas as pd
import pickle

with open('tefas_cache.pkl', 'rb') as f:
    data = pickle.load(f)
df = pd.DataFrame(data)
print("Columns in cache:", df.columns.tolist())
print(df[['Kod', 'flow_1w_t']].head())

