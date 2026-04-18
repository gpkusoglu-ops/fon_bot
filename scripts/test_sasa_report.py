import sys
sys.path.append('/Users/alimacpc/fon/scripts')
from varant_bot import analyze_ticker, check_ha

print("--- analyze_ticker(SASA.IS) ---")
res = analyze_ticker('SASA.IS')
print(f"Colors: {res['colors']}")
print(f"Approved: {res['approved']}")

print("\n--- check_ha logic ---")
dv_approved = res['approved']
idx_analysis = check_ha('XKMYA.IS')
idx_approved = idx_analysis['approved']

print(f"DV Approved Status: {dv_approved}")
print(f"Index (XKMYA) Approved Status: {idx_approved}")
print(f"Index Colors: {idx_analysis['colors']}")
print(f"Overall Report Status: {'✅' if (dv_approved and idx_approved) else '❌'}")
