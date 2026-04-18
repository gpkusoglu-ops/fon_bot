import pandas as pd
import glob
import yfinance as yf
import traceback
import sys

def get_ha_signals(date_end):
    start_date = (pd.to_datetime(date_end) - pd.DateOffset(months=6)).strftime('%Y-%m-%d')
    symbols = {'Petrol': 'BZ=F'}
    signals = {}
    
    for name, ticker in symbols.items():
        try:
            df = yf.download(ticker, start=start_date, end=date_end, interval='1wk', progress=False)
            if df.empty:
                signals[name] = "NÖTR"
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.droplevel(1)
            df = df.dropna()
            
            ha_df = pd.DataFrame(index=df.index)
            ha_df['HA_Close'] = (df['Open'] + df['High'] + df['Low'] + df['Close']) / 4
            ha_df['HA_Open'] = 0.0
            ha_df['HA_Open'].iloc[0] = (df['Open'].iloc[0] + df['Close'].iloc[0]) / 2
            
            for i in range(1, len(df)):
                ha_df['HA_Open'].iloc[i] = (ha_df['HA_Open'].iloc[i-1] + ha_df['HA_Close'].iloc[i-1]) / 2
                
            last_ha_open = ha_df['HA_Open'].iloc[-1]
            last_ha_close = ha_df['HA_Close'].iloc[-1]
            
            if last_ha_close > last_ha_open:
                signals[name] = "AL"
            else:
                signals[name] = "SAT"
        except:
            signals[name] = "HATA"
    return signals

def calc_kelly_weight(df_b, k):
    try:
        found = df_b[df_b['Kod'] == k]
        if found.empty: return 0.1
        row = found.iloc[0]
        
        raw_mom = row.get('momentum_acceleration_score', 0.0)
        acc_score = 0.0 if pd.isna(raw_mom) else float(str(raw_mom).replace(',','.'))
        
        p_base = 0.5 + (0.1 * acc_score)
        
        raw_b = row.get('sharpe_orani', 0.5)
        b = 0.5 if pd.isna(raw_b) else float(str(raw_b).replace(',','.'))
        if b<=0.1: b=0.1
        
        w_kelly = ((p_base * (b+1) -1)/b)
        
        raw_lik = row.get('likidite_dusuk', False)
        if raw_lik and not pd.isna(raw_lik): w_kelly *= 0.5
        
        raw_z = row.get('zskor_1ay', 0.0)
        z = 0.0 if pd.isna(raw_z) else float(str(raw_z).replace(',','.'))
        if z>3.0: w_kelly*=0.5
        elif z>2.5: w_kelly*=0.8
        
        if w_kelly<0.1: w_kelly=0.1
        return w_kelly
    except:
        return 0.1

print("🔍 Çift Motorlu Tam Çarpan Backtesti (Fintables Kelly + Heikin Ashi)")

files = sorted(glob.glob('Fintables_Analiz_Raporu_*.xlsx'))
# We will test shifting: Week N data creates the portfolio -> Week N+1 gives the actual return.
# E.g: Data from 02-18 -> Portfolio created. Ret is extracted from "1_hafta" column of 02-25 file.

valid_dates = []
for f in files:
    d_str = f.replace('Fintables_Analiz_Raporu_', '').replace('.xlsx', '')
    valid_dates.append(d_str)

funds = ['TLY', 'AES', 'PBR', 'PHE']
multipliers = [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 8.0, 10.0]
results = {m: {'cumulative': 1.0} for m in multipliers}

# Sadece ardışık haftaları test edebiliriz
for i in range(len(valid_dates)-1):
    d_start = valid_dates[i]
    d_end = valid_dates[i+1]
    
    # 1. Hafta Başında Portföy Kurulumu (Eski veri)
    f_start = f'Fintables_Analiz_Raporu_{d_start}.xlsx'
    df_start = pd.read_excel(f_start)
    df_b_start = df_start[df_start['Kod'].isin(funds)]
    
    # Get HA signal ON d_start
    calc_date = (pd.to_datetime(d_start) + pd.Timedelta(days=1)).strftime('%Y-%m-%d')
    signals = get_ha_signals(calc_date)
    petrol_signal = signals.get('Petrol', 'NÖTR')
    
    base_weights = {}
    for k in funds:
        base_weights[k] = calc_kelly_weight(df_b_start, k)
        
    print(f"\n--- HAFTA: {d_start} -> {d_end} ---")
    print(f"HA Sinyali (Petrol): {petrol_signal}")
    print(f"Temel Kelly Ağırlıkları: TLY={base_weights.get('TLY', 0):.2f}, PHE={base_weights.get('PHE', 0):.2f}, PBR={base_weights.get('PBR', 0):.2f}, AES={base_weights.get('AES', 0):.2f}")
    
    # 2. Hafta Sonunda Gerçekleşen Getirileri Çekme (Yeni veriden)
    f_end = f'Fintables_Analiz_Raporu_{d_end}.xlsx'
    df_end = pd.read_excel(f_end)
    df_b_end = df_end[df_end['Kod'].isin(funds)]
    
    forward_returns = {}
    for k in funds:
        try:
            col = [c for c in df_b_end.columns if c == '1_hafta'][0]
            val = df_b_end[df_b_end['Kod'] == k].iloc[0].get(col, 0.0)
            if pd.isna(val):
                forward_returns[k] = 0.0
            else:
                if isinstance(val, str):
                    val = val.replace(',', '.')
                forward_returns[k] = float(val)
        except Exception:
            forward_returns[k] = 0.0
            
    print(f"Gerçekleşen Getiriler: TLY=%{forward_returns.get('TLY',0)*100:.1f}, PHE=%{forward_returns.get('PHE',0)*100:.1f}, PBR=%{forward_returns.get('PBR',0)*100:.1f}, AES=%{forward_returns.get('AES',0)*100:.1f}")
    
    # 3. Her Çarpan için Portföy Getirisini Hesapla
    for mult in multipliers:
        w_curr = base_weights.copy()
        if petrol_signal == 'AL':
            w_curr['AES'] = w_curr['AES'] * mult
            
        tot_w = sum(w_curr.values())
        if tot_w == 0: continue
            
        alloc = {k: w_curr[k]/tot_w for k in funds}
        
        port_ret = sum(alloc[k] * forward_returns.get(k, 0.0) for k in funds)
        results[mult]['cumulative'] *= (1 + port_ret)

print("\n--- ÇARPAN SİMÜLASYONU SONUÇLARI (TÜM FINTABLES TARİHÇESİ) ---")
final_res = []
for m in multipliers:
    total_pct = (results[m]['cumulative'] - 1.0) * 100.0
    final_res.append({'Heikin_Ashi_Çarpanı': f"{m}x", 'Bileşik_Portföy_Kazancı': f"%{total_pct:.2f}"})

df_res = pd.DataFrame(final_res)
print(df_res.to_string(index=False))
