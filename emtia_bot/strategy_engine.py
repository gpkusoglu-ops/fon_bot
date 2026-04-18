import pandas as pd
import numpy as np
from datetime import datetime
import json
import os

from ta.momentum import RSIIndicator, StochasticOscillator, AwesomeOscillatorIndicator, WilliamsRIndicator
from ta.trend import ADXIndicator, CCIIndicator, MACD, IchimokuIndicator
from ta.trend import SMAIndicator, EMAIndicator

def load_best_params_cache():
    cache_path = os.path.join(os.path.dirname(__file__), 'best_params_cache.json')
    if os.path.exists(cache_path):
        try:
            with open(cache_path, 'r') as f:
                return json.load(f)
        except: pass
    return {}

def save_best_params_cache(cache):
    cache_path = os.path.join(os.path.dirname(__file__), 'best_params_cache.json')
    class NpEncoder(json.JSONEncoder):
        def default(self, obj):
            import numpy as np
            if isinstance(obj, np.integer): return int(obj)
            if isinstance(obj, np.floating): return float(obj)
            if isinstance(obj, np.ndarray): return obj.tolist()
            return super(NpEncoder, self).default(obj)
    try:
        with open(cache_path, 'w') as f:
            json.dump(cache, f, indent=4, cls=NpEncoder)
    except Exception as e:
        print(f"CACHE SAVE ERROR: {e}")
def get_wma(series, length):
    weights = np.arange(1, length + 1)
    return series.rolling(length).apply(lambda prices: np.dot(prices, weights) / weights.sum(), raw=True)

def get_htf_ha_filter(df):
    if len(df) < 10: return 0
    try:
        delta = df.index[-1] - df.index[-2]
        mins = delta.total_seconds() / 60
        mins_int = int(round(mins))
        
        if mins_int == 1: rule = '5min'
        elif mins_int == 5: rule = '15min'
        elif mins_int == 15: rule = '30min'
        elif mins_int == 30: rule = '45min'
        elif mins_int == 45: rule = '1h'
        elif mins_int == 60: rule = '2h'
        elif mins_int == 120: rule = '4h'
        elif mins_int == 240: rule = '1d'
        else:
            if mins_int < 5: rule = '5min'
            elif mins_int < 15: rule = '15min'
            elif mins_int < 30: rule = '30min'
            elif mins_int < 45: rule = '45min'
            elif mins_int < 60: rule = '1h'
            elif mins_int < 120: rule = '2h'
            elif mins_int < 240: rule = '4h'
            else: rule = '1d'
        
        htf_df = df.resample(rule, label='right', closed='right').agg({
            'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'
        }).dropna()
        
        if len(htf_df) < 2: return 0
        ha_close = (htf_df['Open'] + htf_df['High'] + htf_df['Low'] + htf_df['Close']) / 4
        ha_open = [(htf_df['Open'].iloc[0] + htf_df['Close'].iloc[0]) / 2]
        for i in range(1, len(htf_df)):
            ha_open.append((ha_open[i-1] + ha_close.iloc[i-1]) / 2)
            
        last_open = ha_open[-1]
        last_close = ha_close.iloc[-1]
        
        if last_close > last_open: return 1
        elif last_close < last_open: return -1
        return 0
    except:
        return 0

def calculate_pivots(df):
    """
    Klasik, Fibonacci, Camarilla, Woodie ve DM pivot destek/direnç seviyelerini hesaplar.
    Bir önceki mumun verileri baz alınır.
    """
    if len(df) < 2:
        return {}

    prev_high = df['High'].iloc[-2]
    prev_low = df['Low'].iloc[-2]
    prev_close = df['Close'].iloc[-2]
    prev_open = df['Open'].iloc[-2]
    range_hl = prev_high - prev_low

    # Klasik
    p = (prev_high + prev_low + prev_close) / 3
    classic = {
        'P': p,
        'R1': 2 * p - prev_low, 'S1': 2 * p - prev_high,
        'R2': p + range_hl, 'S2': p - range_hl,
        'R3': p + 2 * range_hl, 'S3': p - 2 * range_hl
    }

    # Fibonacci
    fibo = {
        'P': p,
        'R1': p + 0.382 * range_hl, 'S1': p - 0.382 * range_hl,
        'R2': p + 0.618 * range_hl, 'S2': p - 0.618 * range_hl,
        'R3': p + 1.000 * range_hl, 'S3': p - 1.000 * range_hl
    }

    # Camarilla
    camarilla = {
        'R1': prev_close + range_hl * 1.1 / 12, 'S1': prev_close - range_hl * 1.1 / 12,
        'R2': prev_close + range_hl * 1.1 / 6, 'S2': prev_close - range_hl * 1.1 / 6,
        'R3': prev_close + range_hl * 1.1 / 4, 'S3': prev_close - range_hl * 1.1 / 4,
        'R4': prev_close + range_hl * 1.1 / 2, 'S4': prev_close - range_hl * 1.1 / 2
    }

    # Woodie
    woodie_p = (prev_high + prev_low + 2 * prev_close) / 4
    woodie = {
        'P': woodie_p,
        'R1': 2 * woodie_p - prev_low, 'S1': 2 * woodie_p - prev_high,
        'R2': woodie_p + range_hl, 'S2': woodie_p - range_hl
    }

    # DM (DeMark)
    if prev_close < prev_open: x = prev_high + 2 * prev_low + prev_close
    elif prev_close > prev_open: x = 2 * prev_high + prev_low + prev_close
    else: x = prev_high + prev_low + 2 * prev_close
    
    dm = {
        'P': x / 4,
        'R1': x / 2 - prev_low, 'S1': x / 2 - prev_high
    }

    return {'Klasik': classic, 'Fibonacci': fibo, 'Camarilla': camarilla, 'Woodie': woodie, 'DM': dm}

def calculate_tv_ratings(df, params=None):
    if params is None:
        params = {
            'rsi_len': 14, 'rsi_os': 30, 'rsi_ob': 70,
            'stoch_len': 14, 'stoch_d_len': 3, 'stoch_os': 20, 'stoch_ob': 80,
            'cci_len': 20, 'cci_os': -100, 'cci_ob': 100,
            'adx_len': 14, 'adx_lvl': 25,
            'ao_short': 5, 'ao_long': 34,
            'mom_len': 10,
            'macd_fast': 12, 'macd_slow': 26, 'macd_sig': 9,
            'wr_len': 14, 'wr_os': -80, 'wr_ob': -20,
            'bbp_len': 13
        }
    votes_buy = 0
    votes_sell = 0
    votes_neutral = 0
    
    # Ensure standard column names
    close = df['Close']
    high = df['High']
    low = df['Low']
    # If volume exists, use it for VWMA, else fallback to SMA
    has_volume = 'Volume' in df.columns and df['Volume'].sum() > 0

    osc_buy, osc_sell, osc_neutral = 0, 0, 0

    try:
        # --- OSCILLATORS ---
        # 1. RSI
        rsi = RSIIndicator(close, window=params['rsi_len']).rsi().iloc[-1]
        prev_rsi = RSIIndicator(close, window=params['rsi_len']).rsi().iloc[-2]
        if rsi < params['rsi_os'] and rsi > prev_rsi: osc_buy += 1
        elif rsi > params['rsi_ob'] and rsi < prev_rsi: osc_sell += 1
        else: osc_neutral += 1

        # 2. Stochastic
        stoch = StochasticOscillator(high, low, close, window=params['stoch_len'], smooth_window=params['stoch_d_len'])
        k = stoch.stoch().iloc[-1]
        d = stoch.stoch_signal().iloc[-1]
        if k < params['stoch_os'] and k > d: osc_buy += 1
        elif k > params['stoch_ob'] and k < d: osc_sell += 1
        else: osc_neutral += 1

        # 3. CCI
        cci = CCIIndicator(high, low, close, window=params['cci_len']).cci().iloc[-1]
        if cci < params['cci_os']: osc_buy += 1
        elif cci > params['cci_ob']: osc_sell += 1
        else: osc_neutral += 1

        # 4. ADX
        adx_ind = ADXIndicator(high, low, close, window=params['adx_len'])
        adx = adx_ind.adx().iloc[-1]
        pdi = adx_ind.adx_pos().iloc[-1]
        mdi = adx_ind.adx_neg().iloc[-1]
        if adx > params['adx_lvl'] and pdi > mdi: osc_buy += 1
        elif adx > params['adx_lvl'] and mdi > pdi: osc_sell += 1
        else: osc_neutral += 1

        # 5. Awesome Oscillator
        ao = AwesomeOscillatorIndicator(high, low, window1=params['ao_short'], window2=params['ao_long']).awesome_oscillator().iloc[-1]
        if ao > 0: osc_buy += 1
        elif ao < 0: osc_sell += 1
        else: osc_neutral += 1

        # 6. Momentum
        mom = (close - close.shift(params['mom_len'])).iloc[-1]
        if mom > 0: osc_buy += 1
        elif mom < 0: osc_sell += 1
        else: osc_neutral += 1

        # 7. MACD
        macd_ind = MACD(close, window_slow=params['macd_slow'], window_fast=params['macd_fast'], window_sign=params['macd_sig'])
        macd = macd_ind.macd().iloc[-1]
        signal = macd_ind.macd_signal().iloc[-1]
        if macd > signal: osc_buy += 1
        elif macd < signal: osc_sell += 1
        else: osc_neutral += 1

        # 8. Williams %R
        wr = WilliamsRIndicator(high, low, close, lbp=params['wr_len']).williams_r().iloc[-1]
        if wr < params['wr_os']: osc_buy += 1
        elif wr > params['wr_ob']: osc_sell += 1
        else: osc_neutral += 1

        # 9. Bull Bear Power (approx: EMA13 of (High-EMA13) + EMA13 of (Low-EMA13) > 0)
        ema_bbp = EMAIndicator(close, window=params['bbp_len']).ema_indicator()
        bull_power = high - ema_bbp
        bear_power = low - ema_bbp
        bbp = (bull_power + bear_power).iloc[-1]
        if bbp > 0: osc_buy += 1
        elif bbp < 0: osc_sell += 1
        else: osc_neutral += 1



    except Exception as e:
        print(f"Error classifying TV ratings: {e}")

    total_osc = osc_buy + osc_sell + osc_neutral

    if total_osc == 0: 
        return 0.0, "NEUTRAL"

    # KURAL: Kimin oyu çoksa o kazanır, eşitlerse Nötr.
    if osc_buy > osc_sell:
        osc_rating = 1
    elif osc_sell > osc_buy:
        osc_rating = -1
    else:
        osc_rating = 0

    # HTF Heikin Ashi Kontrolü
    htf_color = get_htf_ha_filter(df)

    if osc_rating == 1: # BUY
        if htf_color == 1: # Üst zaman dilimi de YÜKSELİŞTE ise onay ver
            rating = "BUY"
            numeric_rating = 1.0
        else:
            rating = "NEUTRAL"
            numeric_rating = 0.0
            
    elif osc_rating == -1: # SELL
        if htf_color == -1: # Üst zaman dilimi de DÜŞÜŞTE ise onay ver
            rating = "SELL"
            numeric_rating = -1.0
        else:
            rating = "NEUTRAL"
            numeric_rating = 0.0
    else:
        rating = "NEUTRAL"
        numeric_rating = 0.0

    return numeric_rating, rating

def get_historical_tv_signals(df):
    """
    Tarihsel testler için her barın sinyalini (1, 0, -1) hesaplar.
    Hızlı olması açısından basitleştirilmiş bir vektörel mantık kurar.
    """
    signals = np.zeros(len(df))
    close = df['Close']
    
    # Sadece belli başlı MA'lar ve MACD ile hızlı bir backtest sinyali oluşturulur 
    # (Aksi halde tüm veri kümesinde her bir satırı for döngüsüyle geçmek yavaştır).
    # Orijinal TV Ratings "tarihsel optimizasyon" içermediği için bu kısım performansı ölçmek içindir.
    
    sma50 = SMAIndicator(close, window=50).sma_indicator()
    sma200 = SMAIndicator(close, window=200).sma_indicator()
    macd_ind = MACD(close)
    macd = macd_ind.macd()
    macd_sig = macd_ind.macd_signal()
    
    buy_cond = (close > sma50) & (sma50 > sma200) & (macd > macd_sig)
    sell_cond = (close < sma50) & (sma50 < sma200) & (macd < macd_sig)
    
    signals[buy_cond] = 1
    signals[sell_cond] = -1
    
    return signals

def run_vectorized_backtest(cache, p, N, closes, df_index, return_rating=False):
    import numpy as np

    buy = np.zeros(N)
    sell = np.zeros(N)
    
    rsi = cache[f'rsi_{p["rsi_len"]}']
    rsi_prev = cache[f'rsi_prev_{p["rsi_len"]}']
    buy += np.where((rsi < p['rsi_os']) & (rsi > rsi_prev), 1, 0)
    sell += np.where((rsi > p['rsi_ob']) & (rsi < rsi_prev), 1, 0)
    
    k = cache[f'stoch_k_{p["stoch_len"]}']
    d = cache[f'stoch_d_{p["stoch_len"]}']
    buy += np.where((k < p['stoch_os']) & (k > d), 1, 0)
    sell += np.where((k > p['stoch_ob']) & (k < d), 1, 0)
    
    cci = cache[f'cci_{p["cci_len"]}']
    buy += np.where(cci < p['cci_os'], 1, 0)
    sell += np.where(cci > p['cci_ob'], 1, 0)
    
    adx = cache['adx']
    pdi = cache['pdi']
    mdi = cache['mdi']
    buy += np.where((adx > p['adx_lvl']) & (pdi > mdi), 1, 0)
    sell += np.where((adx > p['adx_lvl']) & (mdi > pdi), 1, 0)
    
    ao = cache[f'ao_{p["ao_short"]}']
    buy += np.where(ao > 0, 1, 0)
    sell += np.where(ao < 0, 1, 0)
    
    mom = cache[f'mom_{p["mom_len"]}']
    buy += np.where(mom > 0, 1, 0)
    sell += np.where(mom < 0, 1, 0)
    
    macd = cache[f'macd_{p["macd_fast"]}']
    sig = cache[f'macd_sig_{p["macd_fast"]}']
    buy += np.where(macd > sig, 1, 0)
    sell += np.where(macd < sig, 1, 0)
    
    wr = cache['wr']
    buy += np.where(wr < p['wr_os'], 1, 0)
    sell += np.where(wr > p['wr_ob'], 1, 0)
    
    rating = np.where(buy > sell, 1, np.where(sell > buy, -1, 0))
    
    trade_indices = np.where(rating != 0)[0]
    if len(trade_indices) == 0:
        return (rating, -9999) if return_rating else -9999
        
    last_trade_time = df_index[trade_indices[-1]]
    if (df_index[-1] - last_trade_time).total_seconds() > 3 * 24 * 3600:
        return (rating, -9999) if return_rating else -9999
        
    rating_nonzero = rating[trade_indices]
    changes = np.concatenate(([True], rating_nonzero[1:] != rating_nonzero[:-1]))
    exec_indices = trade_indices[changes]
    exec_directions = rating_nonzero[changes]
    
    if len(exec_indices) < 2:
        return (rating, -9999) if return_rating else -9999
        
    entry_prices = closes[exec_indices[:-1]]
    exit_prices = closes[exec_indices[1:]]
    directions = exec_directions[:-1]
    
    trades = ((exit_prices - entry_prices) / entry_prices) * directions - 0.0010
    
    # KURAL 1: Aşırı uyum (overfit) engellemek için minimum 3 işlem şartı
    if len(trades) < 3:
        return (rating, -9999) if return_rating else -9999
        
    # KURAL 2: Win Streak DEVAM EDİYOR OLMALI (Son kapanan işlem kesinlikle kârlı olmalı)
    if trades[-1] <= 0:
        return (rating, -9999) if return_rating else -9999
        
    wins = np.sum(trades > 0)
    win_rate = (wins / len(trades) * 100)
    
    # KURAL 3: Sadece tek bir devasa işlemle kârlı çıkan %27 başarımlı setupları engelle
    if win_rate < 40.0:
        return (rating, -9999) if return_rating else -9999
            
    gross_pf = np.sum(trades[trades > 0])
    gross_loss = np.abs(np.sum(trades[trades < 0]))
    pf_val = (gross_pf / gross_loss) if gross_loss > 0 else 99.99
    
    # KURAL 4: Profit Factor çok zayıfsa pas geç (Güvenli matematiksel kâr istikrarı: >= 1.20)
    if pf_val < 1.2:
        return (rating, -9999) if return_rating else -9999
            
    returns = cache['returns']
    strategy_returns = returns * rating
    
    cum_returns = np.cumprod(1 + strategy_returns)
    running_max = np.maximum.accumulate(cum_returns)
    with np.errstate(divide='ignore', invalid='ignore'):
        drawdown = np.where(running_max > 0, (cum_returns - running_max) / running_max, 0)
    max_dd = np.min(drawdown) * 100
    
    # Maksimum düşüş çok abartıysa (örn -%10) pas geç
    if max_dd < -10.0:
        return (rating, -9999) if return_rating else -9999
        
    total_ret = np.exp(np.log1p(strategy_returns).sum()) - 1
    
    # KURAL 5: Puanlama = Net Kâr x Profit Factor. Böylelikle sadece en yüksek kârı aramayacak, 
    # aynı zamanda kârın istikrarlı (high PF) olarak üretildiğinden emin olacak.
    score = total_ret * pf_val
    
    return (rating, score) if return_rating else score

def find_best_parameters(df, progress_callback=None):
    from itertools import product
    import numpy as np
    from ta.momentum import RSIIndicator, StochasticOscillator, AwesomeOscillatorIndicator, WilliamsRIndicator
    from ta.trend import CCIIndicator, ADXIndicator, MACD
    
    rsi_lens = [5, 7, 10, 14, 21, 28]
    cci_lens = [7, 10, 14, 20, 30, 40]
    stoch_lens = [5, 7, 10, 14, 21]
    macd_fasts = [3, 5, 8, 12, 17, 24]
    rsi_bounds = [(30, 70), (25, 75), (20, 80), (15, 85), (10, 90)] # (os, ob)
    stoch_bounds = [(25, 75), (20, 80), (15, 85), (10, 90)]
    cci_bounds = [(-100, 100), (-150, 150), (-200, 200)]
    adx_lvls = [20, 25, 30]
    momentums = [5, 10, 14, 20]
    ao_shorts = [3, 5, 10, 15]
    
    best_return = -9999
    best_params = None
    
    c = df['Close']
    h = df['High']
    l = df['Low']
    cache = {'returns': c.pct_change().fillna(0).shift(-1).fillna(0).values}
    
    for r in rsi_lens:
        rsi = RSIIndicator(c, window=r).rsi().values
        cache[f'rsi_{r}'] = rsi
        rsi_p = np.roll(rsi, 1)
        rsi_p[0] = np.nan
        cache[f'rsi_prev_{r}'] = rsi_p
        
    for cc in cci_lens:
        cache[f'cci_{cc}'] = CCIIndicator(h, l, c, window=cc).cci().values
        
    for s in stoch_lens:
        stoch = StochasticOscillator(h, l, c, window=s, smooth_window=3)
        cache[f'stoch_k_{s}'] = stoch.stoch().values
        cache[f'stoch_d_{s}'] = stoch.stoch_signal().values
        
    for mf in macd_fasts:
        macd_ind = MACD(c, window_slow=mf+14, window_fast=mf, window_sign=9)
        cache[f'macd_{mf}'] = macd_ind.macd().values
        cache[f'macd_sig_{mf}'] = macd_ind.macd_signal().values
        
    adx_ind = ADXIndicator(h, l, c, window=14)
    cache['adx'] = adx_ind.adx().values
    cache['pdi'] = adx_ind.adx_pos().values
    cache['mdi'] = adx_ind.adx_neg().values
    
    for mom in momentums:
        cache[f'mom_{mom}'] = (c - c.shift(mom)).values
        
    for ao in ao_shorts:
        cache[f'ao_{ao}'] = AwesomeOscillatorIndicator(h, l, window1=ao, window2=34).awesome_oscillator().values
        
    cache['wr'] = WilliamsRIndicator(h, l, c, lbp=14).williams_r().values
    
    N = len(df)
    closes = c.values
    df_index = df.index
    
    combinations = list(product(rsi_lens, cci_lens, stoch_lens, macd_fasts, rsi_bounds, stoch_bounds, cci_bounds, adx_lvls, momentums, ao_shorts))
    total_combinations = len(combinations)
    
    for idx, (r_len, c_len, s_len, m_fast, r_b, s_b, c_b, adx_l, mom_l, ao_s) in enumerate(combinations):
        if progress_callback and idx % 250000 == 0 and idx > 0:
            progress_callback(idx, total_combinations)
            
        p = {
            'rsi_len': r_len, 'rsi_os': r_b[0], 'rsi_ob': r_b[1],
            'stoch_len': s_len, 'stoch_d_len': 3, 'stoch_os': s_b[0], 'stoch_ob': s_b[1],
            'cci_len': c_len, 'cci_os': c_b[0], 'cci_ob': c_b[1],
            'adx_len': 14, 'adx_lvl': adx_l,
            'ao_short': ao_s, 'ao_long': 34,
            'mom_len': mom_l,
            'macd_fast': m_fast, 'macd_slow': m_fast * 2, 'macd_sig': 9,
            'wr_len': 14, 'wr_os': -80, 'wr_ob': -20,
            'bbp_len': 13
        }
        ret = run_vectorized_backtest(cache, p, N, closes, df_index, return_rating=False)
        if ret > best_return:
            best_return = ret
            best_params = p
    return best_params

def optimize_and_analyze(df, params=None, symbol_tf=None, force_optimize=False, progress_callback=None):
    # NOTE: TV Ratings refer to standard oscillator lengths, but can be customized with params.
    if df.empty or len(df) < 50:
        return {'signal': 'WAIT', 'close': 0.0, 'ha_color': 'Blue', 'tv_rating': 'NEUTRAL'}

    try:
        current_close = df['Close'].iloc[-1]
        
        # 1. PARAMETRE OPTIMİZASYONU (Sadece df yeterli uzunluktaysa)
        best_params = None
        
        if symbol_tf and not force_optimize:
            cache = load_best_params_cache()
            if symbol_tf in cache:
                best_params = cache[symbol_tf]
                if isinstance(best_params, dict) and 'best_params' in best_params:
                    best_params = best_params['best_params']
                
        if best_params is None and force_optimize:
            optim_res = find_best_parameters(df, progress_callback) if len(df) > 100 else None
            if optim_res:
                best_params = optim_res
                if symbol_tf:
                    cache = load_best_params_cache()
                    cache[symbol_tf] = best_params
                    save_best_params_cache(cache)
        
        if best_params is None:
            return {
                'signal': 'WAIT',
                'close': df['Close'].iloc[-1],
                'best_sensitivity': 0,
                'best_atr_period': 0,
                'cumulative_return_est': -999,
                'pf': 0.0,
                'max_dd_200': 0.0,
                'total_trades': 0,
                'win_rate': 0.0,
                'win_streak': 0,
                'active_streak_est': 0,
                'streak_days': 0,
                'tv_rating': 'UYGUN PARAMETRE YOK 🚫',
                'best_params': None,
                'pivots': {},
                'start_date': 'N/A'
            }
            
        # Sinyalleri hesapla
        numeric_rating, str_rating = calculate_tv_ratings(df, params=best_params)
        pivots = calculate_pivots(df)
        # Eğer STRONG_BUY veya BUY ise => WAIT veya BUY yakacağız Telegram için.
        # Biz bunu sadece son duruma göre yapacağız.
        
        last_idx = len(df) - 1
        
        # Tarihsel pozisyonlar (İstatistikler için basitleştirilmiş TV stratejisi)
        # Sadece LONG pozisyonları takip edelim.
        if best_params:
            import numpy as np
            from ta.momentum import RSIIndicator, StochasticOscillator, AwesomeOscillatorIndicator, WilliamsRIndicator
            from ta.trend import CCIIndicator, ADXIndicator, MACD
            
            c_s = df['Close']
            h_s = df['High']
            l_s = df['Low']
            cache_s = {'returns': c_s.pct_change().fillna(0).shift(-1).fillna(0).values}
            
            r = best_params['rsi_len']
            rsi = RSIIndicator(c_s, window=r).rsi().values
            cache_s[f'rsi_{r}'] = rsi
            rsi_p = np.roll(rsi, 1)
            rsi_p[0] = np.nan
            cache_s[f'rsi_prev_{r}'] = rsi_p
            
            cc = best_params['cci_len']
            cache_s[f'cci_{cc}'] = CCIIndicator(h_s, l_s, c_s, window=cc).cci().values
            
            s = best_params['stoch_len']
            stoch = StochasticOscillator(h_s, l_s, c_s, window=s, smooth_window=3)
            cache_s[f'stoch_k_{s}'] = stoch.stoch().values
            cache_s[f'stoch_d_{s}'] = stoch.stoch_signal().values
            
            mf = best_params['macd_fast']
            macd_ind = MACD(c_s, window_slow=mf+14, window_fast=mf, window_sign=9)
            cache_s[f'macd_{mf}'] = macd_ind.macd().values
            cache_s[f'macd_sig_{mf}'] = macd_ind.macd_signal().values
            
            adx_ind = ADXIndicator(h_s, l_s, c_s, window=14)
            cache_s['adx'] = adx_ind.adx().values
            cache_s['pdi'] = adx_ind.adx_pos().values
            cache_s['mdi'] = adx_ind.adx_neg().values
            
            mom = best_params['mom_len']
            cache_s[f'mom_{mom}'] = (c_s - c_s.shift(mom)).values
            
            ao = best_params['ao_short']
            cache_s[f'ao_{ao}'] = AwesomeOscillatorIndicator(h_s, l_s, window1=ao, window2=34).awesome_oscillator().values
            
            cache_s['wr'] = WilliamsRIndicator(h_s, l_s, c_s, lbp=14).williams_r().values
            
            raw_signals, _ = run_vectorized_backtest(cache_s, best_params, len(df), c_s.values, df.index, return_rating=True)
        else:
            raw_signals = get_historical_tv_signals(df)
            
        pos = np.zeros(len(df))
        current_p = 0
        for i in range(len(raw_signals)):
            if raw_signals[i] == 1:
                current_p = 1
            elif raw_signals[i] == -1:
                current_p = -1 # FIX: Strategy was originally long only, now it tracks short too!
            pos[i] = current_p
            
        returns = df['Close'].pct_change()
        pos_series = pd.Series(pos, index=df.index)
        strategy_returns = returns * pos_series.shift(1)
        
        cum_returns = (1 + strategy_returns.fillna(0)).cumprod()
        running_max = cum_returns.cummax()
        drawdown = (cum_returns - running_max) / running_max
        max_dd = drawdown.min() * 100
        
        cumulative_return = (cum_returns.iloc[-1] - 1)
        
        # Gerçek Trade Simülasyonu
        trades = []
        entry = 0
        c_pos = 0
        for i in range(1, len(pos)):
            if pos[i] != pos[i-1]:
                if c_pos == 1:
                    # Çıkış puanı (Long)
                    profit = (df['Close'].iloc[i] - entry) / entry - 0.0010 # Piyasa Emri Round-trip
                    trades.append(profit)
                elif c_pos == -1:
                    # Çıkış puanı (Short)
                    profit = (entry - df['Close'].iloc[i]) / entry - 0.0010 # Piyasa Emri Round-trip
                    trades.append(profit)
                c_pos = pos[i]
                entry = df['Close'].iloc[i]
                
        wins = sum(1 for t in trades if t > 0)
        win_rate = (wins / len(trades) * 100) if trades else 0.0
        
        win_streak = 0
        lose_streak_backtest = 0
        if trades:
            last_trade_is_win = (trades[-1] > 0)
            for t in reversed(trades):
                if last_trade_is_win and t > 0: 
                    win_streak += 1
                elif not last_trade_is_win and t <= 0:
                    lose_streak_backtest += 1
                else: 
                    break
        
        gross_pf = sum([t for t in trades if t > 0])
        gross_loss = abs(sum([t for t in trades if t < 0]))
        pf = (gross_pf / gross_loss) if gross_loss > 0 else 99.99
        
        # Sinyal mantığı:
        # Güncel rating STRONG_BUY veya BUY ise ve bir önceki pos=0 ise BUY
        # Rating NEUTRAL veya SELL veya STRONG_SELL ve önceki pos=1 ise CLOSE_LONG
        prev_pos = pos[last_idx - 1]
        
        signal = "WAIT"
        
        final_rating = str_rating # Assuming result_rating refers to str_rating

        if final_rating == "BUY":
            if prev_pos == 1:
                signal = "HOLD_LONG"
            elif prev_pos == -1:
                signal = "BUY"
            else:
                signal = "BUY"
                
        elif final_rating == "SELL":
            if prev_pos == -1:
                signal = "HOLD_SHORT"
            elif prev_pos == 1:
                signal = "SELL"
            else:
                signal = "SELL"
                
        else: # NEUTRAL
            if prev_pos == 1:
                signal = "HOLD_LONG"
            elif prev_pos == -1:
                signal = "HOLD_SHORT"
            else:
                signal = "WAIT"
                
        open_trade_info = None
        if prev_pos != 0:
            entry_idx = last_idx - 1
            while entry_idx > 0 and pos[entry_idx - 1] == prev_pos:
                entry_idx -= 1
                
            entry_time = df.index[entry_idx]
            entry_price = df['Close'].iloc[entry_idx]
            current_price = df['Close'].iloc[last_idx]
            
            if prev_pos == 1:
                current_profit_pct = (current_price - entry_price) / entry_price * 100
                lowest_since_entry = df['Low'].iloc[entry_idx:].min()
                max_dd_pct = (lowest_since_entry - entry_price) / entry_price * 100
                max_dd_pct = min(0.0, max_dd_pct)
                highest_since_entry = df['High'].iloc[entry_idx:].max()
                max_profit_pct = max(0.0, (highest_since_entry - entry_price) / entry_price * 100)
            else:
                current_profit_pct = (entry_price - current_price) / entry_price * 100
                highest_since_entry = df['High'].iloc[entry_idx:].max()
                max_dd_pct = (entry_price - highest_since_entry) / entry_price * 100
                max_dd_pct = min(0.0, max_dd_pct)
                lowest_since_entry = df['Low'].iloc[entry_idx:].min()
                max_profit_pct = max(0.0, (entry_price - lowest_since_entry) / entry_price * 100)
            
            close_reason = "STRATEGY"
            if final_rating == "NEUTRAL":
                close_reason = "STRATEGY (Nötr Sinyal)"
            elif prev_pos == 1 and final_rating in ["SELL", "STRONG_SELL"]:
                close_reason = "STRATEGY (Aşağı Kesti)"
            elif prev_pos == -1 and final_rating in ["BUY", "STRONG_BUY"]:
                close_reason = "STRATEGY (Yukarı Kesti)"

            if signal in ["HOLD_LONG", "HOLD_SHORT"]:
                if current_profit_pct <= -3.0:
                    signal = "CLOSE_LONG" if signal == "HOLD_LONG" else "CLOSE_SHORT"
                    close_reason = "STOP_LOSS"
                elif max_profit_pct >= 1.5 and current_profit_pct <= (max_profit_pct / 2.0):
                    signal = "CLOSE_LONG" if signal == "HOLD_LONG" else "CLOSE_SHORT"
                    close_reason = "TRAILING_STOP_50PCT"
            
            entry_time_str = entry_time.strftime('%Y-%m-%d %H:%M') if hasattr(entry_time, 'strftime') else str(entry_time)
            open_trade_info = {
                'entry_time': entry_time_str,
                'entry_price': entry_price,
                'current_profit_pct': current_profit_pct,
                'max_dd_pct': max_dd_pct,
                'max_profit_pct': max_profit_pct,
                'close_reason': close_reason
            }

        return {
            "signal": signal,
            "close": df['Close'].iloc[last_idx],
            "ha_color": "Green" if numeric_rating > 0 else "Red",
            "best_sensitivity": 0,
            "best_atr_period": 0,
            "cumulative_return_est": cumulative_return,
            "active_streak_est": 0,
            "trailing_stop": 0,
            "atr": 0,
            "streak_days": 0,
            "open_trade_info": open_trade_info,
            "pf": pf,
            "win_streak": win_streak,
            "lose_streak_backtest": lose_streak_backtest,
            "start_date": str(df.index[0].date()) if hasattr(df.index[0], 'date') else str(df.index[0])[0:10],
            "max_dd_200": max_dd,
            "total_trades": len(trades),
            "win_rate": win_rate,
            "tv_rating": str_rating,
            "best_params": best_params,
            "pivots": pivots
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Engine analyze error: {e}")
        return {
            "signal": "WAIT", "close": df['Close'].iloc[-1] if not df.empty else 0,
            "ha_color": "Red", "best_sensitivity": 0, "best_atr_period": 0,
            "cumulative_return_est": 0, "active_streak_est": 0, "trailing_stop": 0,
            "atr": 0, "streak_days": 0, "open_trade_info": None, "pf": 0,
            "max_dd_200": 0, "total_trades": 0, "win_rate": 0, "tv_rating": "ERROR",
            "pivots": {}
        }
