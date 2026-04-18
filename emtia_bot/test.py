import warnings
warnings.filterwarnings('ignore')
import yfinance as yf
import pandas as pd
from strategy_engine import backtest_ut_bot

def test():
    data_15m = yf.download('GC=F', period="60d", interval="15m", progress=False)
    if isinstance(data_15m.columns, pd.MultiIndex):
        data_15m.columns = data_15m.columns.get_level_values(0)
    data_15m = data_15m[['Open', 'High', 'Low', 'Close', 'Volume']].dropna()
    
    df = data_15m.resample('45min', label='right', closed='right').agg({
        'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'
    }).dropna()
    
    cutoff_date = df.index[-1] - pd.Timedelta(days=30)
    df = df[df.index >= cutoff_date]
    
    score, ret, streak, streak_days, wr, mdd = backtest_ut_bot(df, 3.2, 26)
    print("Test Parameter (3.2, 26)")
    print(f"Returns: {ret}, WR: {wr}, MaxDD: {mdd}")

test()
