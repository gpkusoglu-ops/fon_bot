import pandas as pd
import glob
files = glob.glob("Fintables_*.xlsx")
df = pd.read_excel(files[-1])
print("Fintables Sütunları:")
print([c for c in df.columns if 'kategori' in str(c).lower() or 'sira' in str(c).lower() or 'rank' in str(c).lower()])
