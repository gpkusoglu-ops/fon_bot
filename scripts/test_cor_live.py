import sys
sys.path.append('/Users/alimacpc/fon/scripts')
from varant_bot import analyze_ticker, ASSET_INDEX_MAP

dv = 'SASA'
idx = 'XKMYA.IS'
dv_res = analyze_ticker('SASA.IS')
idx_res = analyze_ticker(idx)

dv_hist = dv_res.get('history_close')
idx_hist = idx_res.get('history_close')

import pandas as pd
df_corr = pd.concat([dv_hist.rename('DV'), idx_hist.rename('IDX')], axis=1).dropna()
corr_1m = df_corr['DV'].tail(21).corr(df_corr['IDX'].tail(21))

dv_app = dv_res['approved']
idx_app = idx_res['approved']
print(f"DV App: {dv_app}, IDX App: {idx_app}, Corr: {corr_1m:.2f}")

if dv_app and not idx_app and corr_1m < 0.5:
    print("Bypass active: 🪂 Sektörden Bağımsız Hareket (Korelasyon < %50) - Onaylandı")

