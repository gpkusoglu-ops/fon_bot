import pandas as pd
try:
    df = pd.read_excel('Fintables_Analiz_Raporu_2026-03-06.xlsx', 'Tüm Fonlar')
    print('flow_1m_t in df?', 'flow_1m_t' in df.columns)
    print('Cols containing flow:', [c for c in df.columns if 'flow' in str(c).lower()])
except Exception as e:
    print("Error:", e)
