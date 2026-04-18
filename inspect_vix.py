import pandas as pd
df = pd.read_excel("Fintables_Analiz_Raporu_2026-03-10.xlsx", sheet_name="Tüm Fonlar")
if "vix_level" in df.columns:
    print(df["vix_level"].dropna().head())
else:
    print("vix_level is missing")
