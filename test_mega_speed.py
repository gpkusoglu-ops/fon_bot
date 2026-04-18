import urllib.request
import re
import yfinance as yf
import time

def get_all_us_etfs():
    req = urllib.request.Request('ftp://ftp.nasdaqtrader.com/symboldirectory/nasdaqtraded.txt')
    with urllib.request.urlopen(req) as response:
        data = response.read().decode('utf-8').split('\n')
    
    etf_tickers = []
    for line in data:
        cols = line.split('|')
        if len(cols) > 7 and cols[5] == 'Y' and cols[7] == 'N':
            sym = cols[1].strip()
            if re.match(r'^[A-Z]+$', sym):
                etf_tickers.append(sym)
    return list(set(etf_tickers))

if __name__ == '__main__':
    t0 = time.time()
    tickers = get_all_us_etfs()
    print(f"FTP Cekildi: {len(tickers)} adet. Süre: {time.time()-t0:.2f}s")
    
    t1 = time.time()
    df = yf.download(tickers[:500], period="6mo", progress=False, threads=5)
    print(f"Yfinance Inme Suresi: {time.time()-t1:.2f}s")
    print(f"Sekil: {df.shape}")
