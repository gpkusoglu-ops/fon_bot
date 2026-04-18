import sys
sys.path.append('/Users/alimacpc/fon/scripts')
from varant_bot import analyze_ticker

for idx in ['XMESY.IS', 'XILTM.IS']:
    print(f"Testing {idx}...")
    res = analyze_ticker(idx)
    if res['colors'] == '⬛⬛':
        print(f"FAILED: {idx} returned empty data.")
    else:
        print(f"SUCCESS: {idx} colors {res['colors']}, approved={res['approved']}")

