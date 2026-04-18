import pandas as pd
import script_dir_path_fix
from scripts import tefas_fon_secici as ts

df = ts.load_data()
mask = ((df["Şemsiye"] == "Hisse Senedi Şemsiye Fonu") | (df["Şemsiye"] == "Hisse Senedi")) & df["fon_adi"].str.contains(r"Gayrimenkul|GYO", case=False, na=False)
print("BULUNAN GYO HISSE SENEDI FONLARI:")
print(df[mask][["Kod", "fon_adi", "Şemsiye"]].to_string())

import sqlite3
import os
db_path = os.path.join(os.path.dirname('scripts/tefas_fon_secici.py'), "tefas_history.db")
print("tefas_history.db'den GYO/Gayrimenkul gecen tum fonlar:")
conn = sqlite3.connect("tefas_history.db")
query = "SELECT DISTINCT kod FROM fund_prices"
prices_df = pd.read_sql_query(query, conn)
conn.close()
codes_in_db = prices_df['kod'].tolist()
print("tefas API dbdeki kodlar:", [c for c in codes_in_db if c in ["RYF", "RGD", "GZY", "KLY", "GZL"]])
