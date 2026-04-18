"""
Fon Tarama Modülü

1. Boşlukları doldur: Ltd, 3 yıl, 5 yıl sütunları silinir.
   Eksik getiriler varolan getirilerden aylık oranlara vurularak türetilir, ortalaması alınır.
2. Her timeframe için sıralama yapılır ve sıralamaya göre puan verilir.
3. Puanlar toplanır ve nihai sıralama üretilir.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Optional

# Kullanılacak timeframe'ler (Ltd, 3 yıl, 5 yıl HARİÇ)
TIMEFRAMES = ["1_ay", "3_ay", "6_ay", "1_yil"]

# Aylık karşılıkları (türetme için)
TIMEFRAME_AY = {"1_ay": 1, "3_ay": 3, "6_ay": 6, "1_yil": 12}


def _aylik_getiri_olustur(yillik_veya_periyodik: float, ay_sayisi: int) -> float:
    """Verilen periyot getirisinden aylık bileşik getiri türetir."""
    if ay_sayisi <= 0:
        return np.nan
    # (1 + R_period)^(1/ay) - 1
    return (1.0 + yillik_veya_periyodik) ** (1.0 / ay_sayisi) - 1.0


def _periyot_getiri_olustur(aylik: float, ay_sayisi: int) -> float:
    """Aylık getiriden periyot getirisi türetir."""
    if ay_sayisi <= 0:
        return np.nan
    return (1.0 + aylik) ** ay_sayisi - 1.0


def bosluklari_doldur(df: pd.DataFrame) -> pd.DataFrame:
    """
    Varolan sütunlardan eksik getirileri türetir.
    - Ltd, 3_yil, 5_yil sütunları varsa silinir.
    - Sadece TIMEFRAMES'teki sütunlar kullanılır.
    - Her varolan getiri aylık getiriye çevrilir, her eksik periyot için
      o aylık getiriden periyot getirisi türetilir. Aynı hücre için birden
      fazla türetme varsa ortalaması alınır.
    """
    # Kopyala ve istenmeyen sütunları at
    drop_cols = [c for c in df.columns if c in ("Ltd", "ltd", "3_yil", "3 yil", "5_yil", "5 yil")]
    out = df.drop(columns=drop_cols, errors="ignore").copy()

    # Fon adı / id sütununu bul (sayısal olmayan ilk sütun)
    non_num = [c for c in out.columns if not pd.api.types.is_numeric_dtype(out[c])]
    name_col = non_num[0] if non_num else None
    tf_cols = [c for c in TIMEFRAMES if c in out.columns]

    if not tf_cols:
        return out

    # Her satır (fon) için eksikleri türet
    for idx in out.index:
        row = out.loc[idx]
        # Varolan getiriler -> aylık getiriler
        aylik_turetmeler: list[float] = []
        for col in tf_cols:
            val = row[col]
            if pd.isna(val):
                continue
            try:
                v = float(val)
            except (TypeError, ValueError):
                continue
            n_ay = TIMEFRAME_AY.get(col)
            if n_ay is None:
                continue
            aylik = _aylik_getiri_olustur(v, n_ay)
            if not np.isnan(aylik):
                aylik_turetmeler.append((col, aylik))

        if not aylik_turetmeler:
            continue

        # Eksik her timeframe için: her aylık türetmeden periyot getirisi hesapla, sonra ortalama al
        for col in tf_cols:
            if not pd.isna(row[col]):
                continue
            n_ay = TIMEFRAME_AY.get(col)
            if n_ay is None:
                continue
            periyot_getirileri = [
                _periyot_getiri_olustur(aylik, n_ay)
                for (_, aylik) in aylik_turetmeler
            ]
            if periyot_getirileri:
                out.loc[idx, col] = np.nanmean(periyot_getirileri)

    return out


def timeframe_puanlari_ver(df: pd.DataFrame) -> pd.DataFrame:
    """
    Her timeframe için getiriye göre sıralama yapar (yüksek getiri = iyi).
    Sıralamaya göre puan verir: en iyi = N, en kötü = 1 (N = fon sayısı).
    """
    tf_cols = [c for c in TIMEFRAMES if c in df.columns]
    non_num = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])]
    name_col = non_num[0] if non_num else None

    out = df.copy()
    n = len(out)

    for col in tf_cols:
        # Eksikleri en kötü kabul et (sıralamada sona atar)
        rank_series = out[col].rank(ascending=True, method="min", na_option="bottom")
        # Yüksek getiri iyi olsun: büyükten küçüğe sırala, 1..N puan
        rank_desc = out[col].rank(ascending=False, method="min", na_option="bottom")
        puan_col = "puan_" + col
        out[puan_col] = (n - rank_desc + 1).astype(int)

    return out


def toplam_puan_ve_siralama(df: pd.DataFrame) -> pd.DataFrame:
    """
    Her timeframe puanlarını toplar ve toplam puana göre sıralama sütunu ekler.
    """
    puan_cols = [c for c in df.columns if c.startswith("puan_")]
    if not puan_cols:
        return df

    out = df.copy()
    out["toplam_puan"] = out[puan_cols].sum(axis=1)
    out["siralama"] = out["toplam_puan"].rank(ascending=False, method="min").astype(int)
    return out.sort_values("siralama").reset_index(drop=True)


def siralama_1_ay(df: pd.DataFrame) -> pd.DataFrame:
    """
    Sadece son 1 ay (1_ay) getirisine göre sıralama. Tek rank kolonu: rank_1ay (1 = en yüksek getiri).
    score_1ay: 0–100 normalize puan (100 = en iyi). toplam_puan = score_1ay; puan_1_ay = score_1ay.
    siralama: rank_1ay ile aynı (geri uyumluluk).
    """
    if "1_ay" not in df.columns:
        return df.copy()
    out = df.copy()
    n = len(out)
    rank_1ay = out["1_ay"].rank(ascending=False, method="min", na_option="bottom").astype(int)
    out["rank_1ay"] = rank_1ay
    out["siralama"] = rank_1ay  # geri uyumluluk
    # 0–100 gerçek puan: en iyi = 100, en kötü = 0 (n>1 ise doğrusal normalize)
    if n <= 1:
        out["score_1ay"] = 100.0
    else:
        out["score_1ay"] = ((n - rank_1ay) / (n - 1) * 100).round(2)
    out["puan_1_ay"] = out["score_1ay"]
    out["toplam_puan"] = out["score_1ay"]
    return out.sort_values("rank_1ay").reset_index(drop=True)


def siralama_1_hafta(df: pd.DataFrame) -> pd.DataFrame:
    """
    Sadece son 1 hafta (1_hafta) getirisine göre sıralama. Tek rank kolonu: rank_1hafta (1 = en yüksek getiri).
    score_1hafta: 0–100 normalize puan (100 = en iyi).
    siralama: rank_1hafta ile aynı.
    """
    if "1_hafta" not in df.columns:
        # 1_hafta yoksa 1_ay'a düş (fallback)
        return siralama_1_ay(df)
        
    out = df.copy()
    n = len(out)
    rank_1h = out["1_hafta"].rank(ascending=False, method="min", na_option="bottom").astype(int)
    out["rank_1hafta"] = rank_1h
    out["siralama"] = rank_1h  # geri uyumluluk
    
    # 0–100 gerçek puan
    if n <= 1:
        out["score_1hafta"] = 100.0
    else:
        out["score_1hafta"] = ((n - rank_1h) / (n - 1) * 100).round(2)
        
    out["puan_1_hafta"] = out["score_1hafta"]
    out["toplam_puan"] = out["score_1hafta"]
    return out.sort_values("rank_1hafta").reset_index(drop=True)


def fon_tara(df: pd.DataFrame) -> pd.DataFrame:
    """
    Tüm pipeline: boşluk doldur -> timeframe puanları -> toplam puan ve sıralama.
    """
    df1 = bosluklari_doldur(df)
    df2 = timeframe_puanlari_ver(df1)
    return toplam_puan_ve_siralama(df2)


if __name__ == "__main__":
    # Örnek veri (Ltd, 3_yil, 5_yil var; bazı hücreler boş). Getiriler ondalık (0.05 = %5).
    np.random.seed(42)
    n_fon = 8
    ornek = pd.DataFrame({
        "fon_adi": [f"Fon {i+1}" for i in range(n_fon)],
        "1_ay": (np.random.uniform(-0.02, 0.05, n_fon) * 100).round(2) / 100,
        "3_ay": (np.random.uniform(-0.03, 0.08, n_fon) * 100).round(2) / 100,
        "6_ay": [np.nan, np.nan, 0.04, 0.06, np.nan, 0.02, 0.05, 0.03],
        "1_yil": (np.random.uniform(0.05, 0.25, n_fon) * 100).round(2) / 100,
        "3_yil": (np.random.uniform(0.15, 0.50, n_fon) * 100).round(2) / 100,  # silinecek
        "5_yil": (np.random.uniform(0.30, 0.80, n_fon) * 100).round(2) / 100,  # silinecek
        "Ltd": (np.random.uniform(0.20, 1.00, n_fon) * 100).round(2) / 100,   # silinecek
    })

    print("--- Orijinal (örnek) ---")
    print(ornek.to_string())
    print("\n--- Boşluklar dolduruldu (Ltd, 3_yil, 5_yil kaldırıldı) ---")
    dolu = bosluklari_doldur(ornek)
    print(dolu[TIMEFRAMES].to_string())
    print("\n--- Timeframe puanları ---")
    puanli = timeframe_puanlari_ver(dolu)
    puan_cols = [c for c in puanli.columns if c.startswith("puan_")]
    print(puanli[["fon_adi"] + TIMEFRAMES + puan_cols].to_string())
    print("\n--- Toplam puan ve nihai sıralama ---")
    sonuc = fon_tara(ornek)
    cols_show = ["siralama", "fon_adi", "toplam_puan"] + TIMEFRAMES + puan_cols
    print(sonuc[[c for c in cols_show if c in sonuc.columns]].to_string())
