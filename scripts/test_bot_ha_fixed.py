import sys
# Adjust path if needed
sys.path.append('/Users/alimacpc/fon/scripts')
from varant_bot import analyze_ticker

res = analyze_ticker('FROTO.IS')
print("FROTO Final Verification:")
print(f"Is Approved (AL): {res['approved']}")
print(f"Colors: {res['colors']}")
print(f"Price used: {res['last_price']:.2f}")

