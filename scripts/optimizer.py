import yfinance as yf
import pandas as pd
import numpy as np
import json
import logging
from datetime import datetime, timedelta
import pytz
import sys
import os

from ta.momentum import RSIIndicator

# Kendi fonksiyonlarımızı import edelim
from varant_bot import calculate_heikin_ashi, calculate_srsi, calculate_laguerre_rsi, BIST_STOCKS

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

RESAMPLE_MAP = {
    '30m': '30min',
    '45m': '45min',
    '1h': '60min',
    '2h': '120min',
    '3h': '180min',
    '4h': '240min',
}

def simulate_strategy(df_1d):
    """
    Tıpkı analyze_stock içindeki state machine gibi geçmişe dönük al sat yapar.
    Return: total_trades, winning_trades, total_pnl, last_trade_date
    """
    ha_df = calculate_heikin_ashi(df_1d)
    df_1d = calculate_laguerre_rsi(df_1d)
    df_1d = calculate_srsi(df_1d)
    df_1d['RSI'] = RSIIndicator(close=df_1d['Close'], window=14).rsi()

    ha_green = ha_df['HA_Close'] > ha_df['HA_Open']
    is_alt_fitilsiz = ha_green & (ha_df['HA_Open'] <= ha_df['HA_Low'] * 1.002)
    ha_red = ha_df['HA_Close'] < ha_df['HA_Open']
    is_ust_fitilsiz = ha_red & (ha_df['HA_Open'] >= ha_df['HA_High'] * 0.998)

    srsi_buy_recent = df_1d['SRSI_Buy'].rolling(window=5, min_periods=1).max() > 0
    srsi_sell_recent = df_1d['SRSI_Sell'].rolling(window=5, min_periods=1).max() > 0

    state = 0
    peak_price = np.nan
    entry_price = np.nan
    
    total_trades = 0
    winning_trades = 0
    total_pnl = 0.0
    last_trade_date = None

    for i in range(14, len(df_1d)):
        close = float(df_1d['Close'].iloc[i])
        high = float(df_1d['High'].iloc[i])
        low = float(df_1d['Low'].iloc[i])
        rsi_val = float(df_1d['RSI'].iloc[i])
        lrsi_val = float(df_1d['LRSI'].iloc[i])
        
        c_buy_rec = bool(srsi_buy_recent.iloc[i])
        c_sell_rec = bool(srsi_sell_recent.iloc[i])
        c_alt_fitilsiz = bool(is_alt_fitilsiz.iloc[i])
        c_ust_fitilsiz = bool(is_ust_fitilsiz.iloc[i])
        
        just_exited = False
        pnl = 0.0
        
        if state == 0:
            cond_long = ((rsi_val > 50) and c_buy_rec and (lrsi_val > 0.2) and c_alt_fitilsiz) or (rsi_val >= 70)
            cond_short = ((rsi_val < 50) and c_sell_rec and (lrsi_val < 0.8) and c_ust_fitilsiz) or (rsi_val <= 30)
            if cond_long:
                state = 1
                peak_price = high
                entry_price = close
                last_trade_date = df_1d.index[i]
            elif cond_short:
                state = -1
                peak_price = low
                entry_price = close
                last_trade_date = df_1d.index[i]
                
        elif state == 1:
            peak_price = max(peak_price, high) if not pd.isna(peak_price) else high
            cond_trail = (close <= peak_price * 0.95)
            cond_exit = (c_sell_rec and (lrsi_val < 0.8) and rsi_val < 70) or (rsi_val < 50) or c_ust_fitilsiz
            
            if cond_trail or cond_exit:
                pnl = ((close - entry_price) / entry_price) * 100
                just_exited = True
                
        elif state == -1:
            peak_price = min(peak_price, low) if not pd.isna(peak_price) else low
            cond_trail = (close >= peak_price * 1.05)
            cond_exit = (c_buy_rec and (lrsi_val > 0.2) and rsi_val > 30) or (rsi_val >= 50) or c_alt_fitilsiz
            
            if cond_trail or cond_exit:
                pnl = ((entry_price - close) / entry_price) * 100
                just_exited = True
        
        if just_exited:
            total_trades += 1
            if pnl > 0:
                winning_trades += 1
            total_pnl += pnl
            state = 0
            peak_price = np.nan
            entry_price = np.nan

    # Add open position PNL to total if desired, but we only score finished trades or simply add open PnL.
    if state == 1:
        total_pnl += ((float(df_1d['Close'].iloc[-1]) - entry_price) / entry_price) * 100
        total_trades += 1 # consider it a trade
        if float(df_1d['Close'].iloc[-1]) > entry_price:
            winning_trades += 1
    elif state == -1:
        total_pnl += ((entry_price - float(df_1d['Close'].iloc[-1])) / entry_price) * 100
        total_trades += 1
        if float(df_1d['Close'].iloc[-1]) < entry_price:
            winning_trades += 1

    win_rate = (winning_trades / total_trades) * 100 if total_trades > 0 else 0
    return total_trades, winning_trades, win_rate, total_pnl, last_trade_date

def optimize_all():
    logger.info("Veriler indiriliyor (15m ve 1d)... 60 Günlük")
    
    # Batch download to save time
    tickers = [f"{t}.IS" for t in BIST_STOCKS]
    bulk_15m = yf.download(tickers, period="60d", interval="15m", group_by='ticker', progress=False)
    bulk_1d = yf.download(tickers, period="60d", interval="1d", group_by='ticker', progress=False)
    
    results = {}
    timeframes_config = {}

    cutoff_date = pd.Timestamp.now() - pd.Timedelta(days=14)
    if hasattr(cutoff_date, 'tz_localize') and cutoff_date.tzinfo is not None:
        cutoff_date = cutoff_date.tz_localize(None)

    for idx, tk in enumerate(BIST_STOCKS):
        t_is = f"{tk}.IS"
        logger.info(f"[{idx+1}/{len(BIST_STOCKS)}] {tk} Optimize Ediliyor...")
        
        # Extract individual dataframes
        if len(BIST_STOCKS) > 1:
            try:
                df_15 = bulk_15m[t_is].copy()
                df_d = bulk_1d[t_is].copy()
            except KeyError:
                logger.error(f"{tk} verisi yfinance'tan alınamadı.")
                timeframes_config[tk] = "1h"
                continue
        else:
            df_15 = bulk_15m.copy()
            df_d = bulk_1d.copy()
            
        df_15 = df_15.dropna(subset=['Close'])
        df_d = df_d.dropna(subset=['Close'])
        
        if df_15.empty:
            timeframes_config[tk] = "1h"
            continue

        best_tf = "1h"
        best_win_rate = -1
        best_pnl = -9999

        tf_metrics = {}

        # 1. Resample and Test Intraday Timeframes
        for tf_label, pandas_rule in RESAMPLE_MAP.items():
            first_idx = df_15.index[0]
            # yfinance returns UTC timestamps natively for BIST (06:30 is 09:30 local)
            custom_origin = first_idx.replace(hour=6, minute=30, second=0, microsecond=0)
            df_resampled = df_15.resample(pandas_rule, origin=custom_origin).agg({
                'Open': 'first',
                'High': 'max',
                'Low': 'min',
                'Close': 'last',
                'Volume': 'sum'
            }).dropna(subset=['Close'])
            
            if len(df_resampled) < 20: continue
            
            tt, wt, wr, tpnl, ltd = simulate_strategy(df_resampled)
            tf_metrics[tf_label] = {'trades': tt, 'win_rate': wr, 'pnl': tpnl, 'last_trade': ltd}
            
            ltd_naive = ltd.tz_localize(None) if (ltd and hasattr(ltd, 'tzinfo') and ltd.tzinfo is not None) else ltd
            if ltd_naive and ltd_naive > cutoff_date:
                # Valid candidate
                if wr > best_win_rate or (wr == best_win_rate and tpnl > best_pnl):
                    best_win_rate = wr
                    best_pnl = tpnl
                    best_tf = tf_label
                    
        # 2. Test 1d Timeframe
        if len(df_d) >= 20:
            tt, wt, wr, tpnl, ltd = simulate_strategy(df_d)
            tf_metrics['1d'] = {'trades': tt, 'win_rate': wr, 'pnl': tpnl, 'last_trade': ltd}
            # Only consider 1d if it's exceptionally good or if intraday had no recent trades
            ltd_naive = ltd.tz_localize(None) if (ltd and hasattr(ltd, 'tzinfo') and ltd.tzinfo is not None) else ltd
            if ltd_naive and ltd_naive > cutoff_date:
                if wr > best_win_rate or (wr == best_win_rate and tpnl > best_pnl):
                    best_win_rate = wr
                    best_pnl = tpnl
                    best_tf = '1d'

        # If no timeframe had a trade in last 14 days, fallback to the one with highest win rate overall
        if best_win_rate == -1:
            for tf, m in tf_metrics.items():
                if m['win_rate'] > best_win_rate or (m['win_rate'] == best_win_rate and m['pnl'] > best_pnl):
                    best_win_rate = m['win_rate']
                    best_pnl = m['pnl']
                    best_tf = tf
                    
        # Extreme fallback
        if best_win_rate == -1: best_tf = "1h"

        logger.info(f"   => En İyi: {best_tf} (Win Rate: %{best_win_rate:.1f}, Toplam PnL: %{best_pnl:.1f})")
        timeframes_config[tk] = best_tf

    with open("timeframes_config.json", "w") as f:
        json.dump(timeframes_config, f, indent=4)
        
    logger.info("\n✅ Optimizasyon Tamamlandı! Sonuçlar timeframes_config.json dosyasına kaydedildi.")

if __name__ == "__main__":
    optimize_all()

def optimize_single(ticker):
    logger.info(f"{ticker} Özel Olarak Optimize Ediliyor (İyileştirme)...")
    ticker_is = f"{ticker}.IS"
    bulk_15m = yf.download(ticker_is, period="60d", interval="15m", progress=False)
    bulk_1d = yf.download(ticker_is, period="60d", interval="1d", progress=False)
    
    if isinstance(bulk_15m.columns, pd.MultiIndex): bulk_15m.columns = bulk_15m.columns.droplevel(1)
    if isinstance(bulk_1d.columns, pd.MultiIndex): bulk_1d.columns = bulk_1d.columns.droplevel(1)
    
    df_15 = bulk_15m.dropna(subset=['Close'])
    df_d = bulk_1d.dropna(subset=['Close'])
    
    if df_15.empty: return None

    cutoff_date = pd.Timestamp.now() - pd.Timedelta(days=14)
    if hasattr(cutoff_date, 'tz_localize') and cutoff_date.tzinfo is not None:
        cutoff_date = cutoff_date.tz_localize(None)

    best_tf = None
    best_win_rate = -1
    best_pnl = -9999
    tf_metrics = {}

    for tf_label, pandas_rule in RESAMPLE_MAP.items():
        first_idx = df_15.index[0]
        custom_origin = first_idx.replace(hour=6, minute=30, second=0, microsecond=0)
        df_resampled = df_15.resample(pandas_rule, origin=custom_origin).agg({
            'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'
        }).dropna(subset=['Close'])
        
        if len(df_resampled) < 20: continue
        
        tt, wt, wr, tpnl, ltd = simulate_strategy(df_resampled)
        tf_metrics[tf_label] = {'trades': tt, 'win_rate': wr, 'pnl': tpnl, 'last_trade': ltd}
        
        ltd_naive = ltd.tz_localize(None) if (ltd and hasattr(ltd, 'tzinfo') and ltd.tzinfo is not None) else ltd
        if ltd_naive and ltd_naive > cutoff_date:
            if wr > best_win_rate or (wr == best_win_rate and tpnl > best_pnl):
                best_win_rate = wr
                best_pnl = tpnl
                best_tf = tf_label
                
    if len(df_d) >= 20:
        tt, wt, wr, tpnl, ltd = simulate_strategy(df_d)
        ltd_naive = ltd.tz_localize(None) if (ltd and hasattr(ltd, 'tzinfo') and ltd.tzinfo is not None) else ltd
        if ltd_naive and ltd_naive > cutoff_date:
            if wr > best_win_rate or (wr == best_win_rate and tpnl > best_pnl):
                best_win_rate = wr
                best_pnl = tpnl
                best_tf = '1d'

    if not best_tf:
        for tf, m in tf_metrics.items():
            if m['win_rate'] > best_win_rate or (m['win_rate'] == best_win_rate and m['pnl'] > best_pnl):
                best_win_rate = m['win_rate']
                best_pnl = m['pnl']
                best_tf = tf

    return best_tf

