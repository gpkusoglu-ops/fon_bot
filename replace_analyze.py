import re

with open("scripts/varant_bot.py", "r") as f:
    content = f.read()

new_func = """def analyze_stock(ticker):
    symbol = f"{ticker}.IS"
    try:
        import yfinance as yf
        import pandas as pd
        import numpy as np
        from ta.momentum import RSIIndicator
        
        df_1d = yf.download(symbol, period="60d", interval="1h", progress=False)
        if df_1d.empty: return None
        if isinstance(df_1d.columns, pd.MultiIndex): df_1d.columns = df_1d.columns.droplevel(1)
        df_1d = df_1d.dropna(subset=['Close', 'Open', 'High', 'Low'])
        if df_1d.empty: return None
        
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
        hedge_state = 0
        peak_price = np.nan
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
                cond_long = ((rsi_val > 50) and c_buy_rec and (lrsi_val > 0.2) and c_alt_fitilsiz) or (rsi_val >= 70)
                cond_short = ((rsi_val < 50) and c_sell_rec and (lrsi_val < 0.8) and c_ust_fitilsiz) or (rsi_val <= 30)
                if cond_long:
                    state = 1
                    peak_price = high
                    entry_price = close
                elif cond_short:
                    state = -1
                    peak_price = low
                    entry_price = close
                    
            elif state == 1:
                peak_price = max(peak_price, high) if not pd.isna(peak_price) else high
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
                if i == len(df_1d) - 1:
                    last_peak = peak_price
                    last_entry = entry_price
            else:
                if state == 1: pos_type = 'LONG_HEDGE' if hedge_state == 1 else 'LONG'
                elif state == -1: pos_type = 'SHORT_HEDGE' if hedge_state == -1 else 'SHORT'
                else: pos_type = None
            
            if state == 0:
                hedge_state = 0
                peak_price = np.nan
                entry_price = np.nan
                
        if not pos_type: return None
        
        current_pnl = 0.0
        peak_pnl = 0.0
        last_price = float(df_1d['Close'].iloc[-1])
        
        if pos_type in ['LONG', 'LONG_HEDGE'] and not pd.isna(entry_price):
            current_pnl = ((last_price - entry_price) / entry_price) * 100
            peak_pnl = ((peak_price - entry_price) / entry_price) * 100
        elif pos_type in ['SHORT', 'SHORT_HEDGE'] and not pd.isna(entry_price):
            current_pnl = ((entry_price - last_price) / entry_price) * 100
            peak_pnl = ((entry_price - peak_price) / entry_price) * 100
        elif pos_type in ['LONG_TRAIL', 'LONG_EXIT'] and not pd.isna(last_entry):
            current_pnl = ((last_price - last_entry) / last_entry) * 100
            peak_pnl = ((last_peak - last_entry) / last_entry) * 100
        elif pos_type in ['SHORT_TRAIL', 'SHORT_EXIT'] and not pd.isna(last_entry):
            current_pnl = ((last_entry - last_price) / last_entry) * 100
            peak_pnl = ((last_entry - last_peak) / last_entry) * 100
            
        return {
            'ticker': ticker, 
            'price': last_price, 
            'rsi_1d': float(df_1d['RSI'].iloc[-1]),
            'lrsi': float(df_1d['LRSI'].iloc[-1]),
            'pos_type': pos_type,
            'pnl': current_pnl,
            'peak_pnl': peak_pnl
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        return None"""

pattern = re.compile(r"def analyze_stock\(ticker\):.*?return None$", re.DOTALL | re.MULTILINE)
new_content = pattern.sub(new_func, content)

with open("scripts/varant_bot.py", "w") as f:
    f.write(new_content)
