import yfinance as yf
import pandas as pd

# Download data for FROTO
df = yf.download('FROTO.IS', period='3mo', interval='1d', progress=False)
if isinstance(df.columns, pd.MultiIndex):
    df.columns = [col[0] for col in df.columns]

# Heikin Ashi Calculation Function as implemented in varant_bot.py
def calc_ha(data):
    ha = pd.DataFrame(index=data.index)
    ha['HA_Close'] = (data['Open'] + data['High'] + data['Low'] + data['Close']) / 4
    ha['HA_Open'] = 0.0
    
    # Initialize first HA_Open
    ha.iloc[0, ha.columns.get_loc('HA_Open')] = (data['Open'].iloc[0] + data['Close'].iloc[0]) / 2
    
    # Calculate HA_Open
    for i in range(1, len(data)):
        ha.iloc[i, ha.columns.get_loc('HA_Open')] = (ha.iloc[i-1, ha.columns.get_loc('HA_Open')] + ha.iloc[i-1, ha.columns.get_loc('HA_Close')]) / 2
        
    ha['HA_High'] = data[['High', 'Open', 'Close']].max(axis=1) # Note: technically should include HA_Open and HA_Close but varant_bot.py uses simple
    ha['HA_Low'] = data[['Low', 'Open', 'Close']].min(axis=1)
    
    ha['Trend'] = ha.apply(lambda row: 'Green' if row['HA_Close'] > row['HA_Open'] else 'Red', axis=1)
    return ha

ha_1d = calc_ha(df)
print("--- FROTO 1D Heikin Ashi (Last 5 Days) ---")
print(ha_1d[['HA_Open', 'HA_Close', 'Trend']].tail(5))

# Calculate 3D Resampled HA
df_3d = df.resample('3D').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
ha_3d = calc_ha(df_3d)
print("\n--- FROTO 3D Heikin Ashi (Last 5 Periods) ---")
print(ha_3d[['HA_Open', 'HA_Close', 'Trend']].tail(5))

