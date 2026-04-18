import ccxt
import pandas as pd
import numpy as np
from itertools import product
import time
from ta.momentum import RSIIndicator, StochasticOscillator, AwesomeOscillatorIndicator, WilliamsRIndicator
from ta.trend import CCIIndicator, ADXIndicator, MACD
import warnings
warnings.filterwarnings('ignore')

def fetch_data(symbol='GC=F', timeframe='1h', limit=1000):
    import yfinance as yf
    print(f"[{symbol}] {timeframe} verisi çekiliyor (Max 60 gün)...")
    data = yf.download(symbol, period="60d", interval=timeframe, progress=False)
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)
    df = data[['Open', 'High', 'Low', 'Close', 'Volume']].dropna()
    df.reset_index(inplace=True)
    return df
    df['Timestamp'] = pd.to_datetime(df['Timestamp'], unit='ms')
    return df

def run_vectorized_backtest(df, p):
    """
    Parametre grid (p) verisini alıp vektörel olarak taranır (çok hızlıdır).
    """
    c = df['Close']
    h = df['High']
    l = df['Low']
    
    buy = np.zeros(len(df))
    sell = np.zeros(len(df))
    
    # 1. RSI
    rsi = RSIIndicator(c, window=p['rsi_len']).rsi()
    rsi_prev = rsi.shift(1)
    buy += np.where((rsi < p['rsi_os']) & (rsi > rsi_prev), 1, 0)
    sell += np.where((rsi > p['rsi_ob']) & (rsi < rsi_prev), 1, 0)
    
    # 2. Stochastic
    stoch = StochasticOscillator(h, l, c, window=p['stoch_len'], smooth_window=p['stoch_d_len'])
    k = stoch.stoch()
    d = stoch.stoch_signal()
    buy += np.where((k < p['stoch_os']) & (k > d), 1, 0)
    sell += np.where((k > p['stoch_ob']) & (k < d), 1, 0)
    
    # 3. CCI
    cci = CCIIndicator(h, l, c, window=p['cci_len']).cci()
    buy += np.where(cci < p['cci_os'], 1, 0)
    sell += np.where(cci > p['cci_ob'], 1, 0)
    
    # 4. ADX
    adx_ind = ADXIndicator(h, l, c, window=p['adx_len'])
    adx = adx_ind.adx()
    pdi = adx_ind.adx_pos()
    mdi = adx_ind.adx_neg()
    buy += np.where((adx > p['adx_lvl']) & (pdi > mdi), 1, 0)
    sell += np.where((adx > p['adx_lvl']) & (mdi > pdi), 1, 0)
    
    # 5. Awesome Oscillator
    ao = AwesomeOscillatorIndicator(h, l, window1=p['ao_short'], window2=p['ao_long']).awesome_oscillator()
    buy += np.where(ao > 0, 1, 0)
    sell += np.where(ao < 0, 1, 0)
    
    # 6. Momentum
    mom = c - c.shift(p['mom_len'])
    buy += np.where(mom > 0, 1, 0)
    sell += np.where(mom < 0, 1, 0)
    
    # 7. MACD
    macd_ind = MACD(c, window_slow=p['macd_slow'], window_fast=p['macd_fast'], window_sign=p['macd_sig'])
    macd = macd_ind.macd()
    sig = macd_ind.macd_signal()
    buy += np.where(macd > sig, 1, 0)
    sell += np.where(macd < sig, 1, 0)
    
    # 8. Williams %R
    wr = WilliamsRIndicator(h, l, c, lbp=p['wr_len']).williams_r()
    buy += np.where(wr < p['wr_os'], 1, 0)
    sell += np.where(wr > p['wr_ob'], 1, 0)
    
    # Yön bulma
    rating = np.where(buy > sell, 1, np.where(sell > buy, -1, 0))
    
    # Getiri hesaplama (pozisyon yönü * bir sonraki mumun kapanış yüzde değişimi)
    returns = c.pct_change().shift(-1)
    strategy_returns = returns * rating
    
    # Toplam kümülatif getiri
    cumulative_return = np.exp(np.log1p(strategy_returns).sum()) - 1
    return cumulative_return

def optimize():
    df = fetch_data('GC=F', '1h')
    
    print("\n--- Optimizasyon Başlıyor ---")
    # Taranacak Parametre Izgarası (Grid)
    # İstediğiniz kombinasyonları buraya ekleyebilirsiniz:
    rsi_lens = [10, 14, 21]
    cci_lens = [14, 20, 30]
    stoch_lens = [10, 14, 21]
    macd_fasts = [8, 12, 16]
    
    best_return = -9999
    best_params = None
    
    combinations = list(product(rsi_lens, cci_lens, stoch_lens, macd_fasts))
    total_combinations = len(combinations)
    
    start_time = time.time()
    
    for idx, (r_len, c_len, s_len, m_fast) in enumerate(combinations):
        # Parametre setini doldur, geri kalanlar default
        p = {
            'rsi_len': r_len, 'rsi_os': 30, 'rsi_ob': 70,
            'stoch_len': s_len, 'stoch_d_len': 3, 'stoch_os': 20, 'stoch_ob': 80,
            'cci_len': c_len, 'cci_os': -100, 'cci_ob': 100,
            'adx_len': 14, 'adx_lvl': 25,
            'ao_short': 5, 'ao_long': 34,
            'mom_len': 10,
            'macd_fast': m_fast, 'macd_slow': m_fast * 2, 'macd_sig': 9,
            'wr_len': 14, 'wr_os': -80, 'wr_ob': -20,
            'bbp_len': 13
        }
        
        ret = run_vectorized_backtest(df, p)
        
        if ret > best_return:
            best_return = ret
            best_params = p
            print(f"[{idx+1}/{total_combinations}] Yeni En İyi Getiri! %{ret*100:.2f} (RSI:{r_len}, CCI:{c_len}, Stoch:{s_len}, MACD:{m_fast})")
            
    print(f"\n--- Optimizasyon Tamamlandı ({time.time() - start_time:.2f} saniye) ---")
    print(f"🎯 En İyi Kâr: %{best_return*100:.2f}")
    print("🏆 En İyi Parametreler:")
    for key, val in best_params.items():
        print(f"  {key}: {val}")

if __name__ == '__main__':
    optimize()
