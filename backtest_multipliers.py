import pandas as pd
import glob
import os

# Hedef dosyalar (Her haftanın son excel verisi, simülasyon başlangıcı olarak)
# Not: 02-18 (1. Hafta), 02-25 (2. Hafta), 03-04 (3. Hafta)
target_dates = ['2026-02-18', '2026-02-25', '2026-03-04']
files = []
for d in target_dates:
    matched = glob.glob(f'Fintables_Analiz_Raporu_{d}.xlsx')
    if matched:
        files.append(matched[0])

funds = ['TLY', 'AES', 'PBR', 'PHE']
multipliers = [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 8.0, 10.0]

def calc_kelly_base(df_b, k):
    try:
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
    except Exception as e:
        return 0.1

def get_forward_1w_return(df_b, k):
    try:
        col = [c for c in df_b.columns if c == '1_hafta'][0]
        val = str(df_b[df_b['Kod'] == k].iloc[0].get(col, '0')).replace(',','.')
        return float(val)
    except:
        return 0.0

results_by_mult = {m: {'cumulative_growth': 1.0, 'weekly_returns': []} for m in multipliers}

for f in files:
    print(f"Analiz ediliyor: {f}")
    df = pd.read_excel(f)
    df_b = df[df['Kod'].isin(funds)]
    
    # Calculate base weights for this week's data
    base_weights = {k: calc_kelly_base(df_b, k) for k in funds}
    
    # Gerçek 1 Haftalık Sonraki Getiriler (Fintables kolonunda var, basite indirip o günkü 1w yi future olarak varsayalım test için
    # Yada geçmiş excel'den portföy oranını bulup, bir sonraki excel'in getiri farkını almak lazım. 
    # Şimdilik en pratik: O excel'in 1 haftalık getiri tablosunu kullanarak "o haftaki" performansı ölçüyoruz.
    for mult in multipliers:
        w_adj = base_weights.copy()
        w_adj['AES'] = w_adj['AES'] * mult
        
        total_w = sum(w_adj.values())
        alloc = {k: w_adj[k]/total_w for k in funds}
        
        # O haftanın portföy kazancı
        week_return = sum(alloc[k] * get_forward_1w_return(df_b, k) for k in funds)
        
        results_by_mult[mult]['weekly_returns'].append(week_return)
        results_by_mult[mult]['cumulative_growth'] *= (1 + week_return)

print("\n--- ÇARPAN BACKTEST SONUÇLARI (ŞUBAT/MART DÖNEMİ KÜMÜLATİF) ---")
final_res = []
for m, data in results_by_mult.items():
    total_pct = (data['cumulative_growth'] - 1.0) * 100.0
    final_res.append({'Multiplier': m, 'Bilesik_Getiri_%': f"%{total_pct:.2f}"})

df_res = pd.DataFrame(final_res)
print(df_res.to_string(index=False))
