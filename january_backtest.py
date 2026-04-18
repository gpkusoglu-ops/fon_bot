import sqlite3
import pandas as pd
import yfinance as yf
import warnings
warnings.filterwarnings('ignore')

def get_ha_signals(date_end):
    # Fetch data up to date_end
    # We need a few months of data to calculate HA accurately
    start_date = (pd.to_datetime(date_end) - pd.DateOffset(months=6)).strftime('%Y-%m-%d')
    
    symbols = {'BIST': 'XU100.IS', 'Petrol': 'BZ=F', 'Altın': 'GC=F'}
    signals = {}
    
    for name, ticker in symbols.items():
        try:
            df = yf.download(ticker, start=start_date, end=date_end, interval='1wk', progress=False)
            if df.empty:
                signals[name] = "NÖTR"
                continue
                
            # Flatten columns if multiindex
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.droplevel(1)
                
            df = df.dropna()
            
            # HA Calculation
            ha_df = pd.DataFrame(index=df.index)
            ha_df['HA_Close'] = (df['Open'] + df['High'] + df['Low'] + df['Close']) / 4
            
            ha_df['HA_Open'] = 0.0
            ha_df['HA_Open'].iloc[0] = (df['Open'].iloc[0] + df['Close'].iloc[0]) / 2
            
            for i in range(1, len(df)):
                ha_df['HA_Open'].iloc[i] = (ha_df['HA_Open'].iloc[i-1] + ha_df['HA_Close'].iloc[i-1]) / 2
                
            last_ha_open = ha_df['HA_Open'].iloc[-1]
            last_ha_close = ha_df['HA_Close'].iloc[-1]
            
            if last_ha_close > last_ha_open:
                signals[name] = "AL"
            else:
                signals[name] = "SAT"
        except Exception as e:
            signals[name] = "HATA"
            
    return signals

def get_fund_prices(date_str):
    conn = sqlite3.connect('tefas_history.db')
    funds = ['TLY', 'AES', 'PBR', 'PHE']
    prices = {}
    for f in funds:
        query = f"SELECT price FROM fund_prices WHERE kod = '{f}' AND date <= '{date_str}' ORDER BY date DESC LIMIT 1"
        try:
            val = pd.read_sql_query(query, conn)['price'].iloc[0]
            prices[f] = val
        except:
            prices[f] = None
    return prices

dates = ['2026-01-02', '2026-01-09', '2026-01-16', '2026-01-23', '2026-01-30']

print("--- OCAK 2026 BACKTEST ---")
print("Not: Ocak ayı için Fintables ivme/sharpe lokal veritabanımızda bulunmadığından, eşit ağırlık (Base) + Heikin Ashi AES Çarpanı (2.5x) simülasyonu yapılmıştır.\n")

for i in range(len(dates)-1):
    start_d = dates[i]
    end_d = dates[i+1]
    
    print(f"Hafta {i+1}: {start_d} -> {end_d}")
    
    # 1. Get HA signals on start_d
    # To get signals FOR start_d, we fetch data up to start_d + 1 day to include start_d
    calc_end_date = (pd.to_datetime(start_d) + pd.Timedelta(days=1)).strftime('%Y-%m-%d')
    signals = get_ha_signals(calc_end_date)
    print(f"  [Sinyaller]: BİST={signals['BIST']}, Petrol={signals['Petrol']}, Altın={signals['Altın']}")
    
    # 2. Allocate
    # Base allocations
    w = {'TLY': 1.0, 'PBR': 1.0, 'PHE': 1.0, 'AES': 0.1} # Default AES is low if not AL
    if signals['Petrol'] == 'AL':
        w['AES'] = 2.5 # 2.5x Multiplier
        
    tot = sum(w.values())
    alloc = {k: v/tot for k, v in w.items()}
    
    print(f"  [Dağılım]: TLY=%{alloc['TLY']*100:.1f}, PHE=%{alloc['PHE']*100:.1f}, PBR=%{alloc['PBR']*100:.1f}, AES=%{alloc['AES']*100:.1f}")
    
    # 3. Calculate Returns
    prices_start = get_fund_prices(start_d)
    prices_end = get_fund_prices(end_d)
    
    port_return = 0.0
    fund_returns = {}
    for f in alloc.keys():
        if prices_start[f] and prices_end[f]:
            ret = (prices_end[f] - prices_start[f]) / prices_start[f]
            fund_returns[f] = ret
            port_return += alloc[f] * ret
        else:
            fund_returns[f] = 0.0
            
    print(f"  [Haftalık Fon Getirisi]: TLY=%{fund_returns['TLY']*100:.2f}, PHE=%{fund_returns['PHE']*100:.2f}, PBR=%{fund_returns['PBR']*100:.2f}, AES=%{fund_returns['AES']*100:.2f}")
    print(f"  -> PORTFÖY HAFTALIK KAZANCI: %{port_return*100:.2f}\n")
