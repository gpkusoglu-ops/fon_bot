import pandas as pd
import glob
files = glob.glob("Fintables_*.xlsx")
df = pd.read_excel(files[-1])
print("Cols with 'rank' or 'sira':")
cols = [c for c in df.columns if 'rank' in c.lower() or 'sira' in c.lower() or 'kat' in c.lower() or 'şem' in c.lower() or 'sem' in c.lower()]
print(cols)
zcn = df[df['Kod'] == 'ZCN']
if not zcn.empty:
    print("\nZCN Data for these columns:")
    for c in cols:
        print(f"{c}: {zcn.iloc[0].get(c)}")
