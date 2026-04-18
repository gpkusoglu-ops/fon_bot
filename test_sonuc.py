import pandas as pd
df = pd.read_excel('Fintables_Analiz_Raporu_2026-03-06.xlsx', 'Tüm Fonlar')
print('flow_1w_t in excel?', 'flow_1w_t' in df.columns)
if 'flow_1w_t' in df.columns:
    print(df[['Kod', 'flow_1w_t']].head())
