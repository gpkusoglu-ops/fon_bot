"""
En iyi güncel fonu bulma: fintables_mutual_yield + fintables_mutual_cashflow kullanarak
getiri puanı ile nakit akışı sinyallerini birleştirir; en iyi adayları ve yapay zeka
yönlendirmelerini üretir.
"""
from __future__ import annotations

import os
import pandas as pd
from pathlib import Path
from datetime import datetime

from run_fintables import (
    load_fintables_excel,
    load_fintables_cashflow,
    filtre_cashflow,
    TF_ETIKET,
)
from rapor_doc import cikti_aciklamasi_doc_olustur
from fon_tarama import bosluklari_doldur, siralama_1_ay, TIMEFRAMES
from fon_filtre import filtrele

# Varsayılan dosya yolları (FON_YIELD_PATH, FON_CASHFLOW_PATH ortam değişkeni ile override)
YIELD_PATH = Path(os.environ.get("FON_YIELD_PATH", "/Users/alimacpc/Downloads/fintables_mutual_yield.xlsx"))
CASHFLOW_PATH = Path(os.environ.get("FON_CASHFLOW_PATH", "/Users/alimacpc/Downloads/fintables_mutual_cashflow.xlsx"))

# Bileşik skor ağırlıkları
PUAN_AGIRLIK = 0.85   # Getiri toplam puanı (normalize)
CASHFLOW_AGIRLIK = 0.15  # Nakit girişi + yatırımcı artışı bonusu

# En iyi fon listesi kaç satır; sektör dağılımı için ilk kaç fon (örn. ilk 30)
TOP_N = 25
ILK_N_SEKTOR = 30


def _normalize_0_100(seri: pd.Series) -> pd.Series:
    """Seriyi 0–100 aralığına normalize eder (min–max)."""
    mn, mx = seri.min(), seri.max()
    if mx == mn or pd.isna(mx) or pd.isna(mn):
        return seri
    return (seri - mn) / (mx - mn) * 100


def _cashflow_bonus(df: pd.DataFrame) -> pd.Series:
    """
    Net giriş pozitif + yatırımcı sayısı artışı için 0–100 arası bonus.
    Veri yoksa 0.
    """
    out = pd.Series(0.0, index=df.index)
    net = df.get("Net Giriş / Çıkış")
    yat = df.get("Yatırımcı Sayısı (%)")
    if net is not None:
        # Pozitif net giriş = iyi; normalize (max 50 puan)
        net_ok = net.fillna(0)
        if net_ok.max() > net_ok.min():
            out = out + _normalize_0_100(net_ok.clip(lower=0)) * 0.5
    if yat is not None:
        # Yatırımcı artışı = iyi; normalize (max 50 puan)
        yat_ok = yat.fillna(0)
        if yat_ok.max() > yat_ok.min():
            out = out + _normalize_0_100(yat_ok.clip(lower=0)) * 0.5
    return out


def _neden_satiri(row: pd.Series) -> str:
    """Tek satır için kısa 'neden' açıklaması."""
    parcalar = []
    if row.get("toplam_puan"):
        parcalar.append("yüksek getiri puanı")
    net = row.get("Net Giriş / Çıkış")
    if net is not None and not pd.isna(net) and net > 0:
        parcalar.append("net nakit girişi")
    yat = row.get("Yatırımcı Sayısı (%)")
    if yat is not None and not pd.isna(yat) and yat > 0:
        parcalar.append("yatırımcı artışı")
    if not parcalar:
        parcalar.append("getiri sıralaması")
    return "; ".join(parcalar)


def yonlendirmeler_metni() -> list[str]:
    """Yapay zeka yönlendirmeleri (öneriler) listesi."""
    return [
        "1. Timeframe ağırlığı: 1 yıl ve 6 ay getirileri daha güvenilir sinyal verir; "
        "1 ay getirisi gürültülü olabilir, tek başına karar vermeyin.",
        "2. Nakit akışı: Net giriş pozitif fonlar yatırımcı talebini yansıtır; "
        "net çıkışta olan fonlar dikkatle takip edilmeli.",
        "3. Fon büyüklüğü: Çok küçük fonlar (Fon Toplam Değeri düşük) likidite ve "
        "kapanma riski taşıyabilir; büyüklüğü de göz önünde bulundurun.",
        "4. Tür çeşitlendirme: Farklı şemsiye türlerinden (hisse, değişken, kıymetli maden vb.) "
        "seçim yaparak riski dağıtın.",
        "5. Benchmark: Hisse fonları BIST 30/BIST 100’ü geçmeli; kıymetli maden fonları "
        "ilgili maden getirisi ile kıyaslanmalı. Bu filtreler pipeline’da uygulanıyor.",
        "6. Faiz: Tüm timeframelerde faizin altında kalan fonlar elendi; "
        "kalanlar faizin üzerinde getiri potansiyeli taşır.",
        "7. Veri tutarlılığı: Bileşik getiri tutarlılığı bozuk kayıtlar elendi; "
        "sonuçlar daha güvenilir veriye dayanır.",
        "8. Geçmiş ≠ gelecek: Bu liste geçmiş getiri ve nakit akışına dayalıdır; "
        "gelecek performans garanti değildir. Kendi risk toleransınıza göre karar verin.",
        "9. En iyi güncel fon: Getiri puanı (1 ay, 3 ay, 6 ay, 1 yıl sıralaması) ile "
        "nakit girişi ve yatırımcı artışı birleştirilerek bileşik skor hesaplandı; "
        "öne çıkan fonlar hem getiri hem talep sinyali veriyor.",
        "10. Haftalık analiz: Bu analizler her hafta alınır. Haftalık çalıştırmadan önce "
        "benchmark (faiz, BIST, kıymetli maden) değerlerini benchmark_config.py ile güncelleyebilirsiniz.",
    ]


def en_iyi_fonlari_bul(
    yield_path: Path | str = YIELD_PATH,
    cashflow_path: Path | str = CASHFLOW_PATH,
    top_n: int = TOP_N,
    out_dir: Path | None = None,
) -> pd.DataFrame:
    """
    Her iki Excel'i kullanarak pipeline çalıştırır, cashflow birleştirir,
    bileşik skor hesaplar ve en iyi güncel fon listesini döner.
    """
    yield_path = Path(yield_path)
    cashflow_path = Path(cashflow_path)
    if not yield_path.exists():
        # Örn. yield.xlsx yoksa yield-2.xlsx dene
        alt = yield_path.parent / (yield_path.stem + "-2" + yield_path.suffix)
        if alt.exists():
            yield_path = alt
        else:
            raise FileNotFoundError(f"Getiri dosyası bulunamadı: {yield_path}")

    # 0. Cashflow yükle; önce cashflow filtrelerini uygula (para çıkışı / yatırımcı azalışı elenir)
    cashflow_df = load_fintables_cashflow(cashflow_path)
    if cashflow_df is None:
        raise FileNotFoundError(f"Cashflow dosyası bulunamadı veya geçersiz: {cashflow_path}")
    cashflow_filtre = filtre_cashflow(cashflow_df)
    kod_cashflow = set(cashflow_filtre["Kod"].dropna().astype(str).str.strip())
    print(f"Cashflow filtreleri uygulandı (para çıkışı / yatırımcı azalışı elendi) → {len(kod_cashflow)} fon kaldı.")

    # 1. Getiri yükle; sadece cashflow'da kalan fonları (Kod) yield'dan çek
    df = load_fintables_excel(str(yield_path))
    if "Kod" in df.columns:
        df = df[df["Kod"].astype(str).str.strip().isin(kod_cashflow)].copy()
        print(f"Getiri yüklendi ({yield_path.name}), cashflow'da kalan fonlarla sınırlandı: {len(df)} fon")
    dolu = bosluklari_doldur(df)
    filtrelenmis = filtrele(
        dolu,
        tutarlilik_tolerans=0.50,
        semsiye_col="Şemsiye",
        baslik_col="fon_adi",
    )
    sonuc = siralama_1_ay(filtrelenmis)

    # 2. Cashflow birleştir (filtrelenmiş cashflow ile)
    if "Kod" in sonuc.columns:
        ek = [c for c in ["Net Giriş / Çıkış", "Fon Toplam Değeri", "Yatırımcı Sayısı (%)"] if c in cashflow_filtre.columns]
        if ek:
            sonuc = sonuc.merge(cashflow_filtre[["Kod"] + ek], on="Kod", how="left")
    else:
        ek = []

    # 2b. Cashflow filtreleri (para çıkışı / yatırımcı azalışı; enflasyon kıyaslaması yok)
    n_oncesi = len(sonuc)
    if "Net Giriş / Çıkış" in sonuc.columns:
        net = sonuc["Net Giriş / Çıkış"]
        sonuc = sonuc[(net >= 0) | net.isna()].copy()
    if "Yatırımcı Sayısı (%)" in sonuc.columns:
        yat = sonuc["Yatırımcı Sayısı (%)"]
        sonuc = sonuc[(yat >= 0) | yat.isna()].copy()
    n_sonrasi = len(sonuc)
    if n_oncesi > n_sonrasi:
        print(f"   Cashflow filtreleri: para çıkışı + yatırımcı azalışı elendi → kalan {n_sonrasi} (çıkarılan {n_oncesi - n_sonrasi})")

    # 3. Bileşik skor: getiri puanı (0–100) + cashflow bonusu (0–100)
    puan_norm = _normalize_0_100(sonuc["toplam_puan"])
    cash_bonus = _cashflow_bonus(sonuc)
    sonuc = sonuc.copy()
    sonuc["bilesik_skor"] = puan_norm * PUAN_AGIRLIK + cash_bonus * CASHFLOW_AGIRLIK
    sonuc["guncel_siralama"] = sonuc["bilesik_skor"].rank(ascending=False, method="min").astype(int)
    # Tür içi sıralama: her fon kendi şemsiyesinde kaçıncı (bileşik skora göre)
    if "Şemsiye" in sonuc.columns:
        sonuc["tur_ici_siralama"] = sonuc.groupby("Şemsiye")["bilesik_skor"].rank(
            ascending=False, method="min"
        ).astype(int)
    else:
        sonuc["tur_ici_siralama"] = sonuc["guncel_siralama"]
    sonuc = sonuc.sort_values("guncel_siralama").reset_index(drop=True)

    # 4. İlk N (örn. 30) fonun sektör dağılımı
    n_sektor = min(ILK_N_SEKTOR, len(sonuc))
    ilk_n = sonuc.head(n_sektor)
    if "Şemsiye" in ilk_n.columns:
        vc = ilk_n["Şemsiye"].value_counts()
        sektor_dagilimi = vc.reset_index()
        sektor_dagilimi.columns = ["Şemsiye", "Adet"]
        sektor_dagilimi["Yüzde (%)"] = (sektor_dagilimi["Adet"] / n_sektor * 100).round(1)
    else:
        sektor_dagilimi = pd.DataFrame(columns=["Şemsiye", "Adet", "Yüzde (%)"])

    # 5. Neden sütunu
    sonuc["neden"] = sonuc.apply(_neden_satiri, axis=1)

    # 6. Çıktı tablosu (top N); tür içi sıralama dahil
    sutunlar = [
        "guncel_siralama",
        "tur_ici_siralama",
        "fon_adi",
        "Kod",
        "Şemsiye",
        "toplam_puan",
        "bilesik_skor",
        "neden",
    ]
    sutunlar += [c for c in TIMEFRAMES if c in sonuc.columns]
    sutunlar += [c for c in ["Net Giriş / Çıkış", "Fon Toplam Değeri", "Yatırımcı Sayısı (%)"] if c in sonuc.columns]
    out = sonuc[[c for c in sutunlar if c in sonuc.columns]].head(top_n).copy()
    for c in TIMEFRAMES:
        if c in out.columns:
            out[c] = (out[c] * 100).round(2)

    if out_dir is not None:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        excel_path = out_dir / "en_iyi_guncel_fonlar.xlsx"
        with pd.ExcelWriter(excel_path, engine="openpyxl") as w:
            out.to_excel(w, sheet_name="En iyi fonlar", index=False)
            sektor_dagilimi.to_excel(w, sheet_name="İlk 30 sektör dağılımı", index=False)
        # Tam sıralı liste (tüm fonlar)
        tam = sonuc[[c for c in sutunlar if c in sonuc.columns]].copy()
        for c in TIMEFRAMES:
            if c in tam.columns:
                tam[c] = (tam[c] * 100).round(2)
        tam.to_excel(out_dir / "en_iyi_guncel_fonlar_tam_liste.xlsx", index=False)
        # Sektör dağılımı ayrı CSV (isteğe bağlı)
        sektor_dagilimi.to_csv(out_dir / "ilk30_sektor_dagilimi.csv", index=False, encoding="utf-8-sig")
        # Yönlendirmeler (txt + md)
        yon_txt = out_dir / "yonlendirmeler.txt"
        yon_md = out_dir / "yonlendirmeler.md"
        for yon, ext in [(yon_txt, ""), (yon_md, "md")]:
            with open(yon, "w", encoding="utf-8") as f:
                if ext == "md":
                    f.write("# Fon tarama – Yapay zeka yönlendirmeleri\n\n")
                else:
                    f.write("Fon tarama – Yapay zeka yönlendirmeleri\n")
                    f.write("=" * 50 + "\n\n")
                for m in yonlendirmeler_metni():
                    f.write(m + "\n\n")
        print(f"En iyi fon listesi (2 sayfa): {excel_path}")
        print(f"  Sayfa 1: En iyi fonlar | Sayfa 2: İlk {n_sektor} sektör dağılımı")
        print(f"Tam liste: {out_dir / 'en_iyi_guncel_fonlar_tam_liste.xlsx'}")
        print(f"İlk {n_sektor} sektör dağılımı CSV: {out_dir / 'ilk30_sektor_dagilimi.csv'}")
        print(f"Yönlendirmeler: {yon_txt} / {yon_md}")
        cikti_doc = cikti_aciklamasi_doc_olustur(cikti_yolu=out_dir)
        print(f"Çıktı açıklaması (doc): {cikti_doc}")
        print(f"\n--- İlk {n_sektor}'daki fonların sektör dağılımı ---")
        print(sektor_dagilimi.to_string(index=False))
        print("  (Hisse / Kıymetli maden / Değişken / Serbest vb. kaça kaç)")

    return out


def main():
    out_dir = Path(__file__).resolve().parent
    print("Getiri + Cashflow ile en iyi güncel fonlar hesaplanıyor...")
    print(f"Getiri: {YIELD_PATH}")
    print(f"Cashflow: {CASHFLOW_PATH}")
    print()

    try:
        top = en_iyi_fonlari_bul(
            yield_path=YIELD_PATH,
            cashflow_path=CASHFLOW_PATH,
            top_n=TOP_N,
            out_dir=out_dir,
        )
    except FileNotFoundError as e:
        print(e)
        return

    print("\n--- En iyi güncel fonlar (ilk 15) ---")
    pd.set_option("display.max_colwidth", 40)
    pd.set_option("display.width", 200)
    print(top.head(15).to_string(index=False))

    print("\n--- Yapay zeka yönlendirmeleri ---")
    for m in yonlendirmeler_metni():
        print(m)
        print()


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description="En iyi güncel fonları getiri + cashflow ile bulur.")
    p.add_argument("--yield", dest="yield_path", default=None, help="Getiri Excel yolu (varsayılan: FON_YIELD_PATH veya Downloads)")
    p.add_argument("--cashflow", dest="cashflow_path", default=None, help="Cashflow Excel yolu (varsayılan: FON_CASHFLOW_PATH veya Downloads)")
    p.add_argument("--top", type=int, default=TOP_N, help="Kaç fon listelensin")
    p.add_argument("--out-dir", default=None, help="Çıktı klasörü (varsayılan: script klasörü)")
    p.add_argument("--guncelle-benchmark", action="store_true", help="Önce BIST benchmark’larını internetten çekip benchmark_config.py güncelle")
    args = p.parse_args()
    yield_path = Path(args.yield_path) if args.yield_path else YIELD_PATH
    cashflow_path = Path(args.cashflow_path) if args.cashflow_path else CASHFLOW_PATH
    out_dir = Path(args.out_dir) if args.out_dir else Path(__file__).resolve().parent
    if args.guncelle_benchmark:
        print("Benchmark güncelleniyor (BIST 30/50/100/Tüm)...")
        try:
            from fetch_benchmarks import guncelle_benchmark_config
            guncelle_benchmark_config(sessiz=False)
            print("Benchmark config güncellendi.")
        except Exception as e:
            print(f"Uyarı: Benchmark güncellenemedi: {e}")
    print("Getiri + Cashflow ile en iyi güncel fonlar hesaplanıyor...")
    print(f"Getiri: {yield_path}")
    print(f"Cashflow: {cashflow_path}")
    print()
    try:
        top = en_iyi_fonlari_bul(
            yield_path=yield_path,
            cashflow_path=cashflow_path,
            top_n=args.top,
            out_dir=out_dir,
        )
    except FileNotFoundError as e:
        print(e)
        raise SystemExit(1)
    print("\n--- En iyi güncel fonlar (ilk 15) ---")
    pd.set_option("display.max_colwidth", 40)
    pd.set_option("display.width", 200)
    print(top.head(15).to_string(index=False))
    print("\n--- Yapay zeka yönlendirmeleri ---")
    for m in yonlendirmeler_metni():
        print(m)
        print()
