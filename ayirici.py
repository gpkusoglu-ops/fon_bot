import pandas as pd
import os

df = pd.read_csv('/Users/alimacpc/fon/tum_fon_kategorileri.csv')
out_dir = '/Users/alimacpc/fon/Sektor_Arsivi'
os.makedirs(out_dir, exist_ok=True)

for cat, group in df.groupby('Kategori (Sektör)'):
    safe_name = cat.replace('/', '_').replace(' ', '_').replace('(', '').replace(')', '')
    filepath = os.path.join(out_dir, f"{safe_name}.txt")
    
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(f"=== {cat} ({len(group)} Adet ETF) ===\n")
        f.write("────────────────────────────────────────\n")
        for _, row in group.iterrows():
            f.write(f"▪️ {row['Ticker (Sembol)'].ljust(6)} | Getiri: {row['1 Aylık Getiri'].ljust(7)} | {row['Fon Adı (Name)']}\n")
            
print("✅ Arşiv tamamlandı!")
