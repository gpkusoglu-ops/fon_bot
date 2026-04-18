import urllib.request
import re

def get_all_us_etfs():
    try:
        req = urllib.request.Request('ftp://ftp.nasdaqtrader.com/symboldirectory/nasdaqtraded.txt')
        with urllib.request.urlopen(req) as response:
            data = response.read().decode('utf-8').split('\n')
        
        etf_tickers = []
        for line in data:
            cols = line.split('|')
            # Column indices: 
            # 0: Nasdaq Traded
            # 1: Symbol
            # 2: Security Name
            # 5: ETF (Y/N)
            # 7: Test Issue (Y/N)
            if len(cols) > 7 and cols[5] == 'Y' and cols[7] == 'N':
                sym = cols[1].strip()
                # Exclude weird symbols
                if re.match(r'^[A-Z]+$', sym):
                    etf_tickers.append(sym)
        return list(set(etf_tickers))
    except Exception as e:
        print("Mega liste cekilirken hata:", e)
        return []

if __name__ == '__main__':
    all_etfs = get_all_us_etfs()
    print(f"Buldum: {len(all_etfs)}")
