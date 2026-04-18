import os
import time
import requests
import logging
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import yfinance as yf
from ta.momentum import RSIIndicator
import os
import json
import pytz
from ta.trend import MACD
from ta.volatility import BollingerBands

import asyncio
from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = os.getenv("VARANT_BOT_TOKEN", "8387064649:AAHXEUGXar_UiOQTBpt4HNc69RpsQutdE7w")
CHAT_ID = os.getenv("VARANT_CHAT_ID", "-5046934200") # Fallback for background jobs and auto-scans


RESAMPLE_MAP = {
    '30m': '30min',
    '45m': '45min',
    '1h': '60min',
    '2h': '120min',
    '3h': '180min',
    '4h': '240min',
}

BIST_STOCKS = [
    'XU030', # BIST30 Endeksi
    'AKBNK', 'GARAN', 'ISCTR', 'YKBNK', 
    'THYAO', 'PGSUS', 'TAVHL', 
    'KCHOL', 'SAHOL', 
    'AEFES', 'ASELS', 'ASTOR', 'BIMAS', 'EKGYO', 'ENKAI', 
    'EREGL', 'FROTO', 'GUBRF', 'KRDMD', 'MGROS', 'PETKM', 
    'SASA',  'SISE',  'TCELL', 'TOASO', 'TRGYO', 'TTKOM', 
    'TUPRS', 'ULKER'
]

def calculate_laguerre_rsi(df, gamma=0.2, use_fractal_energy=True, fe_length=13):
    df_temp = df.copy()
    alpha = pd.Series(gamma, index=df_temp.index)
    if use_fractal_energy:
        v = df_temp['High'].rolling(fe_length).max() - df_temp['Low'].rolling(fe_length).min()
        v = v.replace(0, np.nan)
        hl = df_temp['High'] - df_temp['Low']
        hc = (df_temp['High'] - df_temp['Close'].shift(1)).abs()
        lc = (df_temp['Low'] - df_temp['Close'].shift(1)).abs()
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        sum_tr = tr.rolling(fe_length).sum()
        d = (np.log(sum_tr) - np.log(v)) / np.log(fe_length)
        dynamic_alpha = np.clip(np.exp(-4.6 * (d - 1)), 0.01, 0.99)
        alpha = dynamic_alpha.fillna(gamma)

    L0, L1, L2, L3 = np.zeros(len(df_temp)), np.zeros(len(df_temp)), np.zeros(len(df_temp)), np.zeros(len(df_temp))
    close_vals = df_temp['Close'].values
    alpha_vals = alpha.values
    for i in range(1, len(df_temp)):
        a = alpha_vals[i]
        L0[i] = (1 - a) * L0[i-1] + a * close_vals[i]
        L1[i] = -a * L0[i] + L0[i-1] + (1 - a) * L1[i-1]
        L2[i] = -a * L1[i] + L1[i-1] + (1 - a) * L2[i-1]
        L3[i] = -a * L2[i] + L2[i-1] + (1 - a) * L3[i-1]
        
    CU = np.zeros(len(df_temp))
    CD = np.zeros(len(df_temp))
    for i in range(len(df_temp)):
        CU[i] = (L0[i] - L1[i] if L0[i] > L1[i] else 0) + (L1[i] - L2[i] if L1[i] > L2[i] else 0) + (L2[i] - L3[i] if L2[i] > L3[i] else 0)
        CD[i] = (L1[i] - L0[i] if L1[i] > L0[i] else 0) + (L2[i] - L1[i] if L2[i] > L1[i] else 0) + (L3[i] - L2[i] if L3[i] > L2[i] else 0)

    lrsi = np.where(CU + CD != 0, CU / (CU + CD), 0)
    df_temp['LRSI'] = lrsi
    df_temp['LRSI_Buy'] = (df_temp['LRSI'] > 0.2) & (df_temp['LRSI'].shift(1) <= 0.2)
    df_temp['LRSI_Sell'] = (df_temp['LRSI'] < 0.8) & (df_temp['LRSI'].shift(1) >= 0.8)
    return df_temp

def calculate_srsi(df, rsi_length=14, stoch_length=14, smooth_k=3, smooth_d=3):
    df_temp = df.copy()
    delta = df_temp['Close'].diff()
    gain = delta.clip(lower=0).ewm(alpha=1/rsi_length, min_periods=rsi_length).mean()
    loss = -delta.clip(upper=0).ewm(alpha=1/rsi_length, min_periods=rsi_length).mean()
    rs = gain / loss
    rsi_true = 100 - (100 / (1 + rs))
    rsi_lowest = rsi_true.rolling(window=stoch_length).min()
    rsi_highest = rsi_true.rolling(window=stoch_length).max()
    stoch_rsi = 100 * (rsi_true - rsi_lowest) / (rsi_highest - rsi_lowest)
    
    df_temp['SRSI_K'] = stoch_rsi.rolling(window=smooth_k).mean()
    df_temp['SRSI_D'] = df_temp['SRSI_K'].rolling(window=smooth_d).mean()
    
    # Basit kesişimler (Tüm seviyeler için Hedge kapat/aç vs)
    df_temp['Stoch_Cross_Up'] = (df_temp['SRSI_K'] > df_temp['SRSI_D']) & (df_temp['SRSI_K'].shift(1) <= df_temp['SRSI_D'].shift(1))
    df_temp['Stoch_Cross_Down'] = (df_temp['SRSI_K'] < df_temp['SRSI_D']) & (df_temp['SRSI_K'].shift(1) >= df_temp['SRSI_D'].shift(1))
    
    # Giriş (Ekstrem) Kesişimleri
    df_temp['SRSI_Buy'] = df_temp['Stoch_Cross_Up'] & (df_temp['SRSI_K'].shift(1) < 30)
    df_temp['SRSI_Sell'] = df_temp['Stoch_Cross_Down'] & (df_temp['SRSI_K'].shift(1) > 70)
    return df_temp

def calculate_heikin_ashi(df):
    """Verilen standart yfinance DataFrame'ine Heikin Ashi mumlarını ekler."""
    ha_df = df.copy()
    ha_df['HA_Close'] = (df['Open'] + df['High'] + df['Low'] + df['Close']) / 4
    
    ha_open = [0.0] * len(df)
    ha_open[0] = (df['Open'].iloc[0] + df['Close'].iloc[0]) / 2
    ha_close_vals = ha_df['HA_Close'].values
    
    for i in range(1, len(df)):
        ha_open[i] = (ha_open[i-1] + ha_close_vals[i-1]) / 2
        
    ha_df['HA_Open'] = ha_open
    ha_df['HA_High'] = ha_df[['High', 'HA_Open', 'HA_Close']].max(axis=1)
    ha_df['HA_Low'] = ha_df[['Low', 'HA_Open', 'HA_Close']].min(axis=1)
    ha_df['HA_Trend'] = np.where(ha_df['HA_Close'] > ha_df['HA_Open'], 'GREEN', 'RED')
    return ha_df

def get_trend_age(ha_df):
    trends = ha_df['HA_Trend'].tolist()
    if not trends: return 0, 'UNKNOWN'
    current_color = trends[-1]
    count = 0
    for t in reversed(trends):
        if t == current_color: count += 1
        else: break
    return count, current_color

def analyze_stock(ticker, tf='1h'):
    symbol = f"{ticker}.IS"
    try:
        import yfinance as yf
        import pandas as pd
        import numpy as np
        from ta.momentum import RSIIndicator
        
        # Determine period based on interval to guarantee enough bars
        # For 1d, 60d is 60 bars. For 1h, 60d is around 480 bars.
        fetch_period = "120d" if tf == "1d" else "60d"
        
        df_1d = yf.download(symbol, period=fetch_period, interval=tf, progress=False)
        if df_1d.empty: return None
        if isinstance(df_1d.columns, pd.MultiIndex): df_1d.columns = df_1d.columns.droplevel(1)
        df_1d = df_1d.dropna(subset=['Close', 'Open', 'High', 'Low'])
        if df_1d.empty: return None
        
        # --- MULTI-TIMEFRAME (MTF) ALIGNMENT ---
        mtf_green_valid = True
        mtf_red_valid = True
        
        if tf == '1h':
            df_daily = yf.download(symbol, period="60d", interval="1d", progress=False)
            if not df_daily.empty:
                if isinstance(df_daily.columns, pd.MultiIndex): df_daily.columns = df_daily.columns.droplevel(1)
                df_daily = df_daily.dropna(subset=['Close', 'Open', 'High', 'Low'])
                if not df_daily.empty:
                    ha_daily = calculate_heikin_ashi(df_daily)
                    last_daily_trend = ha_daily['HA_Trend'].iloc[-1]
                    
                    mtf_green_valid = (last_daily_trend == 'GREEN')
                    mtf_red_valid = (last_daily_trend == 'RED')
        # ---------------------------------------
        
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
        
        consecutive_losses = 0
        state = 0
        hedge_state = 0
        peak_price = np.nan
        dip_price = np.nan
        entry_price = np.nan
        
        pos_type = None
        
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
            
            stoch_down = bool(df_1d['Stoch_Cross_Down'].iloc[i])
            stoch_up = bool(df_1d['Stoch_Cross_Up'].iloc[i])
            
            prev_state = state
            just_exited = None
            
            if state == 0:
                cond_long = (((rsi_val > 50) and c_buy_rec and (lrsi_val > 0.2) and c_alt_fitilsiz) or (rsi_val >= 70)) and mtf_green_valid
                cond_short = (((rsi_val < 50) and c_sell_rec and (lrsi_val < 0.8) and c_ust_fitilsiz) or (rsi_val <= 30)) and mtf_red_valid
                if cond_long:
                    state = 1
                    peak_price = high
                    dip_price = low
                    entry_price = close
                elif cond_short:
                    state = -1
                    peak_price = low
                    dip_price = high
                    entry_price = close
                    
            elif state == 1:
                peak_price = max(peak_price, high) if not pd.isna(peak_price) else high
                dip_price = min(dip_price, low) if not pd.isna(dip_price) else low
                cond_trail = (close <= peak_price * 0.95)
                cond_exit = (c_sell_rec and (lrsi_val < 0.8) and rsi_val < 70) or (rsi_val < 50) or c_ust_fitilsiz
                
                if cond_trail:
                    just_exited = 'LONG_TRAIL'
                    state = 0
                elif cond_exit:
                    just_exited = 'LONG_EXIT'
                    state = 0
                else:
                    if (50 < rsi_val < 70) and stoch_down: hedge_state = 1
                    elif (50 < rsi_val < 70) and stoch_up: hedge_state = 0
                    
            elif state == -1:
                peak_price = min(peak_price, low) if not pd.isna(peak_price) else low
                dip_price = max(dip_price, high) if not pd.isna(dip_price) else high
                cond_trail = (close >= peak_price * 1.05)
                cond_exit = (c_buy_rec and (lrsi_val > 0.2) and rsi_val > 30) or (rsi_val >= 50) or c_alt_fitilsiz
                
                if cond_trail:
                    just_exited = 'SHORT_TRAIL'
                    state = 0
                elif cond_exit:
                    just_exited = 'SHORT_EXIT'
                    state = 0
                else:
                    if (30 < rsi_val < 50) and stoch_up: hedge_state = -1
                    elif (30 < rsi_val < 50) and stoch_down: hedge_state = 0
            
            if state == 0 and just_exited:
                pos_type = just_exited
                _pnl = ((close - entry_price) / entry_price) * 100 if 'LONG' in just_exited else ((entry_price - close) / entry_price) * 100
                if _pnl < 0:
                    consecutive_losses += 1
                else:
                    consecutive_losses = 0
                if i == len(df_1d) - 1:
                    last_peak = peak_price
                    last_dip = dip_price
                    last_entry = entry_price
            else:
                if state == 1: pos_type = 'LONG_HEDGE' if hedge_state == 1 else 'LONG'
                elif state == -1: pos_type = 'SHORT_HEDGE' if hedge_state == -1 else 'SHORT'
                else: pos_type = None
            
            if state == 0:
                hedge_state = 0
                peak_price = np.nan
                dip_price = np.nan
                entry_price = np.nan
                
        if not pos_type: return None
        
        current_pnl = 0.0
        peak_pnl = 0.0
        dip_pnl = 0.0
        last_price = float(df_1d['Close'].iloc[-1])
        
        if pos_type in ['LONG', 'LONG_HEDGE'] and not pd.isna(entry_price):
            current_pnl = ((last_price - entry_price) / entry_price) * 100
            peak_pnl = ((peak_price - entry_price) / entry_price) * 100
            dip_pnl = ((dip_price - entry_price) / entry_price) * 100
        elif pos_type in ['SHORT', 'SHORT_HEDGE'] and not pd.isna(entry_price):
            current_pnl = ((entry_price - last_price) / entry_price) * 100
            peak_pnl = ((entry_price - peak_price) / entry_price) * 100
            dip_pnl = ((entry_price - dip_price) / entry_price) * 100
        elif pos_type in ['LONG_TRAIL', 'LONG_EXIT'] and not pd.isna(last_entry):
            current_pnl = ((last_price - last_entry) / last_entry) * 100
            peak_pnl = ((last_peak - last_entry) / last_entry) * 100
            dip_pnl = ((last_dip - last_entry) / last_entry) * 100
        elif pos_type in ['SHORT_TRAIL', 'SHORT_EXIT'] and not pd.isna(last_entry):
            current_pnl = ((last_entry - last_price) / last_entry) * 100
            peak_pnl = ((last_entry - last_peak) / last_entry) * 100
            dip_pnl = ((last_entry - last_dip) / last_entry) * 100
            
        return {
            'ticker': ticker, 'tf': tf, 
            'price': last_price, 
            'rsi_1d': float(df_1d['RSI'].iloc[-1]),
            'lrsi': float(df_1d['LRSI'].iloc[-1]),
            'pos_type': pos_type,
            'pnl': current_pnl,
            'peak_pnl': peak_pnl,
            'dip_pnl': dip_pnl
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return None
        if isinstance(df_1d.columns, pd.MultiIndex): df_1d.columns = df_1d.columns.droplevel(1)
        df_1d = df_1d.dropna(subset=['Close', 'Open', 'High', 'Low'])
        if df_1d.empty: return None
        
        ha_df = calculate_heikin_ashi(df_1d)
        df_1d = calculate_laguerre_rsi(df_1d)
        df_1d = calculate_srsi(df_1d)
        
        rsi_1d_series = RSIIndicator(close=df_1d['Close'], window=14).rsi()
        df_1d['RSI'] = rsi_1d_series

        last_idx = -1
        last_price = float(df_1d['Close'].iloc[last_idx])
        curr_rsi = float(df_1d['RSI'].iloc[last_idx])
        
        ha_open = float(ha_df['HA_Open'].iloc[last_idx])
        ha_close = float(ha_df['HA_Close'].iloc[last_idx])
        ha_low = float(ha_df['HA_Low'].iloc[last_idx])
        ha_high = float(ha_df['HA_High'].iloc[last_idx])
        
        is_green_ha = ha_close > ha_open
        is_alt_fitilsiz_yesil = is_green_ha and (ha_open <= ha_low * 1.002) 
        is_red_ha = ha_close < ha_open
        is_ust_fitilsiz_kirmizi = is_red_ha and (ha_open >= ha_high * 0.998)

        srsi_buy_recent = df_1d['SRSI_Buy'].iloc[-5:].any()
        lrsi_valid = float(df_1d['LRSI'].iloc[last_idx]) > 0.2
        
        srsi_sell_recent = df_1d['SRSI_Sell'].iloc[-5:].any()
        lrsi_sell_valid = float(df_1d['LRSI'].iloc[last_idx]) < 0.8
        
        stoch_cross_down_exact = bool(df_1d['Stoch_Cross_Down'].iloc[last_idx])
        stoch_cross_up_exact = bool(df_1d['Stoch_Cross_Up'].iloc[last_idx])
        
        # Trailing Stop (%5 Zirveden VEYA Dipten Dönüş)
        trend_age, current_color = get_trend_age(ha_df)
        is_trailing_stop_long = False
        is_trailing_stop_short = False
        
        entry_price = float(df_1d['Close'].iloc[-trend_age]) if trend_age > 0 else last_price
        current_pnl = 0.0
        peak_pnl = 0.0
        
        if current_color == 'GREEN' and trend_age > 0:
            peak_price = float(df_1d['High'].iloc[-trend_age:].max())
            current_pnl = ((last_price - entry_price) / entry_price) * 100
            peak_pnl = ((peak_price - entry_price) / entry_price) * 100
            dip_pnl = ((dip_price - entry_price) / entry_price) * 100
            if last_price <= peak_price * 0.95:
                is_trailing_stop_long = True
        elif current_color == 'RED' and trend_age > 0:
            peak_price_short = float(df_1d['Low'].iloc[-trend_age:].min())
            current_pnl = ((entry_price - last_price) / entry_price) * 100
            peak_pnl = ((entry_price - peak_price_short) / entry_price) * 100
            if last_price >= peak_price_short * 1.05:
                is_trailing_stop_short = True
                
        position_type = None

        # -- LONG SENARYOLARI --
        if (((curr_rsi > 50) and srsi_buy_recent and lrsi_valid and is_alt_fitilsiz_yesil) or (curr_rsi >= 70)) and mtf_green_valid:
            position_type = 'LONG'
        # Düzeltmede HEDGE AÇ
        elif (50 < curr_rsi < 70) and stoch_cross_down_exact:
            position_type = 'LONG_HEDGE'
        # Düzeltme BİTTİ, HEDGE YAPILANDAN ÇIK YA DA YOLA DEVAM ET
        elif (50 < curr_rsi < 70) and stoch_cross_up_exact:
            position_type = 'LONG_HEDGE_CLOSE'
        elif is_trailing_stop_long:
            position_type = 'LONG_TRAIL'
        elif (srsi_sell_recent and lrsi_sell_valid and curr_rsi < 70) or (curr_rsi < 50) or is_ust_fitilsiz_kirmizi:
            position_type = 'LONG_EXIT'

        # -- SHORT SENARYOLARI --
        if not position_type:
            if (((curr_rsi < 50) and srsi_sell_recent and not lrsi_valid and is_ust_fitilsiz_kirmizi) or (curr_rsi <= 30)) and mtf_red_valid:
                position_type = 'SHORT'
            # Aşağı trendde yukarı tepki: Hedge Call
            elif (30 < curr_rsi < 50) and stoch_cross_up_exact:
                position_type = 'SHORT_HEDGE'
            # Tepki Bitti, Shorta tam güç devam
            elif (30 < curr_rsi < 50) and stoch_cross_down_exact:
                position_type = 'SHORT_HEDGE_CLOSE'
            elif is_trailing_stop_short:
                position_type = 'SHORT_TRAIL'
            elif (srsi_buy_recent and lrsi_valid and curr_rsi > 30) or (curr_rsi >= 50) or is_alt_fitilsiz_yesil:
                position_type = 'SHORT_EXIT'

        if not position_type: return None
            
        return {
            'ticker': ticker, 'tf': tf, 
            'price': last_price, 
            'rsi_1d': curr_rsi,
            'lrsi': float(df_1d['LRSI'].iloc[last_idx]),
            'pos_type': position_type,
            'pnl': current_pnl,
            'peak_pnl': peak_pnl,
            'dip_pnl': dip_pnl
        }
    except Exception as e:
        logger.error(f"Hata ({ticker}): {e}")
        return None

async def run_hybrid_scan(context: ContextTypes.DEFAULT_TYPE, chat_id: int, is_auto: bool = False):
    loading_msg = None
    if not is_auto:
        loading_msg = await context.bot.send_message(
            chat_id=chat_id, 
            text="⏳ <b>Quant Varant Tarayıcı: Analiz Başlıyor...</b>\n\nBIST30 Çoklu Zaman (1H & 1D) Heikin Ashi + SRSI + LRSI (Fractal Energy) taranıyor...", 
            parse_mode="HTML"
        )
    
    long_stocks = []
    hedge_stocks = []
    hedge_close_stocks = []
    exit_stocks = []
    
    short_stocks = []
    short_hedge_stocks = []
    short_hedge_close_stocks = []
    short_exit_stocks = []
    
    long_trail_stocks = []
    short_trail_stocks = []
    
    loop = asyncio.get_running_loop()
    timeframes_to_test = ["1h", "1d"]
    total_checks = len(BIST_STOCKS) * len(timeframes_to_test)
    
    current_check_idx = 0
    
    for tk in BIST_STOCKS:
        for tf in timeframes_to_test:
            logger.info(f"Taranıyor: {tk} ({tf})")
            res = await loop.run_in_executor(None, analyze_stock, tk, tf)
            if res:
                pt = res.get('pos_type')
                if pt == 'LONG': long_stocks.append(res)
                elif pt == 'LONG_HEDGE': hedge_stocks.append(res)
                elif pt == 'LONG_HEDGE_CLOSE': hedge_close_stocks.append(res)
                elif pt == 'LONG_EXIT': exit_stocks.append(res)
                elif pt == 'LONG_TRAIL': long_trail_stocks.append(res)
                elif pt == 'SHORT': short_stocks.append(res)
                elif pt == 'SHORT_HEDGE': short_hedge_stocks.append(res)
                elif pt == 'SHORT_HEDGE_CLOSE': short_hedge_close_stocks.append(res)
                elif pt == 'SHORT_EXIT': short_exit_stocks.append(res)
                elif pt == 'SHORT_TRAIL': short_trail_stocks.append(res)
            
            current_check_idx += 1
            idx = current_check_idx - 1
            total_stocks = total_checks # re-wire local variable just in case
        # Update progress bar safely every 6 stocks to avoid rate limits
        if not is_auto and loading_msg and (idx + 1) % 6 == 0:
            progress = int(((idx + 1) / total_stocks) * 100)
            filled = int(10 * (idx + 1) / total_stocks)
            bar = "🟩" * filled + "⬜️" * (10 - filled)
            
            update_text = (
                f"⏳ <b>Quant Varant Tarayıcı: Analiz Devam Ediyor...</b>\n\n"
                f"BIST30 Çoklu Zaman (1H & 1D) algoritma taranıyor...\n\n"
                f"📊 <b>İlerleme:</b> %{progress}\n"
                f"{bar}\n"
                f"<i>Son Tarandı:</i> <b>{tk}</b>"
            )
            try:
                await context.bot.edit_message_text(
                    chat_id=chat_id, 
                    message_id=loading_msg.message_id, 
                    text=update_text, 
                    parse_mode="HTML"
                )
            except Exception: pass
        
    state_file = "varant_state.json"
    current_keys = [f"LONG_{s['ticker']}_{s.get('tf', '1h')}" for s in long_stocks] + \
                   [f"LHEDGE_{s['ticker']}_{s.get('tf', '1h')}" for s in hedge_stocks] + \
                   [f"LHEDGECLS_{s['ticker']}_{s.get('tf', '1h')}" for s in hedge_close_stocks] + \
                   [f"LEXIT_{s['ticker']}_{s.get('tf', '1h')}" for s in exit_stocks] + \
                   [f"SHORT_{s['ticker']}_{s.get('tf', '1h')}" for s in short_stocks] + \
                   [f"SHEDGE_{s['ticker']}_{s.get('tf', '1h')}" for s in short_hedge_stocks] + \
                   [f"SHEDGECLS_{s['ticker']}_{s.get('tf', '1h')}" for s in short_hedge_close_stocks] + \
                   [f"SEXIT_{s['ticker']}_{s.get('tf', '1h')}" for s in short_exit_stocks] + \
                   [f"LTRAIL_{s['ticker']}_{s.get('tf', '1h')}" for s in long_trail_stocks] + \
                   [f"STRAIL_{s['ticker']}_{s.get('tf', '1h')}" for s in short_trail_stocks]
                   
    state_data = {
        "keys": current_keys,
        "long": long_stocks, 
        "hedge": hedge_stocks, 
        "hedge_close": hedge_close_stocks,
        "exit": exit_stocks, 
        "short": short_stocks, 
        "s_hedge": short_hedge_stocks, 
        "s_hedge_close": short_hedge_close_stocks,
        "s_exit": short_exit_stocks, 
        "l_trail": long_trail_stocks, 
        "s_trail": short_trail_stocks
    }
    
    if is_auto:
        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                old_keys = state.get("keys", [])
                daily_closed_trades = state.get("daily_closed_trades", [])
        except Exception:
            daily_closed_trades = []
            old_keys = []
            
        for s in exit_stocks + short_exit_stocks + hedge_close_stocks + short_hedge_close_stocks + long_trail_stocks + short_trail_stocks:
            if not any(dc.get('ticker') == s['ticker'] and dc.get('pos_type') == s['pos_type'] for dc in daily_closed_trades):
                daily_closed_trades.append(s)
                
        state_data["daily_closed_trades"] = daily_closed_trades
                
        new_entries = set(current_keys) - set(old_keys)
        if not new_entries:
            try:
                with open(state_file, 'w') as f:
                    json.dump(state_data, f, indent=4)
            except Exception: pass
            return

    try:
        with open(state_file, 'w') as f:
            json.dump(state_data, f, indent=4)
    except Exception: pass

    if not current_keys:
        if is_auto: return
        msg = (
            "🎯 <b>QUANT VARANT RADARI</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "⚠️ <b>SİNYAL BULUNAMADI</b>\n\n"
            "SRSI & LRSI algoritmalarında net bir formasyon oluşmadı.\n\n"
            "<i>Piyasa yatay seyrediyor veya indikatörler nötr durumda.</i>"
        )
    else:
        now_str = datetime.now().strftime("%d.%m.%Y - %H:%M")
        title_prefix = "🤖 <b>OTOMATİK ÇOKLU ZAMAN TARAMA</b>\n\n" if is_auto else ""
        msg = (
            f"{title_prefix}"
            f"🎯 <b>QUANT VARANT RADARI (ALGO ON)</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📊 <b>Strateji:</b> Alt Fitilsiz HA + SRSI(14,3,3) + LRSI + %5 İz Süren\n"
            f"⏱ <b>Zaman:</b> {now_str}\n\n"
        )
        
        if long_stocks:
            msg += "✅ <b>GÜÇLÜ ALIM SİNYALİ (CALL AL)</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            for s in long_stocks:
                msg += f"🟢 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\n"
                msg += f" ├ 📈 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Boğa Bölgesi)\n"
                msg += f" ├ 🌊 <b>Laguerre (FE):</b> {s['lrsi']:.2f} (>0.2 Onay)\n"
                msg += f" └ 🔥 <b>Bildirim:</b> Portföyün %25'iyle CALL Varantı alımı yapılabilir.\n\n"
                
        if hedge_stocks:
            msg += "🛡 <b>DÜZELTME UYARISI (HEDGE PUT AL)</b>\n(RSI>50 Trendinde Geçici Kırılım Belirti)\n━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            for s in hedge_stocks:
                msg += f"🟡 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\n"
                msg += f" ├ 📉 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Aşırı Alım)\n"
                msg += f" ├ 🌊 <b>Laguerre (FE):</b> {s['lrsi']:.2f} (<0.8 Sapma)\n"
                msg += f" └ 🛡 <b>Bildirim:</b> Call pozisyonunu %100 korumak için, sepetin %50'si kadar PUT Varantı ile Hedge yapılsın.\n\n"
                
        if exit_stocks:
            msg += "🚨 <b>TREND ÇÖKTÜ - ACİL ÇIKIŞ (STOP-LOSS/EXIT)</b>\n(İndikatörler tamamen patladı veya Kırmızı Mum Geldi)\n━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            for s in exit_stocks:
                msg += f"🔴 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\n"
                msg += f" ├ 💰 <b>Kapanış Kâr/Zarar:</b> %{s.get('pnl', 0):.2f}\n"
                msg += f" ├ 🔼 <b>Ulaşılan Max Kâr:</b> %{s.get('peak_pnl', 0):.2f}\n"
                msg += f" ├ 🔽 <b>Ulaşılan Max Dip:</b> %{s.get('dip_pnl', 0):.2f}\n"
                msg += f" ├ 📉 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Ayı Bölgesi)\n"
                msg += f" └ ⚠️ <b>Bildirim:</b> POZİSYONU TAMAMEN SAT / HİÇBİR ŞEY TUTMA.\n\n"
                
        if hedge_close_stocks:
            msg += "🟢 <b>HEDGE KAPAT / TREND DEVAM EDİYOR</b>\n(Düzeltme bitti, trend yukarı yönlü kalktı)\n━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            for s in hedge_close_stocks:
                msg += f"✅ <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\n"
                msg += f" ├ 💰 <b>Hedge Kâr/Zarar:</b> %{s.get('pnl', 0):.2f}\n"
                msg += f" └ 🛡 <b>Bildirim:</b> PUT Varantlarını (Hedge) Zarar/Kar bakmadan elden çıkar, CALL ları tutmaya devam et.\n\n"
                
        if long_trail_stocks:
            msg += "🤑 <b>%5 İZ SÜREN STOP PATLADI (KÂR AL - TP)</b>\n(Trend Yeşil, ancak tepe %5 eridi! Kârı Kilitle!)\n━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            for s in long_trail_stocks:
                msg += f"💼 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\n"
                msg += f" ├ 💰 <b>Kapanış Kârı:</b> %{s.get('pnl', 0):.2f}\n"
                msg += f" ├ 🚀 <b>Görülmüş Olan Max Kâr:</b> %{s.get('peak_pnl', 0):.2f}\n"
                msg += f" └ 🎯 <b>Bildirim:</b> TP (Take Profit) Noktasına Çarptı. BAŞARILI BİR TRADE! Nakite geç.\n\n"
                
        if short_stocks:
            msg += "🔥 <b>GÜÇLÜ SATIŞ SİNYALİ (PUT AL / AÇIĞA SAT)</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            for s in short_stocks:
                msg += f"🔻 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\n"
                msg += f" ├ 📉 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Ayı Bölgesi)\n"
                msg += f" └ ⚠️ <b>Bildirim:</b> Çok Ciddi Düşüş İhtimali, PUT Varantı Onaylandı.\n\n"

    try:
        from telegram import ReplyKeyboardMarkup
        reply_markup = ReplyKeyboardMarkup(
            [["🚀 Algoritmayı Çalıştır (Tara)", "💼 Güncel Radar"], ["📊 Seans Özeti"]],
            resize_keyboard=True,
            is_persistent=True
        )
        if not is_auto and loading_msg:
            await context.bot.delete_message(chat_id=chat_id, message_id=loading_msg.message_id)
            
        await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="HTML", reply_markup=reply_markup)
    except Exception as e:
        logger.error(f"Telegram mesaj gönderme hatası: {e}")

async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    chat_id = update.effective_chat.id
    logger.info(f"COMMAND TRIGGERED IN CHAT ID: {chat_id}")
    
    if text == "📊 Seans Özeti" or text == "🚨 VIOP Bot Status":
        logger.info("On-demand Seans Özeti tetiklendi.")
        state_file = "varant_state.json"
        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                longs = state.get("long", [])
                shorts = state.get("short", [])
                daily_closed = state.get("daily_closed_trades", [])
        except Exception:
            longs, shorts, daily_closed = [], [], []
            
        turkey_tz = pytz.timezone('Europe/Istanbul')
        date_str = datetime.now(turkey_tz).strftime('%d.%m.%Y - %H:%M')
        
        msg = f"📊 <b>SEANS ÖZETİ (ON-DEMAND) - {date_str}</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        
        has_content = False
        if longs:
            msg += "🟢 <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\n"
            for s in longs:
                pnl_str = f"+%{s['pnl']:.2f}" if s.get('pnl',0) > 0 else f"%{s.get('pnl',0):.2f}"
                msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> ({pnl_str} Ciro)\n"
            msg += " └────────────────\n\n"
            has_content = True
            
        if daily_closed:
            msg += "💼 <b>GÜN İÇİ KAPANAN İŞLEMLER</b>\n"
            for s in daily_closed:
                pnl_val = s.get('pnl', 0)
                if pnl_val > 0:
                    msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> (%+{pnl_val:.2f} Kârla TP Oldu)\n"
                else:
                    msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> (%{pnl_val:.2f} Zararla Stop Oldu)\n"
            msg += " └────────────────\n\n"
            has_content = True
            
        if not has_content:
            msg += "⚠️ Bugün hiçbir pozisyon hareketliliği yaşanmadı ve elinizde açık işlem yok."
            
        try:
            from telegram import ReplyKeyboardMarkup
            reply_markup = ReplyKeyboardMarkup(
                [["🚀 Algoritmayı Çalıştır (Tara)", "💼 Güncel Radar"], ["📊 Seans Özeti"]],
                resize_keyboard=True,
                is_persistent=True
            )
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="HTML", reply_markup=reply_markup)
        except Exception as e: 
            logger.error(f"Seans özeti gönderme hatası: {e}")
            
    elif text == "💼 Güncel Radar":
        state_file = "varant_state.json"
        try:
            with open(state_file, 'r') as f:
                state = json.load(f)
                longs = state.get("long", [])
                hedges = state.get("hedge", [])
                exits = state.get("exit", [])
        except Exception:
            longs, hedges, exits = [], [], []
            
        if not longs and not hedges and not exits:
            msg = "⚠️ <b>Şu anda modelin radarında güncel pozisyon raporu bulunmuyor.</b>"
        else:
            now_str = datetime.now().strftime("%d.%m.%Y - %H:%M")
            msg = (
                f"💼 <b>GÜNCEL HİSSE POZİSYONLARI (RADAR)</b>\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"⏱ <b>Zaman:</b> {now_str}\n\n"
            )
            
            if longs:
                msg += "✅ <b>RADARDA OLAN (CALL) FIRSATLAR</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                for s in longs:
                    msg += f"🟢 <b>#{s['ticker']}</b> <i>({s.get('tf', '1h')})</i>  —  <b>{s['price']:.2f} ₺</b>\n"
                    msg += f" ├ 💰 <b>Anlık Kâr/Zarar:</b> %{s.get('pnl', 0):.2f}\n"
                    msg += f" ├ 📈 <b>RSI(14):</b> %{s.get('rsi_1d', 0):.1f}\n"
                    msg += f" └ 🚀 <b>Laguerre:</b> {s.get('lrsi', 1.0):.2f}\n\n"
                    
        try:
            from telegram import ReplyKeyboardMarkup
            reply_markup = ReplyKeyboardMarkup(
                [["🚀 Algoritmayı Çalıştır (Tara)", "💼 Güncel Radar"], ["📊 Seans Özeti"]],
                resize_keyboard=True,
                is_persistent=True
            )
            await context.bot.send_message(chat_id=chat_id, text=msg, parse_mode="HTML", reply_markup=reply_markup)
        except Exception as e:
            logger.error(f"Telegram mesaj hatası: {e}")

    elif text in ["🚀 Algoritmayı Çalıştır (Tara)", "🔄 Verileri Güncelle", "🚀 Hisse Fırsatlarını Tara"]:
        await run_hybrid_scan(context, chat_id, is_auto=False)

async def check_stagnation_job(context: ContextTypes.DEFAULT_TYPE):
    # Devre dısı birakıldı cunku sadece 1h - 1d dual scan isteildi
    pass

async def session_summary_job(context: ContextTypes.DEFAULT_TYPE):
    logger.info("Seans sonu özeti tetiklendi.")
    state_file = "varant_state.json"
    if not os.path.exists(state_file): return
    
    try:
        with open(state_file, 'r') as f:
            state = json.load(f)
            longs = state.get("long", [])
            shorts = state.get("short", [])
            daily_closed = state.get("daily_closed_trades", [])
    except Exception as e:
        logger.error(f"Seans özeti okuma hatası: {e}")
        return
        
    turkey_tz = pytz.timezone('Europe/Istanbul')
    date_str = datetime.now(turkey_tz).strftime('%d.%m.%Y')
    
    msg = f"📊 <b>SEANS SONU ÖZETİ ({date_str})</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    
    has_content = False
    if longs:
        msg += "🟢 <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\n"
        for s in longs:
            pnl_str = f"+%{s['pnl']:.2f}" if s.get('pnl',0) > 0 else f"%{s.get('pnl',0):.2f}"
            msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> ({pnl_str} Ciro)\n"
        msg += " └────────────────\n\n"
        has_content = True
        
    if daily_closed:
        msg += "💼 <b>GÜN İÇİ KAPANAN İŞLEMLER</b>\n"
        for s in daily_closed:
            pnl_val = s.get('pnl', 0)
            if pnl_val > 0:
                msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> (%+{pnl_val:.2f} Kârla TP Oldu)\n"
            else:
                msg += f" ├ <b>#{s['ticker']} ({s.get('tf', '1h')})</b> (%{pnl_val:.2f} Zararla Stop Oldu)\n"
        msg += " └────────────────\n\n"
        has_content = True
        
    if not has_content:
        msg += "Bugün hiçbir pozisyon hareketliliği yaşanmadı.\n"
        
    try:
        await context.bot.send_message(chat_id=CHAT_ID, text=msg, parse_mode="HTML")
    except Exception as e:
        logger.error(f"Seans özeti gönderme hatası: {e}")
        
    state["daily_closed_trades"] = []
    try:
        with open(state_file, 'w') as f:
            json.dump(state, f, indent=4)
    except Exception: pass

async def auto_scan_job(context: ContextTypes.DEFAULT_TYPE):
    logger.info("Zamanlanmış otomatik tarama başlatılıyor...")
    await run_hybrid_scan(context, chat_id=CHAT_ID, is_auto=True)

def start_bot():
    logger.info("BistVarantBot Hybrid Engine (Dual-Scan) başlatılıyor...")
    application = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    
    application.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), message_handler))
    
    import datetime as dt_lib
    import pytz
    turkey_tz = pytz.timezone('Europe/Istanbul')
    
    t1 = dt_lib.time(hour=9, minute=55, tzinfo=turkey_tz)
    t2 = dt_lib.time(hour=11, minute=30, tzinfo=turkey_tz)
    t3 = dt_lib.time(hour=14, minute=30, tzinfo=turkey_tz)
    t4 = dt_lib.time(hour=16, minute=30, tzinfo=turkey_tz)
    
    application.job_queue.run_daily(auto_scan_job, time=t1)
    application.job_queue.run_daily(auto_scan_job, time=t2)
    application.job_queue.run_daily(auto_scan_job, time=t3)
    application.job_queue.run_daily(auto_scan_job, time=t4)
    
    stagnation_time = dt_lib.time(hour=1, minute=0, tzinfo=turkey_tz)
    application.job_queue.run_daily(check_stagnation_job, time=stagnation_time)
    
    eod_time = dt_lib.time(hour=18, minute=20, tzinfo=turkey_tz)
    application.job_queue.run_daily(session_summary_job, time=eod_time)
    
    application.run_polling()

if __name__ == '__main__':
    start_bot()
