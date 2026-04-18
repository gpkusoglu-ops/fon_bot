import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta

def get_daily_pine_signal(ticker):
    """
    Downloads 1D data for the target ticker and evaluates the custom PineScript strategy.
    Returns: (is_long_valid, message)
    """
    df = yf.download(ticker, period="60d", interval="1d", progress=False, auto_adjust=False)
    if "Adj Close" in df.columns:
        if isinstance(df.columns, pd.MultiIndex):
            df_price = pd.DataFrame({
                "Open": df["Open"][ticker] if ticker in df["Open"] else df["Open"].iloc[:, 0],
                "High": df["High"][ticker] if ticker in df["High"] else df["High"].iloc[:, 0],
                "Low": df["Low"][ticker] if ticker in df["Low"] else df["Low"].iloc[:, 0],
                "Close": df["Adj Close"][ticker] if ticker in df["Adj Close"] else df["Adj Close"].iloc[:, 0]
            })
        else:
            df_price = df[['Open', 'High', 'Low', 'Adj Close']].copy()
            df_price.rename(columns={'Adj Close': 'Close'}, inplace=True)
    else:
        if isinstance(df.columns, pd.MultiIndex):
             df_price = pd.DataFrame({
                "Open": df["Open"][ticker] if ticker in df["Open"] else df["Open"].iloc[:, 0],
                "High": df["High"][ticker] if ticker in df["High"] else df["High"].iloc[:, 0],
                "Low": df["Low"][ticker] if ticker in df["Low"] else df["Low"].iloc[:, 0],
                "Close": df["Close"][ticker] if ticker in df["Close"] else df["Close"].iloc[:, 0]
            })
        else:
            df_price = df[['Open', 'High', 'Low', 'Close']].copy()
            
    return _evaluate_pine_logic(df_price)

def _evaluate_pine_logic(df_price):
    df_price = df_price.dropna()
    if len(df_price) < 50:
        return False, "Not enough data"

    opens = df_price['Open'].values
    highs = df_price['High'].values
    lows = df_price['Low'].values
    closes = df_price['Close'].values
    length = len(opens)

    ha_close = (opens + highs + lows + closes) / 4.0
    ha_open = np.zeros(length)
    ha_open[0] = (opens[0] + closes[0]) / 2.0
    for i in range(1, length):
        ha_open[i] = (ha_open[i-1] + ha_close[i-1]) / 2.0

    ha_high = np.maximum(highs, np.maximum(ha_open, ha_close))
    ha_low = np.minimum(lows, np.minimum(ha_open, ha_close))

    is_green_ha = ha_close > ha_open
    is_red_ha = ha_close < ha_open

    is_alt_fitilsiz_yesil = is_green_ha & (ha_open <= ha_low * 1.002)
    is_ust_fitilsiz_kirmizi = is_red_ha & (ha_open >= ha_high * 0.998)

    fe_length = 13
    highest_high = pd.Series(ha_high).rolling(fe_length).max().values
    lowest_low = pd.Series(ha_low).rolling(fe_length).min().values
    v = highest_high - lowest_low
    v = np.where(v == 0, 0.0001, v)

    tr1 = ha_high - ha_low
    tr2 = np.abs(ha_high - np.roll(ha_close, 1))
    tr3 = np.abs(ha_low - np.roll(ha_close, 1))
    tr2[0] = 0; tr3[0] = 0
    tr = np.maximum(tr1, np.maximum(tr2, tr3))
    sum_tr = pd.Series(tr).rolling(fe_length).sum().values

    sum_tr = np.where(np.isnan(sum_tr) | (sum_tr <= 0), 0.0001, sum_tr)

    d = (np.log(sum_tr) - np.log(v)) / np.log(fe_length)
    dynamic_alpha = np.exp(-4.6 * (d - 1))
    alpha = np.clip(dynamic_alpha, 0.01, 0.99)
    alpha = np.where(np.isnan(alpha), 0.5, alpha)

    l0 = np.zeros(length)
    l1 = np.zeros(length)
    l2 = np.zeros(length)
    l3 = np.zeros(length)
    
    for i in range(1, length):
        a = alpha[i]
        c = ha_close[i]
        l0[i] = (1 - a) * l0[i-1] + a * c
        l1[i] = -a * l0[i] + l0[i-1] + (1 - a) * l1[i-1]
        l2[i] = -a * l1[i] + l1[i-1] + (1 - a) * l2[i-1]
        l3[i] = -a * l2[i] + l2[i-1] + (1 - a) * l3[i-1]

    cu = np.where(l0 > l1, l0 - l1, 0) + np.where(l1 > l2, l1 - l2, 0) + np.where(l2 > l3, l2 - l3, 0)
    cd = np.where(l1 > l0, l1 - l0, 0) + np.where(l2 > l1, l2 - l1, 0) + np.where(l3 > l2, l3 - l2, 0)
    den = cu + cd
    lrsi = np.where(den != 0, cu / den, 0)

    delta = np.diff(ha_close)
    delta = np.insert(delta, 0, 0)
    up = np.where(delta > 0, delta, 0)
    down = np.where(delta < 0, -delta, 0)
    
    rsi_period = 14
    roll_up = np.zeros_like(ha_close)
    roll_down = np.zeros_like(ha_close)
    roll_up[rsi_period] = np.mean(up[1:rsi_period+1])
    roll_down[rsi_period] = np.mean(down[1:rsi_period+1])
    for i in range(rsi_period+1, length):
        roll_up[i] = (roll_up[i-1] * (rsi_period - 1) + up[i]) / rsi_period
        roll_down[i] = (roll_down[i-1] * (rsi_period - 1) + down[i]) / rsi_period
        
    rs = np.divide(roll_up, roll_down, out=np.zeros_like(roll_up), where=roll_down!=0)
    rsi_val = 100.0 - (100.0 / (1.0 + rs))
    rsi_val[:rsi_period] = np.nan

    stoch_len = 14
    smooth_k = 3
    smooth_d = 3
    rsi_low = pd.Series(rsi_val).rolling(stoch_len).min().values
    rsi_high = pd.Series(rsi_val).rolling(stoch_len).max().values
    
    stoch_rsi = 100 * (rsi_val - rsi_low) / np.maximum(1e-5, (rsi_high - rsi_low))
    k = pd.Series(stoch_rsi).rolling(smooth_k).mean().values
    d_val = pd.Series(k).rolling(smooth_d).mean().values
    
    k_prev = np.roll(k, 1); k_prev[0] = np.nan
    d_prev = np.roll(d_val, 1); d_prev[0] = np.nan
    
    stoch_cross_up = (k > d_val) & (k_prev <= d_prev)
    stoch_cross_down = (k < d_val) & (k_prev >= d_prev)
    
    srsi_buy_cross = stoch_cross_up & (k_prev < 30)
    srsi_sell_cross = stoch_cross_down & (k_prev > 70)
    
    def barssince(cond, length):
        out = np.zeros(length, dtype=bool)
        last_seen = -999
        for i in range(length):
            if cond[i]:
                last_seen = i
            out[i] = (i - last_seen) <= 5
        return out
        
    srsi_buy_recent = barssince(srsi_buy_cross, length)
    srsi_sell_recent = barssince(srsi_sell_cross, length)
    
    lrsi_valid_buy = lrsi > 0.2
    lrsi_valid_sell = lrsi < 0.8
    
    cond_long_entry = ((rsi_val > 50) & srsi_buy_recent & lrsi_valid_buy & is_alt_fitilsiz_yesil) | (rsi_val >= 70)
    cond_short_entry = ((rsi_val < 50) & srsi_sell_recent & lrsi_valid_sell & is_ust_fitilsiz_kirmizi) | (rsi_val <= 30)
    
    state = 0
    hedge_state = 0
    peak_price = np.nan
    dip_price = np.nan
    bars_in_trade = 0
    
    final_is_long = False
    
    for i in range(length):
        if np.isnan(ha_close[i]): continue
        
        cond_le = cond_long_entry[i]
        cond_se = cond_short_entry[i]
        rsi = rsi_val[i]
        c_down = stoch_cross_down[i]
        c_up = stoch_cross_up[i]
        
        cond_hedge_put = (rsi < 70) and (rsi > 50) and c_down
        cond_hedge_call = (rsi > 30) and (rsi < 50) and c_up
        
        cond_exit_long = (srsi_sell_recent[i] and lrsi_valid_sell[i] and rsi < 70) or (rsi < 50) or is_ust_fitilsiz_kirmizi[i]
        cond_exit_short = (srsi_buy_recent[i] and lrsi_valid_buy[i] and rsi > 30) or (rsi >= 50) or is_alt_fitilsiz_yesil[i]
        
        signal_exit_trend = False
        signal_exit_trail = False

        if state == 0:
            bars_in_trade = 0
            if cond_le:
                state = 1
                bars_in_trade = 1
                peak_price = ha_high[i]
                dip_price = ha_low[i]
            elif cond_se:
                state = -1
                bars_in_trade = 1
                peak_price = ha_low[i]
                dip_price = ha_high[i]
                
        elif state == 1:
            bars_in_trade += 1
            peak_price = max(peak_price if not np.isnan(peak_price) else ha_high[i], ha_high[i])
            dip_price = min(dip_price if not np.isnan(dip_price) else ha_low[i], ha_low[i])
            cond_trail_long = (ha_close[i] <= peak_price * 0.95)
            
            if hedge_state == 0 and cond_hedge_put:
                hedge_state = 1
            if hedge_state == 1 and c_up:
                hedge_state = 0
                
            if cond_trail_long:
                state = 0
                hedge_state = 0
                peak_price = np.nan
                dip_price = np.nan
                signal_exit_trail = True
            elif cond_exit_long:
                state = 0
                hedge_state = 0
                peak_price = np.nan
                dip_price = np.nan
                signal_exit_trend = True
                
        elif state == -1:
            bars_in_trade += 1
            peak_price = min(peak_price if not np.isnan(peak_price) else ha_low[i], ha_low[i])
            dip_price = max(dip_price if not np.isnan(dip_price) else ha_high[i], ha_high[i])
            cond_trail_short = (ha_close[i] >= peak_price * 1.05)
            
            if hedge_state == 0 and cond_hedge_call:
                hedge_state = -1
            if hedge_state == -1 and c_down:
                hedge_state = 0
                
            if cond_trail_short:
                state = 0
                hedge_state = 0
                peak_price = np.nan
                dip_price = np.nan
            elif cond_exit_short:
                state = 0
                hedge_state = 0
                peak_price = np.nan
                dip_price = np.nan
                
        if i == length - 1:
            final_is_long = (state == 1)
            
            hd_text = " (+PUT Koruması)" if hedge_state == 1 else ""
            if final_is_long:
                msg = f"🟢 LONG{hd_text} (RSI: {rsi_val[i]:.1f} | Strateji: {bars_in_trade}G)"
            else:
                if signal_exit_trail:
                    msg = f"🚨 ÇIKIŞ YAPILDI (%5 İz Süren STOP Vuruldu) (RSI: {rsi_val[i]:.1f})"
                elif signal_exit_trend:
                    msg = f"⚠️ TREND BİTİŞİ (Heikin Ashi & StochRSI Çöktü!) (RSI: {rsi_val[i]:.1f})"
                elif state == -1:
                    msg = f"🔴 SHORT (Strateji Aşağı Basıyor) (RSI: {rsi_val[i]:.1f})"
                else:
                    msg = f"⚪ NÖTR (Giriş Şartları Sağlanmıyor) (RSI: {rsi_val[i]:.1f})"
            return final_is_long, msg
            
    return False, "Veri Hatası"

def get_bulk_pine_signals(tickers_list):
    """
    Downloads 1D data for ALL target tickers in one bulk request to avoid API bans,
    then evaluates the custom PineScript strategy locally.
    Returns: dict {ticker: (is_long_valid, message)}
    """
    if not tickers_list:
        return {}
        
    print(f"🌲 PineScript Toplu Sorgu: {len(tickers_list)} sembol için yFinance bulk download başlatıldı...")
    df_raw = yf.download(tickers_list, period="60d", interval="1d", progress=False, auto_adjust=False)
    
    results = {}
    
    # Check if multi-index (i.e. >1 tickers)
    if isinstance(df_raw.columns, pd.MultiIndex):
        for ticker in tickers_list:
            if ticker not in df_raw.columns.levels[1]:
                results[ticker] = (False, "Not found in DL")
                continue
            
            try:
                df_price = pd.DataFrame({
                    "Open": df_raw["Open"][ticker] if ticker in df_raw["Open"] else np.nan,
                    "High": df_raw["High"][ticker] if ticker in df_raw["High"] else np.nan,
                    "Low": df_raw["Low"][ticker] if ticker in df_raw["Low"] else np.nan,
                    "Close": df_raw["Adj Close"][ticker] if 'Adj Close' in df_raw.columns and ticker in df_raw["Adj Close"] else (df_raw["Close"][ticker] if 'Close' in df_raw.columns and ticker in df_raw["Close"] else np.nan)
                })
                # Check for completely empty dataframe for this ticker
                if df_price.isnull().all().all():
                     results[ticker] = (False, "Not enough data")
                     continue
                results[ticker] = _evaluate_pine_logic(df_price)
            except Exception as e:
                results[ticker] = (False, f"Hata: {str(e)}")
    else:
        # Single ticker case
        ticker = tickers_list[0]
        try:
            df_price = pd.DataFrame({
                "Open": df_raw["Open"],
                "High": df_raw["High"],
                "Low": df_raw["Low"],
                "Close": df_raw["Adj Close"] if "Adj Close" in df_raw.columns else df_raw["Close"]
            })
            results[ticker] = _evaluate_pine_logic(df_price)
        except Exception as e:
            results[ticker] = (False, f"Hata: {str(e)}")
            
    return results

# Calling logic for single
def get_daily_pine_signal_internal(df_price):
    return _evaluate_pine_logic(df_price)

if __name__ == "__main__":
    import sys
    test_tkr = sys.argv[1] if len(sys.argv) > 1 else "AAPL"
    status, msg = get_daily_pine_signal(test_tkr)
    print(f"[{test_tkr}] -> Status: {status} | Msg: {msg}")
