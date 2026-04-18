import sys
sys.path.append('/Users/alimacpc/fon/scripts')
from varant_bot import analyze_ticker, check_ha

print("Simulating Dual Filter for SASA...")
dv = 'SASA.IS'
idx_short = 'XKMYA'

dv_analysis = check_ha(dv)
idx_analysis = check_ha(f"{idx_short}.IS")

dv_approved = dv_analysis.get("approved", False)
index_approved = idx_analysis.get("approved", False)

dv_hist = dv_analysis.get("history_close")
idx_hist = idx_analysis.get("history_close")

import pandas as pd
if dv_hist is not None and not dv_hist.empty and idx_hist is not None and not idx_hist.empty:
    df_corr = pd.concat([dv_hist.rename('DV'), idx_hist.rename('IDX')], axis=1).dropna()
    corr_1m = df_corr['DV'].tail(21).corr(df_corr['IDX'].tail(21))

    print(f"SASA Approved: {dv_approved}")
    print(f"XKMYA Approved: {index_approved}")
    print(f"1-Month Correlation: {corr_1m:.2f}")

    if dv_approved and not index_approved:
        if corr_1m is not None and corr_1m < 0.50:
            index_approved = True
            print("🪂 Anti-Gravity Bypass TRIGGERED! Final Status: ✅")
        else:
            print("No Bypass. Final Status: ❌")
else:
    print("Failed to load historical data for correlation calculation.")
