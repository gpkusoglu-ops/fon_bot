import pandas as pd
import glob
files = sorted(glob.glob("/Users/alimacpc/fon/Fintables_Analiz_Raporu_*.xlsx"))
file = files[-1]
df = pd.read_excel(file)
print(f"File: {file}")
print("Columns:", list(df.columns))
print("Sample:")
print(df.head(2).to_dict('records'))
