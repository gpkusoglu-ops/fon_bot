import pandas as pd
import numpy as np

df = pd.read_excel('Fintables_Analiz_Raporu_2026-03-01.xlsx', sheet_name='Tüm Fonlar')
print(f"Total rows: {len(df)}")
filtrelenmis = df[df['Kod'].isin(['PHE', 'TLY'])].copy()
dolu = df.copy()

print("\n--- 4. Kategori Ortalaması Filtresi ---")
check_periods = [col for col in ["1_ay", "3_ay", "6_ay", "1_yil"] if col in filtrelenmis.columns]
mask_all_above = pd.Series(True, index=filtrelenmis.index)
for col in check_periods:
    market_avgs = dolu.groupby("Şemsiye")[col].mean()
    cat_avg_threshold = filtrelenmis["Şemsiye"].map(market_avgs)
    
    is_hisse = filtrelenmis["Şemsiye"].astype(str).str.contains("Hisse", na=False)
    threshold = cat_avg_threshold.copy()
    threshold.loc[is_hisse] = threshold.loc[is_hisse] * 1.02
    
    is_above = filtrelenmis[col] >= threshold
    mask_all_above = mask_all_above & is_above
    
    for _, row in filtrelenmis.iterrows():
        kod = row["Kod"]
        if not is_above.loc[row.name]:
            print(f"{kod} FAILED at {col} (Value: {row[col]:.4f}, Threshold: {threshold.loc[row.name]:.4f})")

filtrelenmis = filtrelenmis[mask_all_above].copy()
print(f"Kalan: {filtrelenmis['Kod'].tolist()}")

print("\n--- EMNIYET Negatif Getiri Filtresi ---")
filtrelenmis = filtrelenmis[filtrelenmis["1_ay"] > 0].copy()
print(f"Kalan: {filtrelenmis['Kod'].tolist()}")

print("\n--- 4.5 MUTLAK BIST KURALLARI ---")
bist1_m, bist3_m = 0.0, 0.0 # Varsayalim ki config yok veya sifir
# Bu hisse fonlari icin gecerli, PHE ve TLY degisken/serbest
print(f"Kalan: {filtrelenmis['Kod'].tolist()}")

print("\n--- 5. Göreceli İvme ---")
# Eger bist 2% ve 5% ten buyukse calisir
print(f"Kalan: {filtrelenmis['Kod'].tolist()}")

print("\n--- Stopaj Filtresi ---")
# Eger "stopaj_var" varsa...
if "stopaj_var" in filtrelenmis.columns:
    is_degsiken = filtrelenmis["Şemsiye"].astype(str).str.lower().str.contains("değişken", na=False)
    stopajsiz_veya_degisken = (~filtrelenmis["stopaj_var"].fillna(False)) | is_degsiken
    filtrelenmis = filtrelenmis[stopajsiz_veya_degisken]
else:
    # simulated
    is_degsiken = filtrelenmis["Şemsiye"].astype(str).str.lower().str.contains("değişken", na=False)
    # TLY: Serbest
    stopaj_var = ~filtrelenmis["Şemsiye"].astype(str).str.lower().str.contains("hisse", na=False)
    stopajsiz_veya_degisken = (~stopaj_var.fillna(False)) | is_degsiken
    for _, row in filtrelenmis.iterrows():
        if not stopajsiz_veya_degisken.loc[row.name]:
            print(f"{row['Kod']} FAILED Stopaj Filtresi (Şemsiye: {row['Şemsiye']})")
    filtrelenmis = filtrelenmis[stopajsiz_veya_degisken]
print(f"Kalan: {filtrelenmis['Kod'].tolist()}")
