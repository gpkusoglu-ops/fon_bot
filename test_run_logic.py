import pandas as pd
from fon_filtre import filtrele

dolu = pd.read_excel('Fintables_Analiz_Raporu_2026-03-01.xlsx', sheet_name='Tüm Fonlar')
dolu['Kod'] = dolu['Kod'].astype(str).str.strip().str.upper()

filtrelenmis = filtrele(dolu, tutarlilik_tolerans=0.50, semsiye_col="Şemsiye", baslik_col="fon_adi")
print(f"After filtrele: {len(filtrelenmis)} rows. PHE exist? {'PHE' in filtrelenmis['Kod'].values}")

# 4. Kategori Ortalaması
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
filtrelenmis = filtrelenmis[mask_all_above].copy()
print(f"After Kategori: {len(filtrelenmis)} rows. PHE exist? {'PHE' in filtrelenmis['Kod'].values}")

filtrelenmis = filtrelenmis[filtrelenmis["1_ay"] > 0].copy()
print(f"After Pozitif Getiri: {len(filtrelenmis)} rows. PHE exist? {'PHE' in filtrelenmis['Kod'].values}")

# Stopaj
is_degsiken = filtrelenmis["Şemsiye"].astype(str).str.lower().str.contains("değişken", na=False)
# dolu'dan stopaj_var üret
stopaj_var = ~filtrelenmis["Şemsiye"].astype(str).str.lower().str.contains("hisse", na=False)
stopajsiz_veya_degisken = (~stopaj_var.fillna(False)) | is_degsiken
filtrelenmis = filtrelenmis[stopajsiz_veya_degisken]
print(f"After Stopaj: {len(filtrelenmis)} rows. PHE exist? {'PHE' in filtrelenmis['Kod'].values}")

