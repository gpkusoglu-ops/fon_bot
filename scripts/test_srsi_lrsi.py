import pandas as pd
import numpy as np
import yfinance as yf

def calculate_laguerre_rsi(df, gamma=0.2, use_fractal_energy=True, fe_length=13):
    """
    Laguerre RSI with optional Fractal Energy alpha tuning.
    """
    df = df.copy()
    if 'Close' not in df.columns:
        raise ValueError("DataFrame needs a 'Close' column")
    
    # Calculate default alpha
    alpha = pd.Series(gamma, index=df.index)
    
    if use_fractal_energy:
        # Ehlers Fractal Dimension calculation
        # v = max(High) - min(Low) over fe_length
        v = df['High'].rolling(fe_length).max() - df['Low'].rolling(fe_length).min()
        v = v.replace(0, np.nan)
        
        # sum of TR over fe_length (True Range approximation)
        hl = df['High'] - df['Low']
        hc = (df['High'] - df['Close'].shift(1)).abs()
        lc = (df['Low'] - df['Close'].shift(1)).abs()
        tr = pd.concat([hl, hc, lc], axis=1).max(axis=1)
        
        sum_tr = tr.rolling(fe_length).sum()
        
        d = (np.log(sum_tr) - np.log(v)) / np.log(fe_length)
        # dynamic alpha bounded
        dynamic_alpha = np.clip(np.exp(-4.6 * (d - 1)), 0.01, 0.99)
        alpha = dynamic_alpha.fillna(gamma)

    L0 = np.zeros(len(df))
    L1 = np.zeros(len(df))
    L2 = np.zeros(len(df))
    L3 = np.zeros(len(df))
    
    close_vals = df['Close'].values
    alpha_vals = alpha.values
    
    for i in range(1, len(df)):
        a = alpha_vals[i]
        L0[i] = (1 - a) * L0[i-1] + a * close_vals[i]
        L1[i] = -a * L0[i] + L0[i-1] + (1 - a) * L1[i-1]
        L2[i] = -a * L1[i] + L1[i-1] + (1 - a) * L2[i-1]
        L3[i] = -a * L2[i] + L2[i-1] + (1 - a) * L3[i-1]
        
    CU = np.zeros(len(df))
    CD = np.zeros(len(df))
    
    for i in range(len(df)):
        CU[i] = (L0[i] - L1[i] if L0[i] > L1[i] else 0) + \
                (L1[i] - L2[i] if L1[i] > L2[i] else 0) + \
                (L2[i] - L3[i] if L2[i] > L3[i] else 0)
                
        CD[i] = (L1[i] - L0[i] if L1[i] > L0[i] else 0) + \
                (L2[i] - L1[i] if L2[i] > L1[i] else 0) + \
                (L3[i] - L2[i] if L3[i] > L2[i] else 0)

    lrsi = np.where(CU + CD != 0, CU / (CU + CD), 0)
    df['LRSI'] = lrsi
    
    # LRSI Buy/Sell triggers (Thresholds 0.2 and 0.8)
    df['LRSI_Buy'] = (df['LRSI'] > 0.2) & (df['LRSI'].shift(1) <= 0.2)
    df['LRSI_Sell'] = (df['LRSI'] < 0.8) & (df['LRSI'].shift(1) >= 0.8)
    
    return df

def calculate_srsi(df, rsi_length=14, stoch_length=14, smooth_k=3, smooth_d=3):
    df = df.copy()
    
    # Wilder's Smoothing for RSI
    delta = df['Close'].diff()
    gain = delta.clip(lower=0).ewm(alpha=1/rsi_length, min_periods=rsi_length).mean()
    loss = -delta.clip(upper=0).ewm(alpha=1/rsi_length, min_periods=rsi_length).mean()
    rs = gain / loss
    rsi_true = 100 - (100 / (1 + rs))
    
    # StochRSI
    rsi_lowest = rsi_true.rolling(window=stoch_length).min()
    rsi_highest = rsi_true.rolling(window=stoch_length).max()
    
    # Multiply by 100 for 0-100 scale
    stoch_rsi = 100 * (rsi_true - rsi_lowest) / (rsi_highest - rsi_lowest)
    
    # Calculate K and D using SMA like TradingView
    stoch_k = stoch_rsi.rolling(window=smooth_k).mean()
    stoch_d = stoch_k.rolling(window=smooth_d).mean()
    
    df['SRSI_K'] = stoch_k
    df['SRSI_D'] = stoch_d
    
    # SRSI Buy/Sell Crosses
    df['SRSI_Buy'] = (df['SRSI_K'] > df['SRSI_D']) & (df['SRSI_K'].shift(1) <= df['SRSI_D'].shift(1)) & (df['SRSI_K'] < 30)
    df['SRSI_Sell'] = (df['SRSI_K'] < df['SRSI_D']) & (df['SRSI_K'].shift(1) >= df['SRSI_D'].shift(1)) & (df['SRSI_K'] > 70)
    
    return df


if __name__ == "__main__":
    ticker = 'THYAO.IS'
    print(f"BIST30 {ticker} Verileri indiriliyor...")
    raw_df = yf.download(ticker, start="2025-01-01", progress=False)
    
    # Flatten MultiIndex columns if necessary
    if isinstance(raw_df.columns, pd.MultiIndex):
        raw_df.columns = [col[0] for col in raw_df.columns]
        
    df1 = calculate_laguerre_rsi(raw_df, use_fractal_energy=True)
    df2 = calculate_srsi(raw_df)
    
    # Merge insights
    combined = pd.DataFrame()
    combined['Close'] = df2['Close']
    combined['LRSI'] = df1['LRSI'].round(4)
    combined['LRSI_Buy'] = df1['LRSI_Buy']
    combined['LRSI_Sell'] = df1['LRSI_Sell']
    
    combined['SRSI_K'] = df2['SRSI_K'].round(2)
    combined['SRSI_D'] = df2['SRSI_D'].round(2)
    combined['SRSI_Buy'] = df2['SRSI_Buy']
    combined['SRSI_Sell'] = df2['SRSI_Sell']
    
    print("\nSon 15 günün verileri:")
    with pd.option_context('display.max_rows', 20, 'display.max_columns', None, 'display.width', 150):
        print(combined.tail(15))
    
    buy_signals = combined[combined['SRSI_Buy'] | combined['LRSI_Buy']]
    print("\nSon Alım Sinyalleri:")
    print(buy_signals.tail(5)[['Close', 'LRSI', 'LRSI_Buy', 'SRSI_K', 'SRSI_D', 'SRSI_Buy']])
