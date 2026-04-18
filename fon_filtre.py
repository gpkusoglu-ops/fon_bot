"""
Fon tarama filtreleri:

1. Veriler tutarsızsa (inconsistent) ele.
2. Hisse fonları: endeks veren (30/50/100/tüm) ilgili endeks ile; endeks vermeyen hisse faiz ile kıyaslanır.
3. Kıymetli maden: gümüş fonu gümüş, altın fonu altın benchmark ile; genel kıymetli maden fonu her iki benchmark ile kıyaslanır (ikisinin de altında kalan elenir).
4. Endeks vermeyen fonlar (ne hisse ne kıymetli maden): faiz ile kıyaslanır; faizin altında kalanlar elenir.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fon_tarama import TIMEFRAMES
from benchmark_config import (
    BIST_30,
    BIST_100,
    BIST_50,
    BIST_TUM,
    FAIZ,
    HISSE_BENCHMARK_ANAHTAR,
    KIMETLI_MADEN_BENCHMARK,
)


def veri_tutarliligi_mask(df: pd.DataFrame, tolerans: float = 0.25, semsiye_col: str = "Şemsiye") -> pd.Series:
    """
    Bileşik getiri tutarlılığı: uzun periyot, kısa periyottan türetilen ile uyumlu olmalı.
    Tutarsız satırlar False döner (ele).
    tolerans: izin verilen sapma (örn. 0.25 = %25). İmplied ile actual arasında
    (1+R_actual) / (1+R_implied) oranı 1±tolerans dışındaysa tutarsız sayılır.

    Değişken, Karma ve Serbest fonlar strateji değiştirebildikleri için ani sıçramalar yapabilirler (Örn: TLY, PHE vb).
    Bu yüzden bu fonlar veri tutarlılığı testinden MUAFTIR.
    """
    out = pd.Series(True, index=df.index)
    tf_cols = [c for c in TIMEFRAMES if c in df.columns]
    if len(tf_cols) < 2:
        return out

    for idx in df.index:
        row = df.loc[idx]
        
        # İstisnai fonlar (Örn: PHE, TLY) veya Değişken/Karma/Serbest fonları atla (direkt True kalır)
        kod_str = str(row.get("Kod", "")).strip().upper()
        if kod_str in ["PHE", "TLY", "PBR"]:
            continue
            
        if semsiye_col in row and pd.notna(row[semsiye_col]):
            semsiye_str = str(row[semsiye_col]).lower()
            if any(kwd in semsiye_str for kwd in ["değişken", "karma", "serbest"]):
                continue

        vals = {c: row[c] for c in tf_cols if pd.notna(row[c]) and np.isfinite(row[c])}
        if len(vals) < 2:
            continue
        # (1+R_3ay) ~ (1+R_1ay)^3
        if "1_ay" in vals and "3_ay" in vals:
            implied_3 = (1.0 + vals["1_ay"]) ** 3 - 1.0
            actual_3 = vals["3_ay"]
            ratio = (1.0 + actual_3) / (1.0 + implied_3) if (1.0 + implied_3) != 0 else 1.0
            if ratio < (1 - tolerans) or ratio > (1 + tolerans):
                out.loc[idx] = False
                continue
        # (1+R_6ay) ~ (1+R_3ay)^2 veya (1+R_1ay)^6
        if "6_ay" in vals:
            implied_6 = None
            if "3_ay" in vals:
                implied_6 = (1.0 + vals["3_ay"]) ** 2 - 1.0
            elif "1_ay" in vals:
                implied_6 = (1.0 + vals["1_ay"]) ** 6 - 1.0
            if implied_6 is not None:
                actual_6 = vals["6_ay"]
                ratio = (1.0 + actual_6) / (1.0 + implied_6) if (1.0 + implied_6) != 0 else 1.0
                if ratio < (1 - tolerans) or ratio > (1 + tolerans):
                    out.loc[idx] = False
                    continue
        # (1+R_1y) ~ (1+R_6ay)^2 veya (1+R_3ay)^4
        if "1_yil" in vals:
            implied_1y = None
            if "6_ay" in vals:
                implied_1y = (1.0 + vals["6_ay"]) ** 2 - 1.0
            elif "3_ay" in vals:
                implied_1y = (1.0 + vals["3_ay"]) ** 4 - 1.0
            elif "1_ay" in vals:
                implied_1y = (1.0 + vals["1_ay"]) ** 12 - 1.0
            if implied_1y is not None:
                actual_1y = vals["1_yil"]
                ratio = (1.0 + actual_1y) / (1.0 + implied_1y) if (1.0 + implied_1y) != 0 else 1.0
                if ratio < (1 - tolerans) or ratio > (1 + tolerans):
                    out.loc[idx] = False

    return out


def hisse_fonu_mask(df: pd.DataFrame, semsiye_col: str = "Şemsiye", baslik_col: str = "fon_adi") -> pd.Series:
    """Hisse senedi / hisse ile alakalı fon satırları True (Şemsiye'de veya fon adında hisse geçenler; örn. VPS Hisse Senedi Serbest)."""
    by_semsiye = pd.Series(False, index=df.index)
    if semsiye_col in df.columns:
        by_semsiye = df[semsiye_col].astype(str).str.lower().str.contains("hisse", na=False)
    by_ad = pd.Series(False, index=df.index)
    if baslik_col in df.columns:
        by_ad = df[baslik_col].astype(str).str.lower().str.contains("hisse|hisse senedi|bist|endeks", na=False, regex=True)
    return by_semsiye | by_ad


def hisse_hangi_benchmark(df: pd.DataFrame, semsiye_col: str = "Şemsiye", baslik_col: str = "fon_adi") -> pd.Series:
    """
    Her hisse fonu satırı için hangi benchmark kullanılacak: endeks (BIST_30/50/100/TUM) veya faiz.
    Fon adı/Şemsiye'de 30, 50, 100, tüm aranır; bulunursa ilgili endeks, yoksa FAIZ (endeks vermeyen hisse = faiz ile kıyasla).
    """
    import re
    metin = pd.Series("", index=df.index, dtype=str)
    if baslik_col in df.columns:
        metin = df[baslik_col].astype(str).str.lower()
    if semsiye_col in df.columns:
        metin = metin + " " + df[semsiye_col].astype(str).str.lower()
    # Öncelik: endeks veren (xu30, 30, 50, 100, tüm); yoksa endeks vermeyen hisse = faiz ile kıyasla
    sirali_anahtarlar = ["xu30", "bist 30", "xu50", "bist 50", "xu100", "bist 100", "xutum", "bist tüm", "30", "50", "100", "tüm"]
    out = pd.Series([FAIZ] * len(df), index=df.index, dtype=object)  # varsayılan: endeks vermeyen → faiz ile kıyasla
    for key in sirali_anahtarlar:
        if key not in HISSE_BENCHMARK_ANAHTAR:
            continue
        bench = HISSE_BENCHMARK_ANAHTAR[key]
        # Kelime sınırı ile ara (30 tek başına 130'u yakalamasın)
        if key in ("30", "50", "100"):
            pattern = r"(?:^|[\s/\-])" + re.escape(key) + r"(?:$|[\s/\-%])"
        else:
            pattern = re.escape(key)
        hit = metin.str.contains(pattern, na=False, regex=True)
        out = out.where(~hit, bench)
    return out


def hisse_bist_altinda_mask(
    df: pd.DataFrame,
    hisse_mask: pd.Series,
    benchmark_series: pd.Series | None = None,
    relaxation: float = 1.0,
) -> pd.Series:
    """Hisse fonlarından kendi endeks benchmark'ının herhangi bir timeframe'de altında kalan satırlar True (ele)."""
    out = pd.Series(False, index=df.index)
    for idx in df.index:
        if not hisse_mask.loc[idx]:
            continue
        bench = benchmark_series.loc[idx] if benchmark_series is not None else FAIZ
        if not isinstance(bench, dict):
            bench = FAIZ
        row = df.loc[idx]
        for col in TIMEFRAMES:
            if col not in bench or col not in row:
                continue
            r = row[col]
            if pd.isna(r):
                out.loc[idx] = True
                break
            if float(r) < (bench[col] * relaxation):
                out.loc[idx] = True
                break
    return out


def enflasyon_altinda_mask(df: pd.DataFrame, referans: dict | None = None, relaxation: float = 1.0) -> pd.Series:
    """Herhangi bir timeframe'de getirisi referansın (faiz) altında kalan satırlar True (ele).
    NaN değerleri de faiz altında sayılır (veri eksikliği = güvenilmez)."""
    ref = referans or FAIZ
    mask = pd.Series(False, index=df.index)
    for col in TIMEFRAMES:
        if col not in df.columns or col not in ref:
            continue
        col_vals = df[col].astype(float)
        # NaN veya faizin altında → ele (OR mantığı)
        mask |= col_vals.isna() | (col_vals < (ref[col] * relaxation))
    return mask


def kıymetli_maden_fonu_ve_benchmark(
    df: pd.DataFrame,
    semsiye_col: str = "Şemsiye",
    baslik_col: str = "fon_adi",
) -> tuple[pd.Series, pd.Series]:
    """
    Kıymetli maden fonu satırlarını bulur ve hangi benchmark ile kıyaslanacağını döner.
    Returns: (is_maden_fon, benchmark_key)
    benchmark_key: 'gumus' = sadece gümüş, 'altin' = sadece altın, 'her_ikisi' = her iki benchmark ile kıyasla.
    """
    is_maden = pd.Series(False, index=df.index)
    benchmark_key = pd.Series("", index=df.index, dtype=object)
    metin = None
    if semsiye_col in df.columns:
        metin = df[semsiye_col].astype(str).str.lower()
    if baslik_col in df.columns:
        baslik = df[baslik_col].astype(str).str.lower()
        metin = baslik if metin is None else metin + " " + baslik
    if metin is None:
        return is_maden, benchmark_key

    # Önce sadece gümüş / sadece altın / ikisi veya genel kıymetli maden ayrımı
    has_gumus = metin.str.contains("gümüş|gumus|silver", na=False, regex=True)
    has_altin = metin.str.contains("altin|altın|gold", na=False, regex=True)
    has_generic = metin.str.contains("kıymetli maden|kymetli maden|precious metal|maden fon", na=False, regex=True)

    # Gümüş fonu (gümüş var, altın yok) -> gumus
    only_gumus = has_gumus & ~has_altin
    is_maden |= only_gumus
    benchmark_key = benchmark_key.where(~only_gumus, "gumus")

    # Altın fonu (altın var, gümüş yok) -> altin
    only_altin = has_altin & ~has_gumus
    is_maden |= only_altin
    benchmark_key = benchmark_key.where(~only_altin, "altin")

    # Genel kıymetli maden: metinde hem altın hem gümüş geçiyorsa veya "kıymetli maden" geçip tek bir maden adı yoksa -> her_ikisi
    # (Sadece altın veya sadece gümüş geçenler yukarıda only_altin/only_gumus ile atandı; onları ezme.)
    both_or_generic = (has_gumus & has_altin) | (has_generic & ~has_gumus & ~has_altin)
    is_maden |= both_or_generic
    benchmark_key = benchmark_key.where(~both_or_generic, "her_ikisi")

    return is_maden, benchmark_key


def kıymetli_maden_benchmark_altinda_mask(
    df: pd.DataFrame,
    maden_mask: pd.Series,
    benchmark_key_series: pd.Series,
    relaxation: float = 1.0,
) -> pd.Series:
    """Kıymetli maden fonlarından ilgili benchmark(lar)ın altında kalan satırlar True (ele).
    Gümüş fonu: gümüş benchmark altında → ele. Altın fonu: altın benchmark altında → ele.
    Genel kıymetli maden (her_ikisi): hem altın hem gümüş benchmark'ının altında kalan → ele.
    """
    out = pd.Series(False, index=df.index)
    bench_altin = KIMETLI_MADEN_BENCHMARK.get("altin") or {}
    bench_gumus = KIMETLI_MADEN_BENCHMARK.get("gumus") or {}
    for idx in df.index:
        if not maden_mask.loc[idx]:
            continue
        key = benchmark_key_series.loc[idx]
        if not key or key not in ("altin", "gumus", "her_ikisi"):
            key = "altin"
        row = df.loc[idx]
        if key == "her_ikisi":
            # Her iki benchmark ile kıyasla: bir timeframe'de hem altın hem gümüşün altında kalanı ele
            for col in TIMEFRAMES:
                if col not in bench_altin or col not in bench_gumus:
                    continue
                thr_altin = bench_altin.get(col)
                thr_gumus = bench_gumus.get(col)
                if not isinstance(thr_altin, (int, float)) or not isinstance(thr_gumus, (int, float)):
                    continue
                r = row.get(col)
                if pd.isna(r):
                    out.loc[idx] = True
                    break
                r = float(r)
                if r < (thr_altin * relaxation) and r < (thr_gumus * relaxation):
                    out.loc[idx] = True
                    break
        else:
            bench = KIMETLI_MADEN_BENCHMARK.get(key)
            if not bench:
                continue
            for col in TIMEFRAMES:
                if col not in bench:
                    continue
                thr = bench[col]
                if not isinstance(thr, (int, float)):
                    continue
                r = row.get(col)
                if pd.isna(r):
                    out.loc[idx] = True
                    break
                if float(r) < (thr * relaxation):
                    out.loc[idx] = True
                    break
    return out



def check_trend_consistency(df: pd.DataFrame) -> pd.Series:
    """
    Trend Tutarlılığı Kontrolü:
    Kullanıcı talebi: "6 ay getirisi 3 aydan daha düşükse elenmeli".
    Mantık: Eğer 3 aylık getiri, 6 aylık getiriden büyükse, bu T-6 ile T-3 arasında negatif/düşük performans olduğunu gösterir.
    Dönüş: True = Tutarlı (Kalsın), False = Tutarsız (Elesin)
    """
    out = pd.Series(True, index=df.index)
    if "3_ay" in df.columns and "6_ay" in df.columns:
        # Her ikisi de sayısal olmalı
        # NaN varsa eleme (False yapma), veri yoksa nötr kal
        mask_valid = df["3_ay"].notna() & df["6_ay"].notna()
        
        # 6_ay < 3_ay ise False (Tutarsız)
        # Örn: 6ay=%30, 3ay=%42 -> Tutarsız (Elenir)
        mask_tutarsiz = (df["6_ay"] < df["3_ay"]) & mask_valid
        out.loc[mask_tutarsiz] = False
        
    return out

def check_no_negative_returns(df: pd.DataFrame) -> pd.Series:
    """
    Negatif Getiri Kontrolü:
    Kullanıcı talebi: "Hiçbir zaman eksi yazmaması gerek".
    Mantık: 1 Ay, 3 Ay, 6 Ay, 1 Yıl ve Yılbaşı getirilerinden HERHANGİ BİRİ negatifse fon elenir.
    Dönüş: True = Pozitif (Kalsın), False = Negatif Var (Elesin)
    """
    out = pd.Series(True, index=df.index)
    # Kontrol edilecek kolonlar (varsa)
    check_cols = ["1_ay", "3_ay", "6_ay", "1_yil", "yilbasi", "Yılbaşı (%)"]
    
    for col in check_cols:
        if col in df.columns:
            # Sayısal olmayanları atla veya coerce et (genelde zaten float gelir)
            # Negatif kontrolü: < 0
            # NaN olanlar bu kurala takılmaz (veri yoksa negatif diyemeyiz, veri eksikliğinden başka yerde elenebilir)
            mask_neg = (df[col].fillna(0) < 0)
            # Eğer değer < 0 ise False yap (Ele)
            out.loc[mask_neg] = False
            
    return out

def filtrele(
    df: pd.DataFrame,
    tutarlilik_tolerans: float = 0.25,
    semsiye_col: str = "Şemsiye",
    baslik_col: str = "fon_adi",
    referans_faiz: dict | None = None,
    relaxation: float = 1.0,
) -> pd.DataFrame:
    """
    Sıra: 
    1. Tutarlılık (Matematiksel)
    2. Negatif Getiri Kontrolü (Herhangi bir dönem < 0 ise ele) [YENİ]
    3. Trend Tutarlılığı (6ay < 3ay ise ele) — Değişken fonlar muaf
    4. Hisse (Endeks/Faiz Kıyas)
    5. Kıymetli Maden (Altın/Gümüş Kıyas)
    6. Diğer (Faiz Kıyas) — Değişken fonlar muaf (hem hisse hem tahvil/döviz karışımı)
    """
    out = df.copy()
    tf_cols = [c for c in TIMEFRAMES if c in out.columns]
    if not tf_cols:
        return out

    ref = referans_faiz or FAIZ

    # Değişken fon maskesi: hem hisse hem sabit getiri taşıyabilir → faiz ve trend filtrelerinden muaf
    def _degisken_mask(d: pd.DataFrame) -> pd.Series:
        if semsiye_col in d.columns:
            return d[semsiye_col].astype(str).str.lower().str.contains("değişken", na=False)
        return pd.Series(False, index=d.index)

    # 1. Matematiksel Tutarlılık
    tutarli = veri_tutarliligi_mask(out, tolerans=tutarlilik_tolerans)
    out = out.loc[tutarli].copy()
    
    # 2. Negatif Getiri Kontrolü — Değişken fonlar muaf (karma varlık yapısı nedeniyle)
    is_degisken_2 = _degisken_mask(out)
    no_neg = check_no_negative_returns(out)
    out = out.loc[no_neg | is_degisken_2].copy()

    # 4. Hisse fonları: endeks veren ilgili endeks ile; endeks vermeyen hisse faiz ile kıyasla
    hisse = hisse_fonu_mask(out, semsiye_col, baslik_col)
    hisse_bench = hisse_hangi_benchmark(out, semsiye_col, baslik_col)
    bist_altinda = hisse_bist_altinda_mask(out, hisse, hisse_bench, relaxation=relaxation)
    out = out.loc[~bist_altinda].copy()

    # 5. Kıymetli maden: altın/gümüş benchmark ile kıyasla
    maden, bench_key = kıymetli_maden_fonu_ve_benchmark(out, semsiye_col, baslik_col)
    maden_altinda = kıymetli_maden_benchmark_altinda_mask(out, maden, bench_key, relaxation=relaxation)
    out = out.loc[~maden_altinda].copy()

    # 6. Endeks vermeyen fonlar (ne hisse ne kıymetli maden): faiz ile kıyasla; faizin altında kalanları ele
    # Değişken fonlar bu filtreden de muaf — farklı varlık sınıfları karışımı oldukları için saf faizle kıyas adil değil
    is_degisken_6 = _degisken_mask(out)
    hisse2 = hisse_fonu_mask(out, semsiye_col, baslik_col)
    maden2, _ = kıymetli_maden_fonu_ve_benchmark(out, semsiye_col, baslik_col)
    endeks_vermeyen = ~hisse2 & ~maden2 & ~is_degisken_6
    ref_altinda = enflasyon_altinda_mask(out, ref, relaxation=relaxation)
    out = out.loc[~(endeks_vermeyen & ref_altinda)].copy()

    return out
