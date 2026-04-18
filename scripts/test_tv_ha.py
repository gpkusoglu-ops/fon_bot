import yfinance as yf
import pandas as pd

df = yf.download('FROTO.IS', period='1mo', interval='1d', progress=False)
if isinstance(df.columns, pd.MultiIndex):
    df.columns = [col[0] for col in df.columns]

# The TradingView "Varant Bot HA Trend (1D EMA10 + 3D) Strategy"
# usually calculates HA on the base timeframe, BUT ALSO applies an EMA10 to the REAL close
# AND checks 3D Heikin Ashi.

# Let's extract exactly the last few days to see EMA10 vs Close
ema10 = df['Close'].ewm(span=10, adjust=False).mean()

print("--- FROTO 1D Daily Close vs EMA10 ---")
for i in range(-5, 0):
    date = df.index[i].strftime('%Y-%m-%d')
    c = df['Close'].iloc[i]
    e = ema10.iloc[i]
    print(f"{date}: Close={c:.2f}, EMA10={e:.2f} -> Above EMA: {c > e}")

# Check 3D Heikin Ashi from the bot's perspective again
def calc_ha(data):
    ha = pd.DataFrame(index=data.index)
    ha['HA_Close'] = (data['Open'] + data['High'] + data['Low'] + data['Close']) / 4
    ha_open = [0.0] * len(data)
    ha_open[0] = (data['Open'].iloc[0] + data['Close'].iloc[0]) / 2
    for i in range(1, len(data)):
        ha_open[i] = (ha_open[i-1] + ha['HA_Close'].iloc[i-1]) / 2
    ha['HA_Open'] = ha_open
    return ha

# Note: TradingView resamples 3D based on its own epoch alignment. Pandas '3D' might align differently.
df_3d = df.resample('3D').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
ha_3d = calc_ha(df_3d)

print("\n--- FROTO 3D Heikin Ashi (Pandas Resample Alignment) ---")
for i in range(-3, 0):
    date = df_3d.index[i].strftime('%Y-%m-%d')
    o = ha_3d['HA_Open'].iloc[i]
    c = ha_3d['HA_Close'].iloc[i]
    print(f"{date}: HA_Open={o:.2f}, HA_Close={c:.2f} -> Green: {c > o}")

