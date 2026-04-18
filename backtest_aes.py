import pandas as pd
import glob

f = sorted(glob.glob('Fintables_*.xlsx'))[-1]
df = pd.read_excel(f)
df_b = df[df['Kod'].isin(['TLY', 'AES', 'PBR', 'PHE'])]
# TLY (1 Haftalık: %3.15, 1 Aylık: %12.44, 3 Aylık: %45.02)
# AES (1 Haftalık: %0.62, 1 Aylık: %31.02, 3 Aylık: %99.28)
# PBR (1 Haftalık: %-0.19, 1 Aylık: %2.19, 3 Aylık: %12.46)
# PHE (1 Haftalık: %3.68, 1 Aylık: %3.31, 3 Aylık: %24.93)

def get_return(k, period):
    # Extract historical return from Fintables excel
    try:
        if period == '1M':
            col = [c for c in df.columns if '1 Ay' in c and '%' in c][0]
        elif period == '3M':
            col = [c for c in df.columns if '3 Ay' in c and '%' in c][0]
        else:
            col = [c for c in df.columns if '1 Haft' in c and '%' in c][0]
        val = str(df_b[df_b['Kod'] == k].iloc[0].get(col, '0')).replace(',','.')
        return float(val) / 100.0
    except:
        return 0.0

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

funds = ['TLY', 'AES', 'PBR', 'PHE']
base_weights = {k: calc_kelly_base(k) for k in funds}

results = []
# Test multipliers from 1.0 (No Heikin Ashi Boost) to 10.0 (Extreme Boost)
for multiplier in [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 8.0, 10.0]:
    w_adj = base_weights.copy()
    w_adj['AES'] = w_adj['AES'] * multiplier # Apply Heikin Ashi AL boost to AES
    
    total_w = sum(w_adj.values())
    alloc = {k: w_adj[k]/total_w for k in funds}
    
    # Calculate simulated portfolio returns over 1M and 3M based on this allocation
    ret_1m = sum(alloc[k] * get_return(k, '1M') for k in funds) * 100
    ret_3m = sum(alloc[k] * get_return(k, '3M') for k in funds) * 100
    
    results.append({
        'Multiplier': multiplier,
        'AES_Weight(%)': alloc['AES'] * 100,
        'TLY_Weight(%)': alloc['TLY'] * 100,
        'Port_1M_Return(%)': ret_1m,
        'Port_3M_Return(%)': ret_3m
    })

res_df = pd.DataFrame(results)
print(res_df.to_string(index=False))
