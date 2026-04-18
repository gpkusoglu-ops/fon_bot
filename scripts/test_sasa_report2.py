import sys
sys.path.append('/Users/alimacpc/fon/scripts')
from varant_bot import analyze_ticker

res_sasa = analyze_ticker('SASA.IS')
res_xkmya = analyze_ticker('XKMYA.IS')

print(f"SASA Colors: {res_sasa['colors']}, Approved: {res_sasa['approved']}")
print(f"XKMYA Colors: {res_xkmya['colors']}, Approved: {res_xkmya['approved']}")
print(f"Overall Report: {'✅' if (res_sasa['approved'] and res_xkmya['approved']) else '❌'}")
