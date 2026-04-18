import pandas as pd
import glob
files = glob.glob("Fintables_*.xlsx")
df_all = pd.read_excel(files[-1])
r = df_all[df_all["Kod"] == "ZCN"].iloc[0]
print(f"Index name: {r.name}")
df_g = df_all.dropna(subset=["1_ay"]).sort_values("1_ay", ascending=False)
print(f"Is r.name in df_g.index? {r.name in df_g.index}")
_genel_rank = df_g.index.get_loc(r.name) + 1 if r.name in df_g.index else "–"
print(f"Genel rank: {_genel_rank}")

semsiye = str(r.get("Şemsiye", ""))
df_t = df_all[(df_all["Şemsiye"] == semsiye)].dropna(subset=["1_ay"]).sort_values("1_ay", ascending=False)
_tur_rank = df_t.index.get_loc(r.name) + 1 if r.name in df_t.index else "–"
print(f"Tur rank: {_tur_rank}")
