import pandas as pd
import glob
import os

BASE_DIR = "/Users/alimacpc/fon"
files = glob.glob(os.path.join(BASE_DIR, "Fintables_Analiz_Raporu_*.xlsx"))
if files:
    latest = max(files, key=os.path.getmtime)
    print(f"Reading: {os.path.basename(latest)}")
    df = pd.read_excel(latest)
    print("COLUMNS:")
    for c in df.columns:
        if "büyüklük" in str(c).lower() or "hacim" in str(c).lower() or "tutari" in str(c).lower() or "toplam" in str(c).lower() or "değer" in str(c).lower():
            print(f"- {c}")
else:
    print("No file found.")
