import sys
import pandas as pd
from varant_bot import analyze_ticker

tickers = [
    'AEFES.IS', 'AKBNK.IS', 'ASELS.IS', 'ASTOR.IS', 'BIMAS.IS', 'EKGYO.IS', 
    'ENKAI.IS', 'EREGL.IS', 'FROTO.IS', 'GARAN.IS', 'GUBRF.IS', 'ISCTR.IS', 
    'KCHOL.IS', 'KRDMD.IS', 'MGROS.IS', 'PETKM.IS', 'PGSUS.IS', 'SAHOL.IS', 
    'SASA.IS', 'SISE.IS', 'TAVHL.IS', 'TCELL.IS', 'THYAO.IS', 'TOASO.IS', 
    'TRGYO.IS', 'TTKOM.IS', 'TUPRS.IS', 'ULKER.IS', 'YKBNK.IS'
]

results = []
for t in tickers:
    res = analyze_ticker(t)
    status = "AL" if res['approved'] else "SAT"
    results.append({
        "Ticker": t.replace('.IS', ''),
        "Status": status,
        "Color": res['colors'],
        "Price": res['last_price']
    })

df = pd.DataFrame(results)
print(df.to_string())

