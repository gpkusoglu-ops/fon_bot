import pandas as pd
import glob
f = sorted(glob.glob('Fintables_*.xlsx'))[-1]
df = pd.read_excel(f)
df_b = df[df['Kod'].isin(['TLY', 'AES', 'PBR', 'PHE'])]

def calc_kelly_base(k):
    acc_score = float(str(df_b[df_b['Kod'] == k].iloc[0].get('momentum_acceleration_score', 0.0)).replace(',','.'))
    p_base = 0.5 + (0.1 * acc_score)
    b = float(str(df_b[df_b['Kod'] == k].iloc[0].get('sharpe_orani', 0.5)).replace(',','.'))
    if b<=0.1: b=0.1
    w_kelly = ((p_base * (b+1) -1)/b)
    if df_b[df_b['Kod'] == k].iloc[0].get('likidite_dusuk', False): w_kelly *= 0.5
    z = float(str(df_b[df_b['Kod'] == k].iloc[0].get('zskor_1ay', 0.0)).replace(',','.'))
    if z>3.0: w_kelly*=0.5
    elif z>2.5: w_kelly*=0.8
    if w_kelly<0.1: w_kelly=0.1
    return w_kelly

tot_other = sum(calc_kelly_base(k) for k in ['TLY', 'PBR', 'PHE'])
aes_base = calc_kelly_base('AES')

# We want AES weight = 50%
# This means aes_base * X = tot_other
X = tot_other / aes_base
print(f"AES'in %50 olabilmesi için gereken tam Çarpan: {X:.2f}x")
