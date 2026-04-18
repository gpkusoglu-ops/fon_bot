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
corr_w = df_corr['DV'].tail(5).corr(df_corr['IDX'].tail(5))
corr_1m = df_corr['DV'].tail(21).corr(df_corr['IDX'].tail(21))

c_1w_str = f"%{int(corr_w*100)}" if corr_w is not None and pd.notna(corr_w) else "-"
c_1m_str = f"%{int(corr_1m*100)}" if corr_1m is not None and pd.notna(corr_1m) else "-"

# Mirror the bot logic
dv_approved = dv_res['approved']
index_approved = idx_res['approved']

corr_str = ""
if c_1w_str != "-" or c_1m_str != "-":
    corr_str = f"\n   ↳ 🔗 <i>Endeks Korelasyonu: 1H: {c_1w_str} | 1A: {c_1m_str}</i>"

if dv_approved and not index_approved:
    if corr_1m is not None and corr_1m < 0.50:
        index_approved = True
        corr_str += f"\n   ↳ 🪂 <i>Sektörden Bağımsız Hareket (Korelasyon < %50) - Onaylandı</i>"

print("Final Approved:", dv_approved and index_approved)
print("Final Str:", corr_str)

