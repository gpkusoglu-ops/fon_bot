import pandas as pd
import glob
f = sorted(glob.glob('Fintables_*.xlsx'))[-1]
df = pd.read_excel(f)
df_b = df[df['Kod'].isin(['TLY', 'AES', 'PBR', 'PHE'])]

for k in ['TLY', 'AES', 'PBR', 'PHE']:
    try:
        col_1m = [c for c in df_b.columns if c == '1_ay'][0]
        val = str(df_b[df_b['Kod'] == k].iloc[0].get(col_1m, '0')).replace(',','.')
        print(f"{k} 1 Aylik Gercek Getiri: {float(val):.2f}%")
    except:
        pass
