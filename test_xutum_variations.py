import yfinance as yf

tickers = ["XUTUM.IS", "^XUTUM", "XUTUM", "XUTUM.TI"]

for t in tickers:
    print(f"\n--- Testing {t} ---")
    try:
        data = yf.download(t, period="1mo", progress=False)
        print(f"Buldum! Satır Sayısı: {len(data)}")
        if len(data) > 0:
            print(data.tail(2))
    except Exception as e:
        print(f"Hata: {e}")
