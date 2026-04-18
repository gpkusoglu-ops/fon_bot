import json
import sys
import pandas as pd
sys.path.append(".")
from scripts.tefas_fon_secici import load_fund_data, load_json, get_scaled_value, calculate_macro_correlation

df = load_fund_data()

# Test the correlation directly first
fund = "AES"
print(f"Testing correlation for {fund}...")
res = calculate_macro_correlation(fund, "Karma")
if res:
    print(f"Result: {res[0]*100:.2f}% with {res[1]}")
else:
    print("Correlation returned None")

# Let's see the specific Row for AES
r = df[df["Kod"] == fund]
if not r.empty:
    r = r.iloc[0]
    mdd = get_scaled_value(r.get("max_drawdown_1ay_pct", 0))
    risk_level = " 🔴 (Yüksek Risk)" if mdd < -5.0 else " 🟡 (Orta Risk)" if mdd < -2.5 else ""
    msg = f"▪️ Max Düşüş (1 Ay): %{mdd:.2f}{risk_level}\n"
    
    corr_data = calculate_macro_correlation(fund, r.get("Şemsiye", ""))
    if corr_data:
        corr_val, b_sym = corr_data
        b_name = {"BZ=F":"Petrol", "GC=F":"Altın", "SI=F":"Gümüş", "^IXIC":"Nasdaq", "^GSPC":"S&P500"}.get(b_sym, "BİST100")
        if pd.notna(corr_val) and not pd.isna(corr_val):
            c_pct = corr_val * 100
            c_icon = "🟢" if c_pct > 70 else ("🟡" if c_pct > 40 else "🔴")
            msg += f"▪️ Makro Uyum (1 Ay): %{c_pct:.1f} Korelasyon ({b_name} vs {fund}) {c_icon}\n"
    print("\n--- Output Preview ---")
    print(msg)
