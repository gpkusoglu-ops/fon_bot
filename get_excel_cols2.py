import pandas as pd
import glob
import os

BASE_DIR = "/Users/alimacpc/fon"
files = glob.glob(os.path.join(BASE_DIR, "Fintables_Analiz_Raporu_*.xlsx"))
if files:
    latest = max(files, key=os.path.getmtime)
    df = pd.read_excel(latest)
    print("ALL COLUMNS:")
    print(list(df.columns))
