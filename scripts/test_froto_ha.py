import yfinance as yf
import pandas as pd
import pandas_ta as ta

def check_heikin_ashi(ticker_sy, period='3mo'):
    try:
        df = yf.download(ticker_sy, period=period, interval='1d', progress=False)
        if df.empty: return False

        # Properly flatten MultiIndex columns (yfinance >= 0.2.33)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [col[0] for col in df.columns.values]
            
        ha_df = ta.ha(df['Open'], df['High'], df['Low'], df['Close'])
        
        # Merge back to keep original Close for real EMA (optional)
        ha_df['Close_Real'] = df['Close']
        
        # HA parameters
        ha_df['HA_Color'] = ha_df.apply(lambda row: 'Green' if row['HA_close'] > row['HA_open'] else 'Red', axis=1)
        
        print(f"--- {ticker_sy} Recent 1D Heikin Ashi Data ---")
        print(ha_df[['HA_open', 'HA_close', 'HA_Color', 'Close_Real']].tail(5))
        
        return True
    except Exception as e:
        print(f"Error checking {ticker_sy}: {e}")
        return False

check_heikin_ashi('FROTO.IS')
