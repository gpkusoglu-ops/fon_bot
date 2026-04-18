import pandas as pd
import glob
files = glob.glob("Fintables_*.xlsx")
df_all = pd.read_excel(files[-1])
r = df_all[df_all["Kod"] == "ZCN"].iloc[0]

print(f"Index name: {r.name}")
df_g = df_all.dropna(subset=["1_ay"]).sort_values("1_ay", ascending=False)
print(f"Is r.name in df_g.index? {r.name in df_g.index}")

if not r.name in df_g.index:
    print(f"Value of 1_ay for ZCN: {r.get('1_ay')}")
    print(pd.isna(r.get('1_ay')))

