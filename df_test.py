import sys
sys.path.append('scripts')
import tefas_fon_secici
df_tup = tefas_fon_secici.load_fund_data()
df = df_tup[0] if isinstance(df_tup, tuple) else df_tup
print("Total rows before filter:", len(df))
ex = ['YIK', 'DIP']
mask = df['Kod'].str.strip().isin(ex)
print("Found YIK/DIP directly before filter:", df[mask]['Kod'].tolist())
