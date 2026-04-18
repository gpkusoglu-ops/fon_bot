import sys
sys.path.append(".")
import pandas as pd
from scripts.tefas_fon_secici import calculate_macro_correlation, load_fund_data

df = load_fund_data()

# Known energy/oil/commodity related funds
test_funds = ["AES", "TGE", "GZM", "IPE", "ZJL"]

print(f"Comparing 30-day Pearson Correlation with BZ=F (Petrol)\n")
results = []
for f in test_funds:
    res = calculate_macro_correlation(f, "Karma")
    if res:
        corr, sym = res
        results.append((f, corr))
    else:
        print(f"Failed to fetch {f}")

# Sort by highest correlation
results.sort(key=lambda x: x[1], reverse=True)

for i, (f, c) in enumerate(results):
    print(f"{i+1}. {f}: %{c*100:.2f} Uyum")
