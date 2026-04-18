import pandas as pd
import glob
from tefas_fon_secici import get_macro_reason

f=max(glob.glob('/Users/alimacpc/fon/Fintables_Analiz_Raporu_*.xlsx'))
df = pd.read_excel(f)
tge_row = df[df['Kod'] == 'TGE'].iloc[0]

symbols = ["NDX", "XBLSM.IS", "GC=F", "SI=F"] # Active signals
res = get_macro_reason(tge_row, symbols, [])
print("TGE Varlık Sınıfı:", res)

# Also check how TGE's umbrella and name are parsed
semsiye = tge_row.get("Şemsiye", "").lower()
fon_adi = tge_row.get("fon_adi", "").lower()
print("Semsiye:", semsiye)
print("Fon Adi:", fon_adi)
