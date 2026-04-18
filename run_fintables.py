"""
fintables_mutual_yield Excel dosyasını okuyup fon tarama pipeline'ını çalıştırır.
Haftalık analiz için tasarlanmıştır: her hafta çalıştırıldığında raporlar ve tablolar güncellenir.

CLI: --yield, --cashflow, --cashflow-haftalik, --growth, --out-dir, --guncelle-benchmark, --guncelle-faiz-gpt
Cashflow: 1 aylık (--cashflow) evren + FlowRatio için; 1 haftalık (--cashflow-haftalik) opsiyonel, ek sütunlar.
Ortam: FON_YIELD_PATH, FON_CASHFLOW_PATH, FON_GROWTH_PATH, OPENAI_API_KEY (faiz güncelleme için)
"""
from __future__ import annotations

import argparse
import json
import logging
import os
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from fon_tarama import bosluklari_doldur, siralama_1_ay, siralama_1_hafta, TIMEFRAMES
from fon_filtre import filtrele
import tefas_util
from rapor_doc import (
    rapor_doc_olustur,
    cikti_aciklamasi_doc_olustur,
    parami_nereye_tasiyayim_yaz,
    gpt_icin_tum_veriler_olustur,
)

# Varsayılan dosya yolları (ortam değişkeni veya script yanı)
def _varsayilan_yield_path() -> Path:
    return Path(os.environ.get("FON_YIELD_PATH", "/Users/alimacpc/Downloads/fintables_mutual_yield.xlsx"))


def _varsayilan_cashflow_path() -> Path:
    return Path(os.environ.get("FON_CASHFLOW_PATH", "/Users/alimacpc/Downloads/fintables_mutual_cashflow.xlsx"))


def _varsayilan_growth_path() -> Path:
    return Path(os.environ.get("FON_GROWTH_PATH", "/Users/alimacpc/Downloads/fintables_mutual_growth.xlsx"))


def load_fintables_growth(path: str | Path) -> pd.DataFrame | None:
    """fintables_mutual_growth Excel'ini okur; Kod, Portföy (%), Dolaşımdaki Pay (%) döner."""
    path = Path(path)
    if not path.exists():
        return None
    try:
        df = pd.read_excel(path, sheet_name="data", header=0)
    except Exception:
        return None
    if "Kod" not in df.columns:
        return None
    cols = ["Kod"] + [c for c in ["Portföy (%)", "Dolaşımdaki Pay (%)"] if c in df.columns]
    return df[cols].copy()

# Timeframe etiketleri (rapor için)
TF_ETIKET = {"1_hafta": "1 Hafta", "1_ay": "1 Ay", "3_ay": "3 Ay", "6_ay": "6 Ay", "1_yil": "1 Yıl"}

# Excel'deki sütun adları -> pipeline sütun adları (1 Hafta varsa yüklenir)
COL_MAP = {
    "1 Hafta (%)": "1_hafta",
    "2 Hafta (%)": "2_hafta",
    "3 Hafta (%)": "3_hafta",
    "1 Ay (%)": "1_ay",
    "3 Ay (%)": "3_ay",
    "6 Ay (%)": "6_ay",
    "1 Yıl (%)": "1_yil",
}


def load_fintables_excel(path: str) -> pd.DataFrame:
    """fintables_mutual_yield Excel'ini okuyup fon_tarama formatına getirir. 1 Hafta (%) varsa yüklenir."""
    df = pd.read_excel(path, sheet_name="data", header=0)
    needed = ["Başlık", "1 Ay (%)", "3 Ay (%)", "6 Ay (%)", "1 Yıl (%)"]
    optional = ["Şemsiye", "Kod", "1 Hafta (%)", "2 Hafta (%)", "3 Hafta (%)"]
    for c in needed:
        if c not in df.columns:
            raise ValueError(f"Excel'de beklenen sütun yok: {c}. Mevcut: {list(df.columns)}")
    cols = needed + [c for c in optional if c in df.columns]
    out = df[cols].copy()
    out = out.rename(columns={"Başlık": "fon_adi", **COL_MAP})
    # Getiri sütunları: ondalığa çevir
    for col in TIMEFRAMES + ["1_hafta", "2_hafta", "3_hafta"]:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce") / 100.0
    return out


def tur_bazi_liderler(sonuc: pd.DataFrame, tur_col: str = "Şemsiye") -> pd.DataFrame:
    """
    Her timeframe için her türde (Şemsiye) en yüksek getiriyi yapan lider fonu bulur.
    Genel lider (tüm fonlar içinde en iyi getiri) ile karşılaştırır.
    Dönen tablo: timeframe, tur, lider_fon_adi, lider_getiri_pct, genel_lider_getiri_pct, genel_lider_fon, oran.
    """
    if tur_col not in sonuc.columns:
        return pd.DataFrame()
    # 1 hafta varsa önce onu dahil et (Excel'de son 1 haftalık veri)
    tf_cols = [c for c in (["1_hafta"] + list(TIMEFRAMES)) if c in sonuc.columns]
    if not tf_cols:
        return pd.DataFrame()
    # Getiriler ondalık; yüzde göstermek için *100
    df = sonuc.copy()
    if df.empty:
        return pd.DataFrame()
    for c in tf_cols:
        df[c + "_pct"] = (df[c] * 100).round(2)
    rows = []
    for tf in tf_cols:
        pct_col = tf + "_pct"
        genel_lider_idx = df[tf].idxmax()
        genel_lider_getiri = df.loc[genel_lider_idx, pct_col]
        genel_lider_fon = df.loc[genel_lider_idx, "fon_adi"]
        # Tür bazında lider
        gr = df.groupby(tur_col, dropna=False)[tf]
        lider_idx = gr.idxmax()
        for tur, idx in lider_idx.items():
            if pd.isna(idx):
                continue
            lider_getiri = df.loc[idx, pct_col]
            oran = (lider_getiri / genel_lider_getiri * 100) if genel_lider_getiri and genel_lider_getiri != 0 else None
            rows.append({
                "timeframe": TF_ETIKET.get(tf, tf),
                "tur": tur,
                "lider_fon_adi": df.loc[idx, "fon_adi"],
                "lider_getiri_pct": lider_getiri,
                "genel_lider_getiri_pct": genel_lider_getiri,
                "genel_lider_fon": genel_lider_fon,
                "oran_pct": round(oran, 1) if oran is not None else None,
            })
    return pd.DataFrame(rows)


# Cashflow dosyasında birleştirilecek sütunlar (Kod ile merge)
CASHFLOW_COLS = ["Kod", "Net Giriş / Çıkış", "Fon Toplam Değeri", "Yatırımcı Sayısı (%)", 
                 "Pay Değişimi 1G (%)", "Pay Değişimi 3G (%)", "Pay Değişimi 1H (%)"]


def filtre_cashflow(cashflow_df: pd.DataFrame) -> pd.DataFrame:
    """
    Cashflow tablosuna filtre uygular: net para çıkışı (Net Giriş/Çıkış < 0) ve
    yatırımcı azalışı (Yatırımcı Sayısı % < 0) olan satırları çıkarır.
    Veri yoksa (NaN) satır kalır.
    """
    out = cashflow_df.copy()
    if "Net Giriş / Çıkış" in out.columns:
        net = out["Net Giriş / Çıkış"]
        out = out[(net >= 0) | net.isna()]
    if "Yatırımcı Sayısı (%)" in out.columns:
        yat = out["Yatırımcı Sayısı (%)"]
        out = out[(yat >= 0) | yat.isna()]
    return out.reset_index(drop=True)


def load_fintables_cashflow(path) -> pd.DataFrame | None:
    """
    fintables_mutual_cashflow Excel'ini okur.
    Dönen tablo: Kod + Net Giriş/Çıkış, Fon Toplam Değeri, Yatırımcı Sayısı (%).
    Birleştirme yield sonuçlarıyla Kod üzerinden yapılır.
    """
    path = Path(path)
    if not path.exists():
        return None
    df = pd.read_excel(path, sheet_name="data", header=0)
    use = [c for c in CASHFLOW_COLS if c in df.columns]
    if "Kod" not in df.columns or len(use) < 2:
        return None
    out = df[use].copy()
    out["Net Giriş / Çıkış"] = pd.to_numeric(out["Net Giriş / Çıkış"], errors="coerce")
    out["Fon Toplam Değeri"] = pd.to_numeric(out["Fon Toplam Değeri"], errors="coerce")
    if "Yatırımcı Sayısı (%)" in out.columns:
        out["Yatırımcı Sayısı (%)"] = pd.to_numeric(out["Yatırımcı Sayısı (%)"], errors="coerce")
    return out


def _setup_logging(out_dir: Path, log_file: bool = True, debug: bool = False) -> None:
    """Logging: konsol + isteğe bağlı dosya."""
    level = logging.DEBUG if debug else logging.INFO
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file:
        log_path = out_dir / "fon_tarama.log"
        try:
            handlers.append(logging.FileHandler(log_path, encoding="utf-8"))
        except OSError:
            pass
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
        force=True,
    )


def main() -> None:
    print("PROGRESS:10:Analiz motoru başlatılıyor...", flush=True) # Initialization
    parser = argparse.ArgumentParser(
        description="Fon tarama pipeline: getiri Excel + isteğe cashflow; filtreler; 1 ay sıralama; raporlar."
    )
    parser.add_argument("--yield", dest="yield_path", default=None, help="Getiri Excel yolu (varsayılan: FON_YIELD_PATH veya Downloads)")
    parser.add_argument("--cashflow", dest="cashflow_path", default=None, help="Cashflow Excel (1 aylık) – evren ve FlowRatio")
    parser.add_argument("--cashflow-haftalik", dest="cashflow_haftalik_path", default=None, help="Cashflow Excel (1 haftalık) – opsiyonel, ek sütunlar")
    parser.add_argument("--growth", dest="growth_path", default=None, help="Growth Excel yolu (varsayılan: FON_GROWTH_PATH veya Downloads)")
    parser.add_argument("--out-dir", default=None, help="Çıktı klasörü (varsayılan: script klasörü)")
    parser.add_argument("--guncelle-benchmark", action="store_true", help="Önce BIST benchmark’larını internetten çekip benchmark_config.py güncelle")
    parser.add_argument("--guncelle-faiz-gpt", action="store_true", help="Önce GPT'den TCMB politika faizi alıp benchmark_config.py FAIZ güncelle (OPENAI_API_KEY gerekir)")
    parser.add_argument("--log-file", action="store_true", default=True, help="Log dosyası yaz (varsayılan: evet)")
    parser.add_argument("--no-log-file", action="store_false", dest="log_file", help="Log dosyası yazma")
    parser.add_argument("--debug", action="store_true", help="DEBUG seviyesinde log")
    parser.add_argument("--api", action="store_true", help="Verileri TEFAS'tan otomatik çek (Excel dosyaları yerine)")
    parser.add_argument("--fintables", action="store_true", help="Verileri Fintables'tan çek (Selenium ile)")
    args = parser.parse_args()

    out_dir = Path(args.out_dir) if args.out_dir else Path(__file__).resolve().parent
    _setup_logging(out_dir, log_file=args.log_file, debug=args.debug)
    log = logging.getLogger(__name__)

    # Fintables Modu (Default)
    use_fintables = not args.yield_path or args.fintables
        
    # Fintables Modu (Default)
    if use_fintables:
        log.info("API Modu (Saf Fintables): Veriler sadece Fintables (Selenium) ile çekiliyor...")
        try:
            from fetch_fintables import fetch_fintables_data
            data_map = fetch_fintables_data()
            y_df = data_map.get('yield')
            g_df = data_map.get('growth')
            c_df = data_map.get('cashflow')
            
            if y_df is None or y_df.empty:
                log.error("Fintables'tan veri çekilemedi. İşlem durduruluyor.")
                return 

            # Standardize 'Kod' early for all Fintables inputs
            for dataframe in [y_df, g_df, c_df]:
                if dataframe is not None and "Kod" in dataframe.columns:
                    dataframe["Kod"] = dataframe["Kod"].astype(str).str.strip().str.upper()
            
            # Harmonize Fintables column names (Ensure no spaces)
            y_df = y_df.rename(columns={
                "1_hafta": "1_hafta",
                "1_ay": "1_ay",
                "3_ay": "3_ay",
                "6_ay": "6_ay",
                "yilbasi": "yilbasi",
                "1_yil": "1_yil"
            })

            log.info("Fintables saf veri modu: 1H, 1A, 3A, 6A momentumları işleniyor.")


            # Cashflow Hazırlığı
            cashflow_df = c_df
            kod_cashflow = None
            cashflow_filtre = None
            if cashflow_df is not None and "Kod" in cashflow_df.columns:
                 cashflow_filtre = filtre_cashflow(cashflow_df)
                 kod_cashflow = set(cashflow_filtre["Kod"].dropna().astype(str).str.strip().str.upper())
                 log.info("Fintables Cashflow: filtre sonrası %s fon.", len(kod_cashflow))

            # Growth Hazırlığı
            growth_df = g_df
            
            # Final df assignment for analysis pipeline
            df = y_df.copy()
            
            print("PROGRESS:60:Tüm veriler hazır, analiz başlıyor...", flush=True)

        except Exception as e:
            log.error(f"Fintables hatası: {e}")
            return

    # Excel Modu
    elif args.yield_path:
        # Normal (Excel) Mod
        path = Path(args.yield_path) if args.yield_path else _varsayilan_yield_path()
        cashflow_path = Path(args.cashflow_path) if args.cashflow_path else _varsayilan_cashflow_path()
        cashflow_haftalik_path = Path(args.cashflow_haftalik_path) if getattr(args, "cashflow_haftalik_path", None) else None
        growth_path = Path(args.growth_path) if args.growth_path else _varsayilan_growth_path()
        
        if not cashflow_path.is_absolute() or not cashflow_path.exists():
            cashflow_path = path.parent / "fintables_mutual_cashflow.xlsx" if not args.cashflow_path else cashflow_path
        if not growth_path.is_absolute() or not growth_path.exists():
            growth_path = path.parent / "fintables_mutual_growth.xlsx" if not args.growth_path else growth_path
        
        if not path.exists():
            log.error("Getiri dosyası bulunamadı: %s. --yield ile path verebilir veya FON_YIELD_PATH ortam değişkenini ayarlayabilirsiniz.", path)
            return

        # Excel Yükleme
        cashflow_df = load_fintables_cashflow(cashflow_path)
        kod_cashflow = None
        cashflow_filtre = None
        if cashflow_df is not None and "Kod" in cashflow_df.columns:
            cashflow_filtre = filtre_cashflow(cashflow_df)
            kod_cashflow = set(cashflow_filtre["Kod"].dropna().astype(str).str.strip())
            log.info("Cashflow yüklendi: %s → filtre sonrası %s fon.", cashflow_path.name, len(kod_cashflow))
        else:
            if cashflow_path.exists():
                log.info("Cashflow dosyası var ancak Kod veya gerekli sütunlar yok; evren tüm yield satırları.")
            else:
                log.info("Cashflow dosyası yok; evren tüm yield satırları.")

        log.info("Excel yükleniyor (getiri): %s", path)
        df = load_fintables_excel(str(path))
        df["Kod"] = df["Kod"].astype(str).str.strip().str.upper()
    log.info("1. Boşluklar dolduruluyor...")
    dolu = bosluklari_doldur(df)

    # Ensure 2H and 3H columns exist for consistent reporting (even if NaN)
    for col in ["2_hafta", "3_hafta"]:
        if col not in dolu.columns:
            dolu[col] = float("nan")

    # --- PHASE 30: ENRICHMENT (Common for all modes) ---
    # 1. Cashflow Merge (to get Net Giriş / Çıkış, Fon Toplam Değeri early for FlowRatio)
    if 'cashflow_df' in locals() and cashflow_df is not None:
        c_cols = [c for c in CASHFLOW_COLS if c in cashflow_df.columns and c != "Kod"]
        if c_cols:
            dolu = dolu.drop(columns=c_cols, errors="ignore")
            # Standardize 
            cashflow_df["Kod"] = cashflow_df["Kod"].astype(str).str.strip().str.upper()
            dolu = dolu.merge(cashflow_df[["Kod"] + c_cols], on="Kod", how="left")
            log.info("Cashflow verileri bütün evrene (dolu) birleştirildi (%s sütun)", len(c_cols))

    # 2. Risk Metrics Loading & Merge
    risk_df = pd.DataFrame()
    risk_path = Path("/Users/alimacpc/Downloads/fintables_mutual_risk.xlsx")
    if not risk_path.exists():
        risk_path = Path(__file__).resolve().parent / "fintables_mutual_risk.xlsx"
    
    if risk_path.exists():
        try:
            risk_df = pd.read_excel(risk_path, sheet_name="data")
            log.info("Risk metrikleri yüklendi: %s", risk_path)
        except Exception as e:
            log.warning("Risk dosyası okunamadı: %s", e)

    if risk_df is not None and not risk_df.empty:
        r_cols = [c for c in ["sharpe_orani", "max_drawdown_1ay_pct", "beta_bist100", "zskor_1ay", "vix_level", "ema5_trend", "vix_signal", "flow_divergence"] if c in risk_df.columns]
        if r_cols:
            dolu = dolu.drop(columns=r_cols, errors="ignore")
            risk_df["Kod"] = risk_df["Kod"].astype(str).str.strip().str.upper()
            dolu = dolu.merge(risk_df[["Kod"] + r_cols], on="Kod", how="left")
            log.info("Risk metrikleri bütün evrene (dolu) birleştirildi (%s sütun)", len(r_cols))

    # --- DİNAMİK VIX YAKALAMA (YFINANCE) ---
    # Fintables risk excel'inde vix_level yoksa veya eski veriyse,
    # doğrudan Yahoo Finance üzerinden canlı veriyi zorla çekip tüm tabloya yazar.
    try:
        import yfinance as yf
        vix_ticker = yf.Ticker("^VIX")
        # Son 2 günün verisini al ki kapanış veya anlık fiyat netleşsin
        vix_history = vix_ticker.history(period="2d")
        if not vix_history.empty:
            live_vix = float(vix_history["Close"].iloc[-1])
            dolu["vix_level"] = live_vix
            log.info(f"Canlı VIX seviyesi Yahoo Finance üzerinden başarıyla çekildi: {live_vix:.2f}")
        else:
            if "vix_level" not in dolu.columns:
                dolu["vix_level"] = 15.0
                log.warning("VIX canlı çekilemedi, varsayılan (15.0) atandı.")
    except Exception as e:
        log.warning(f"Canlı VIX çekilirken hata oluştu: {e}. Varsayılan (15.0) veya mevcut Excel verisi kullanılacak.")
        if "vix_level" not in dolu.columns:
            dolu["vix_level"] = 15.0

    # --- YENİ MİMARİ: YEREL SQLITE RİSK MOTORU ENTEGRASYONU ---
    try:
        import fintables_risk_analyzer
        native_risks = fintables_risk_analyzer.calculate_all_risk_metrics()
        if not native_risks.empty:
            # Rename _t suffixed columns back to standard for seamless merging
            rename_map = {
                "zskor_1ay_t": "zskor_1ay_native",
                "sharpe_orani_t": "sharpe_orani_native",
                "max_drawdown_1ay_pct_t": "max_drawdown_native",
                "1_hafta_t": "1_hafta_native", 
                "2_hafta_t": "2_hafta_native", 
                "3_hafta_t": "3_hafta_native", 
                "6_hafta_t": "6_hafta_native",
                "1_ay_t": "1_ay_native",
                "iso_1w_t": "iso_1w",
                "iso_2w_t": "iso_2w",
                "iso_3w_t": "iso_3w",
                "iso_4w_t": "iso_4w"
            }
            native_risks = native_risks.rename(columns=rename_map)
            dolu = dolu.merge(native_risks, on="Kod", how="left")
            
            # Z-Skor ve Sharpe'i native veritabanımızdan force-overwrite yapıyoruz
            # Çünkü Fintables'tan çok daha kesin bir 400-günlük kapanış algoritması çalışıyor
            if "zskor_1ay" not in dolu.columns: dolu["zskor_1ay"] = None
            if "sharpe_orani" not in dolu.columns: dolu["sharpe_orani"] = None
            if "max_drawdown_1ay_pct" not in dolu.columns: dolu["max_drawdown_1ay_pct"] = None
            
            # Zaman aralıkları için de aynı overwrite uygulanmalı:
            if "2_hafta" not in dolu.columns: dolu["2_hafta"] = None
            if "3_hafta" not in dolu.columns: dolu["3_hafta"] = None
            if "6_hafta" not in dolu.columns: dolu["6_hafta"] = None
            
            dolu["zskor_1ay"] = dolu["zskor_1ay_native"].fillna(dolu["zskor_1ay"])
            dolu["sharpe_orani"] = dolu["sharpe_orani_native"].fillna(dolu["sharpe_orani"])
            dolu["max_drawdown_1ay_pct"] = dolu["max_drawdown_native"].fillna(dolu["max_drawdown_1ay_pct"])
            
            dolu["2_hafta"] = dolu["2_hafta_native"].fillna(dolu["2_hafta"])
            dolu["3_hafta"] = dolu["3_hafta_native"].fillna(dolu["3_hafta"])
            dolu["6_hafta"] = dolu["6_hafta_native"].fillna(dolu["6_hafta"])
            
            log.info("SQLite TEFAS Motoru üzerinden tüm evren için HAKİKİ Z-Skor, Sharpe ve eksik 2H/3H/6H verileri hesaplanıp birleştirildi.")
    except Exception as e:
        log.error("Gerçek Z-Skor veri birleştirme motorunda hata: %s", e)

    # --- SKZ Fix: Fon Toplam Değeri early merge (tüm cashflow verisinden, filtreli değil) ---
    # cashflow_filtre sadece net-pozitif fonları tutar; SKZ gibi fonlar dışarıda kalabilir.
    # Bu yüzden raw cashflow_df'ten Fon Toplam Değeri'ni dolu'ya erken ekleyip likidite kontrolünü garantiliyoruz.
    if 'cashflow_df' in locals() and cashflow_df is not None and "Kod" in cashflow_df.columns:
        ftd_col = "Fon Toplam Değeri"
        if ftd_col in cashflow_df.columns and ftd_col not in dolu.columns:
            dolu = dolu.merge(cashflow_df[["Kod", ftd_col]], on="Kod", how="left")
            log.info("Fon Toplam Değeri tüm evrene (dolu) birleştirildi (likidite için)")
            
        # --- AUM / Likidite Kontrolü (Sığ Tahta Uyarısı için) ---
        # Kullanıcı Talebi: BV1 (~246M TL) sığ tahta sayılmalı. Eşik 300M TL'ye çıkarıldı.
        AUM_LIKIDITE_ESIK_TL = 300_000_000  # 300 milyon TL
        ftd = pd.to_numeric(dolu.get("Fon Toplam Değeri", 0), errors="coerce").fillna(0)
        dolu["likidite_dusuk"] = (ftd < AUM_LIKIDITE_ESIK_TL) & (ftd > 0)
        dolu["likidite_etiket"] = dolu["likidite_dusuk"].map({True: "Düşük Likidite Riski", False: "normal"})
        log.info("Likidite kontrolü tamamlandı: %s sığ fon tespit edildi.", dolu["likidite_dusuk"].sum())

    # --- Stopaj Matematiksel İndirimi ---
    # Kullanıcı Talebi: fintables_mutual_yield.xlsx içindeki fonlarda stopaj %0, diğerlerinde %17.5
    dolu["stopaj_var"] = True # Default tumu %17.5 stopaj kesilecek
    try:
        yld_path = Path(__file__).resolve().parent / "fintables_mutual_yield.xlsx"
        if yld_path.exists():
            yld_df = pd.read_excel(yld_path, sheet_name="data")
            if "Kod" in yld_df.columns:
                zero_stopaj_codes = set(yld_df["Kod"].dropna().astype(str).str.strip().str.upper())
                dolu.loc[dolu["Kod"].isin(zero_stopaj_codes), "stopaj_var"] = False
                log.info("Stopaj: %s listesindeki fona %%0 stopaj uygulandı.", len(zero_stopaj_codes))
    except Exception as e:
        log.warning("Stopaj listesi okunamadi: %s", e)

    n_stopaj = dolu["stopaj_var"].sum()
    
    # Getirileri Net Getiri'ye Çevir (Vergi Kesintisi)
    ret_cols = ["1_hafta", "2_hafta", "3_hafta", "1_ay", "3_ay", "6_ay", "yilbasi", "1_yil"]
    for c in ret_cols:
        if c in dolu.columns:
            dolu.loc[dolu["stopaj_var"], c] = dolu.loc[dolu["stopaj_var"], c] * (1.0 - 0.175)
            
    log.info("Stopaj indirimi uygulandı: %s fona %%17.5 vergi kesintisi yansıtıldı (Net Getiri).", n_stopaj)

    # --- PHASE 35: Moving ALL Enrichment to 'dolu' (Base Universe) ---
    # This ensures no NaN reasoning for any fund analyzed by the bot.

    # 1. Karma Sıralama Skoru (1H + 1A)
    if "1_hafta" in dolu.columns and "1_ay" in dolu.columns:
        r_1w = dolu["1_hafta"].rank(ascending=False, method="min")
        r_1m = dolu["1_ay"].rank(ascending=False, method="min")
        dolu["rank_score_w1_m1"] = r_1w + r_1m
        dolu["siralama"] = r_1w  # Haftalık Sıra
        dolu["rank_1ay"] = r_1m  # Aylık Sıra
        dolu["1ay_rank"] = r_1m  # Geri uyumluluk

    # 2. Cashflow Etiketi
    if "Net Giriş / Çıkış" in dolu.columns:
        net = dolu["Net Giriş / Çıkış"]
        net_pos = net[net >= 0]
        if len(net_pos) > 0:
            ust_esik = net_pos.quantile(0.80)
            dolu["cashflow_etiket"] = dolu.apply(
                lambda r: "aşırı giriş" if pd.notna(r.get("Net Giriş / Çıkış")) and r["Net Giriş / Çıkış"] >= ust_esik else "normal", axis=1
            )
        else:
            dolu["cashflow_etiket"] = "normal"
    else:
        dolu["cashflow_etiket"] = ""

    # 3. Growth Etiketi
    # If API/Fintables mode, growth columns (Portföy %) might already be in 'dolu' placeholder or will be merged soon.
    # We will do a generic check here and repeat if needed after merge.
    def _apply_growth_labels(df_target):
        if "Portföy (%)" in df_target.columns:
            portfoy = df_target["Portföy (%)"].dropna()
            if len(portfoy) > 0:
                ust_esik = portfoy.quantile(0.80)
                df_target["growth_etiket"] = df_target.apply(
                    lambda r: "güçlü büyüme" if pd.notna(r.get("Portföy (%)")) and r["Portföy (%)"] >= ust_esik
                    else ("küçülen portföy" if pd.notna(r.get("Portföy (%)")) and r["Portföy (%)"] < 0 else "normal"),
                    axis=1
                )
            else: df_target["growth_etiket"] = "normal"
        else: df_target["growth_etiket"] = ""
        return df_target

    dolu = _apply_growth_labels(dolu)

    # 4. Momentum Ivme
    if all(c in dolu.columns for c in ["1_ay", "3_ay", "6_ay"]):
        dolu["momentum_ivme_1ay"] = dolu["1_ay"] > (dolu["3_ay"] / 3.0)
        dolu["momentum_ivme_3ay"] = dolu["3_ay"] > (dolu["6_ay"] / 2.0)
        dolu["momentum_ivme_ok"] = dolu["momentum_ivme_1ay"] & dolu["momentum_ivme_3ay"]
        dolu["momentum_ivme_etiket"] = dolu["momentum_ivme_ok"].map(lambda x: "ivmeleniyor" if x else "normal")
    else:
        dolu["momentum_ivme_ok"] = False
        dolu["momentum_ivme_etiket"] = ""

    n_dolu = len(dolu)

    log.info("2. Filtreler uygulanıyor (tutarlılık -> hisse ilgili endeks -> kıymetli maden)...")
    filtrelenmis = filtrele(
        dolu,
        tutarlilik_tolerans=0.50,
        semsiye_col="Şemsiye",
        baslik_col="fon_adi",
    )
    # KULLANICI TALEBİ: "Hisse fonuysa BIST'ten fazla getirecek". 
    # Listeler çok kısa kalsa bile (sert piyasada) kriterleri ASLA esnetme. BIST'in kılı kılına altında kalan elenir.
    if len(filtrelenmis) < 15:
        log.info("Kriterlere takılan fon sayısı fazla (%s fon kaldı), ancak KULLANICI KATI KURALI gereği esnetme yapılmıyor.", len(filtrelenmis))
    if len(filtrelenmis) < 8:
        log.info("Hala az fon var (%s fon kaldı), ancak esnetme yapılmıyor.", len(filtrelenmis))

    n_filtre = len(filtrelenmis)
    log.info("Filtre sonrası kalan: %s (çıkarılan: %s)", n_filtre, n_dolu - n_filtre)

    # --- YENİ FİLTRE: Tüm zaman dilimlerinde (1Ay, 3Ay, 6Ay, 1Yıl) Kategori Ortalaması Üzerinde Olmalı ---
    # Kullanıcı talebi: "tüm zaman dilimlerinde kendi kategorsindeki ortalamadan yüksekse koy sadece"
    log.info("4. Kategori Ortalaması Filtresi (1Ay, 3Ay, 6Ay, 1Yıl)...")
    if "Şemsiye" in filtrelenmis.columns:
        # Kontrol edilecek periyotlar
        check_periods = [col for col in ["1_ay", "3_ay", "6_ay", "1_yil"] if col in filtrelenmis.columns]
        
        if check_periods:
            # Her şemsiye grubu için ortalamaları hesapla
            # HATA DÜZELTME: Ortalamayı 'dolu' (tüm pazar) üzerinden hesaplıyoruz ki gerçek benchmark olsun.
            # Filtrelenmiş liste üzerinden hesaplarsak "iyilerin ortalaması" olur, çıta çok yükselir.
            # Kullanıcının attığı ekran görüntüsü (Örn. Tefas/Fintables genel ortalaması) genel pazarı yansıtır.
            mask_all_above = pd.Series(True, index=filtrelenmis.index)
            
            for col in check_periods:
                # Kategori ortalaması (Tüm Veri Seti Üzerinden)
                market_avgs = dolu.groupby("Şemsiye")[col].mean()
                
                # Her fonun kendi kategorisinin ortalamasını getir
                cat_avg_threshold = filtrelenmis["Şemsiye"].map(market_avgs)
                
                # Fon getirisi ortalamadan küçükse False (elensin)
                # Kıyaslama: Fon >= Market Ortalaması
                # Hisse Senedi fonları için %2'lik ek bir "alfa" zorunluluğu (Kritik: IML gibi ortalamada kalanları elemek için)
                is_hisse = filtrelenmis["Şemsiye"].astype(str).str.contains("Hisse", na=False)
                threshold = cat_avg_threshold.copy()
                threshold.loc[is_hisse] = threshold.loc[is_hisse] * 1.02 # %2 daha iyi olmalı
                
                is_above = filtrelenmis[col] >= threshold
                
                # Global maskeyi güncelle (AND mantığı: hepsi iyi olmalı)
                mask_all_above = mask_all_above & is_above

            n_before_avg = len(filtrelenmis)
            filtrelenmis = filtrelenmis[mask_all_above].copy()
            
            # --- EMNİYET: 1Ay Getirisi Negatif Olanları Lider Listesinden ELEME ---
            if "1_ay" in filtrelenmis.columns:
                n_before_pos = len(filtrelenmis)
                filtrelenmis = filtrelenmis[filtrelenmis["1_ay"] > 0].copy()
                log.info("Pozitif Getiri Filtresi: %s fon negatif getiri nedeniyle elendi (Kalan: %s)", n_before_pos - len(filtrelenmis), len(filtrelenmis))
            
            log.info("Kategori Ortalaması Filtresi: %s fon ortalama altında kaldığı için elendi (Kalan: %s)", n_before_avg - len(filtrelenmis), len(filtrelenmis))
        else:
            log.info("Kategori ortalaması için yeterli zaman sütunu yok.")

    # --- KULLANICI ÖZEL TALEBİ: "Hisse fonuysa BIST'ten fazla getirecek" ---
    # Eğer bir hisse fonu BIST100'ün (1Ay, 3Ay) bir tık bile altında kalırsa anında elenir.
    log.info("4.5 MUTLAK BIST KURALLARI (Hisse Fonları BIST'i Yenmek Zorunda)...")
    try:
        from benchmark_config import BIST_100
        # Fintables değerlerinin ondalık (0.21) veya yüzde (21.0) bazlı olduğunu tespit et
        is_decimal = (filtrelenmis["1_ay"].abs().max() <= 15.0) if "1_ay" in filtrelenmis.columns else True
        multiplier = 1.0 if is_decimal else 100.0
        
        bist1_m = (BIST_100.get("1_ay") or 0) * multiplier
        bist3_m = (BIST_100.get("3_ay") or 0) * multiplier
        
        mask_bist_strict = pd.Series(True, index=filtrelenmis.index)
        is_hisse = filtrelenmis["Şemsiye"].astype(str).str.contains("Hisse", na=False)
        
        # Anlık BIST verileri 0'dan büyükse (geçerliyse) veya negatif ralli durumu varsa filtreyi uygula
        if bist1_m != 0 and "1_ay" in filtrelenmis.columns:
            mask_bist_strict = mask_bist_strict & (~is_hisse | (filtrelenmis["1_ay"] >= bist1_m))
        if bist3_m != 0 and "3_ay" in filtrelenmis.columns:
            mask_bist_strict = mask_bist_strict & (~is_hisse | (filtrelenmis["3_ay"] >= bist3_m))
            
        n_before_strict = len(filtrelenmis)
        filtrelenmis = filtrelenmis[mask_bist_strict].copy()
        
        elendiler = n_before_strict - len(filtrelenmis)
        if elendiler > 0:
            log.info(f"MUTLAK BIST KURALI: {elendiler} hisse fonu BIST'in kılı kılına altında kaldığı için çöpe atıldı (Örn: THF vb.)")
        else:
            log.info("Mutlak BIST kuralına takılan hisse fonu olmadı.")
    except Exception as e:
        log.warning(f"Mutlak BIST kuralı hatası: {e}")

    # --- YENİ FİLTRE: Göreceli İvme (Relative Momentum) - Boğa Piyasasında Endeks Takibi ---
    # Kullanıcı talebi: "yükselirken geride kalanı ne yapayım ben"
    log.info("5. Göreceli İvme Filtresi (Upside Capture)...")
    try:
        from benchmark_config import BIST_100
        is_decimal_rel = (filtrelenmis["1_ay"].abs().max() <= 15.0) if "1_ay" in filtrelenmis.columns else True
        multiplier_rel = 1.0 if is_decimal_rel else 100.0
        bist1_m = (BIST_100.get("1_ay") or 0) * multiplier_rel
        bist3_m = (BIST_100.get("3_ay") or 0) * multiplier_rel
        
        # Eğer piyasa trendi pozitifse ve endeks anlamlı yükselmişse
        if bist1_m > 2 or bist3_m > 5:
            log.info(f"Piyasa Yükseliş Trendi: BIST100 1M=%{bist1_m:.2f}, 3M=%{bist3_m:.2f}")
            # Şart: Fon, endeks getirisinin en az %75'ini yakalamış olmalı (Beta >= 0.75 Upside Capture)
            # Bu filtre laggard (hantal) fonları eler.
            capture_threshold = 0.75
            
            mask_rel = pd.Series(True, index=filtrelenmis.index)
            is_hisse_rel = filtrelenmis["Şemsiye"].astype(str).str.contains("Hisse", na=False)
            
            if bist1_m > 0:
                mask_rel = mask_rel & (~is_hisse_rel | (filtrelenmis["1_ay"] >= bist1_m * capture_threshold))
            if bist3_m > 0:
                mask_rel = mask_rel & (~is_hisse_rel | (filtrelenmis["3_ay"] >= bist3_m * capture_threshold))
            
            n_before_rel = len(filtrelenmis)
            filtrelenmis = filtrelenmis[mask_rel].copy()
            log.info("Göreceli İvme Filtresi: %s fon elendi (Kalan: %s)", n_before_rel - len(filtrelenmis), len(filtrelenmis))
            if len(filtrelenmis) == 0:
                log.warning("DİKKAT! Tüm fonlar Göreceli İvme aşamasında elendi. Piyasa çok kötü olabilir.")

    except Exception as e:
        log.warning(f"Göreceli ivme filtresi hatası: {e}")

    # Listeleri güncelle
    n_filtre = len(filtrelenmis)

    # --- DOH/Hantal Fon Filtresi (Mutlak BIST100 Upside Kuralı) ---
    try:
        from benchmark_config import BIST_100
        # Check if 1_ay/3_ay columns exist
        if "3_ay" in filtrelenmis.columns and "1_ay" in filtrelenmis.columns:
            b3_m = BIST_100.get("3_ay", 0.15)
            if b3_m > 0.10: # If bull market
                mask_doh = pd.Series(True, index=filtrelenmis.index)
                is_sd = filtrelenmis["Şemsiye"].astype(str).str.lower().str.contains("serbest|değişken|degisken", regex=True)
                # Ensure 3_ay is numeric
                filtrelenmis["3_ay_num"] = pd.to_numeric(filtrelenmis["3_ay"], errors="coerce").fillna(0)
                mask_doh = mask_doh & (~is_sd | (filtrelenmis["3_ay_num"] >= (b3_m * 0.80)))
                
                n_bf = len(filtrelenmis)
                filtrelenmis = filtrelenmis[mask_doh].copy()
                filtrelenmis.drop(columns=["3_ay_num"], inplace=True)
                if len(filtrelenmis) < n_bf:
                    log.info(f"Hantal Serbest/Değişken Fon Filtresi: {n_bf - len(filtrelenmis)} fon elendi (BIST100 %80'inin altında kalanlar)")
    except Exception as e:
        log.warning(f"Hantal fon filtresi hatası: {e}")

    # --- Stopaj Filtresi: Hisse senedi dışı fonları çıkar (%%10 stopaj) ---
    # Kullanıcı talebi: Stopaj olan fonlar listeden çıkarılsın.
    # Ancak PBR gibi 'Değişken' fonlar veya TLY gibi 'Serbest'/'Karma' fonlar analiz dışı kalmasın.
    if "stopaj_var" in filtrelenmis.columns:
        n_before_stopaj = len(filtrelenmis)
        # Kural: Hisse senedi yoğun (%0 stopaj) veya Değişken/Serbest/Karma ise kalsın
        semsiye_str_lower = filtrelenmis["Şemsiye"].astype(str).str.lower()
        is_exempt = semsiye_str_lower.str.contains("değişken", na=False) | \
                    semsiye_str_lower.str.contains("serbest", na=False) | \
                    semsiye_str_lower.str.contains("karma", na=False)
        
        stopajsiz_veya_istisna = (~filtrelenmis["stopaj_var"].fillna(False)) | is_exempt
        
        filtered_list = filtrelenmis[stopajsiz_veya_istisna]
        if len(filtered_list) >= 5:
            filtrelenmis = filtered_list.copy()
            log.info("Stopaj Filtresi (Değişken hariç): %s fon elendi (Kalan: %s fon)", n_before_stopaj - len(filtrelenmis), len(filtrelenmis))
        else:
            log.info("Stopaj Filtresi: Kalan fon sayısı çok az (%s), stopaj filtresi uygulanmıyor.", len(filtered_list))

    log.info("3. Sıralama (Haftalık performansa göre, filtreler uygulanmış)...")
    sonuc = siralama_1_hafta(filtrelenmis)

    if 'cashflow_df' in locals() and cashflow_df is not None and "Kod" in sonuc.columns:
        # HATA DÜZELTMESİ: 'cashflow_filtre' yerine orijinal 'cashflow_df' kullan ki 
        # negatif akışı olan ama ivmeli fonların da verisi gelsin (PHE gibi)
        ek_cashflow = [c for c in CASHFLOW_COLS if c in cashflow_df.columns and c != "Kod"]
        if ek_cashflow:
            # Standartlaştırma
            cashflow_df["Kod"] = cashflow_df["Kod"].astype(str).str.strip().str.upper()
            sonuc = sonuc.merge(cashflow_df[["Kod"] + ek_cashflow], on="Kod", how="left")
            log.info("Cashflow (Tam Liste) birleştirildi (%s sütun)", len(ek_cashflow))
    else:
        ek_cashflow = []

    # Cashflow 1 haftalık (opsiyonel): aynı yapı, sütunlar " (1 hafta)" soneki ile eklenir
    # API modunda haftalık cashflow şimdilik yok veya c_df içinde gelmiyor, o yüzden pas geçiyoruz
    # Fintables modunda da şimdilik haftalık cashflow ayrı çekilmiyor (sadece tek tablo var)
    if not args.api and not args.fintables and 'cashflow_haftalik_path' in locals() and cashflow_haftalik_path and cashflow_haftalik_path.exists() and "Kod" in sonuc.columns:
        cashflow_haftalik_df = load_fintables_cashflow(cashflow_haftalik_path)
        if cashflow_haftalik_df is not None and "Kod" in cashflow_haftalik_df.columns:
            haftalik_cols = [c for c in ["Net Giriş / Çıkış", "Fon Toplam Değeri", "Yatırımcı Sayısı (%)"] if c in cashflow_haftalik_df.columns]
            if haftalik_cols:
                rename_haftalik = {c: c + " (1 hafta)" for c in haftalik_cols}
                df_h = cashflow_haftalik_df[["Kod"] + haftalik_cols].rename(columns=rename_haftalik)
                sonuc = sonuc.merge(df_h, on="Kod", how="left")
                ek_cashflow = ek_cashflow + [c + " (1 hafta)" for c in haftalik_cols]
                log.info("Cashflow (1 haftalık) birleştirildi: %s (%s sütun)", cashflow_haftalik_path.name, len(haftalik_cols))

    # Çoklu dönem sıralama + Cashflow Entegrasyonu (TEFAS Nokta-Atışı)
    log.info("TEFAS üzerinden 2-3 haftalık veriler ve Multi-Timeframe CashFlow (1w/2w/3w/1m) zenginleştiriliyor...")
    import tefas_util
    # Master evreni (dolu) zenginleştiriyoruz ki tüm fonların cashflow metrikleri (Serbest, Değişken, vs) sisteme girsin
    dolu = tefas_util.enrich_with_tefas(dolu, top_n=2500) 
    
    # Yeni cashflow metriklerini filtrelenmis DataFrame'ine de aktar
    flow_cols = ["flow_1d_t", "flow_1w_t", "flow_2w_t", "flow_3w_t", "flow_1m_t",
                 "vol_1d_t", "vol_1w_t", "vol_2w_t", "vol_3w_t", "vol_1m_t"]
    log.info("DEBUG flow_cols in dolu: %s", [c for c in flow_cols if c in dolu.columns])
    for c in flow_cols:
        if c in dolu.columns:
            filtrelenmis[c] = filtrelenmis["Kod"].map(dolu.drop_duplicates("Kod").set_index("Kod")[c])
            if "Kod" in sonuc.columns: # sonuc DataFrame'i daha önce tanımlandıysa ona da aktar
                sonuc[c] = sonuc["Kod"].map(dolu.drop_duplicates("Kod").set_index("Kod")[c])

    log.info("Evrensel Sıralama hesaplanıyor (1W, 2W, 3W, 1M)...")
    print("PROGRESS:70:Kritik momentum sıralamaları oluşturuluyor...", flush=True)
    valid_ranks = []
    tf_mapping = [
        ("iso_1w", "1_hafta", "rank_1hafta"),
        ("iso_2w", "2_hafta", "rank_2hafta"),
        ("iso_3w", "3_hafta", "rank_3hafta"),
        ("iso_4w", "1_ay", "rank_1ay")
    ]
    
    for i, (iso_col, cum_col, rank_col) in enumerate(tf_mapping):
        prog_val = 70 + (i * 2)
        print(f"PROGRESS:{prog_val}:{iso_col.capitalize()} izole sıralaması yapılıyor...", flush=True)
        # Fallback to cumulative if isolated is missing
        target_col = iso_col if iso_col in dolu.columns and dolu[iso_col].notna().any() else cum_col
        
        if target_col in dolu.columns:
            if dolu[target_col].notna().any():
                # BÜTÜN FONLARI (dolu) PUANLA Kİ AES, GTZ GİBİLER FİLTRE DIŞI KALMASIN
                dolu[rank_col] = dolu[target_col].rank(ascending=False, method="min").fillna(9999).astype(int)
                valid_ranks.append(rank_col)
            else:
                log.info("%s için evrensel veri yok, sıralama atlanıyor.", target_col)
                dolu[rank_col] = 9999
    
    if valid_ranks:
        # Bütün fonların rank skorlarını hesapla
        n_valid = dolu[valid_ranks].notna().sum(axis=1).clip(lower=1)
        rank_sum = dolu[valid_ranks].fillna(9999).sum(axis=1)
        # Normalize: kaç geçerli periyod varsa ona bölüp tekrar 4 ile çarp
        dolu["rank_score_total"] = (rank_sum / n_valid * len(valid_ranks)).round(1)
        dolu["rank_score_w1_m1"] = dolu["rank_score_total"]
        dolu["siralama"] = dolu["rank_1hafta"] if "rank_1hafta" in dolu.columns else (dolu["rank_1ay"] if "rank_1ay" in dolu.columns else 9999)
        if "on_filtre_gec" not in dolu.columns:
            dolu["on_filtre_gec"] = False
        else:
            dolu["on_filtre_gec"] = dolu["on_filtre_gec"].fillna(False)

        # Filtrelenmiş (momentum/hacim testi geçecek olan) listeye de bu evrensel skorları kopyalayalım
        rank_cols_to_merge = ["rank_score_total", "rank_score_w1_m1", "siralama"] + valid_ranks
        for c in rank_cols_to_merge:
            if c in dolu.columns:
                # Kodları eşleştirerek Evrensel Sıramayı aktar
                filtrelenmis[c] = filtrelenmis["Kod"].map(dolu.drop_duplicates("Kod").set_index("Kod")[c])
        
        filtrelenmis["on_filtre_gec"] = True

        # --- Phase 35: Final enrichment merge from 'dolu' (full universe with risk/labels) ---
        e_cols = [c for c in ["FlowRatio", "zskor_1ay", "sharpe_orani", "beta_bist100", "likidite_dusuk", "growth_etiket", "karar_ozeti", "neden_ilk10", 
                              "flow_1d_t", "flow_1w_t", "flow_2w_t", "flow_3w_t", "flow_1m_t",
                              "vol_1d_t", "vol_1w_t", "vol_2w_t", "vol_3w_t", "vol_1m_t"] if c in dolu.columns]
        if e_cols:
            sonuc = sonuc.drop(columns=[c for c in e_cols if c in sonuc.columns], errors="ignore")
            sonuc = sonuc.merge(dolu[["Kod"] + e_cols], on="Kod", how="left")
            log.info("Final zenginleştirme (dolu -> sonuc) tamamlandı.")

        for c in (["rank_score_total", "rank_score_w1_m1", "siralama"] + valid_ranks):
            if c in dolu.columns:
                dolu[c] = dolu[c].fillna(9999)
        
        # Sort filtrelenmis
        filtrelenmis = filtrelenmis.sort_values("rank_score_total", ascending=True).reset_index(drop=True)
        
        # FINAL STEP: Ensure 'sonuc' also gets these ranks if it exists
        # This is where the '–' bug often happens
        if 'Kod' in sonuc.columns:
            safe_cols = ["Kod"] + [c for c in rank_cols_to_merge if c in filtrelenmis.columns]
            sonuc = sonuc.drop(columns=[c for c in rank_cols_to_merge if c in sonuc.columns and c != "Kod"], errors="ignore")
            sonuc = sonuc.merge(filtrelenmis[safe_cols], on="Kod", how="left")
            for c in (["rank_score_total", "rank_score_w1_m1", "siralama"] + valid_ranks):
                if c in sonuc.columns:
                    sonuc[c] = sonuc[c].fillna(9999)

    # --- Phase 35: Data Enrichment ---
    # User Request: Preserve the 4-point total rank calculated above
    preserved_total_score = None
    if "rank_score_total" in filtrelenmis.columns:
        preserved_total_score = filtrelenmis[["Kod", "rank_score_total", "rank_score_w1_m1"] + valid_ranks].copy()

    # 3. Sıralama (Haftalık performansa göre, filtreler uygulanmış)
    sonuc = siralama_1_hafta(filtrelenmis)
    
    # Restore the 4-point rankings to 'sonuc' (Crucial for bot display)
    if preserved_total_score is not None:
        sonuc = sonuc.drop(columns=[c for c in preserved_total_score.columns if c in sonuc.columns and c != "Kod"], errors="ignore")
        sonuc = sonuc.merge(preserved_total_score, on="Kod", how="left")

    # Sort by the restored 4-point rank score (lower is better)
    if "rank_score_total" in sonuc.columns:
        sonuc = sonuc.sort_values("rank_score_total", ascending=True).reset_index(drop=True)
    
    log.info("Final sıralama yapıldı (%s fon)", len(sonuc))

    # Cashflow risk etiketi
    if "Net Giriş / Çıkış" in sonuc.columns:
        net = sonuc["Net Giriş / Çıkış"]
        net_pos = net[net >= 0]
        if len(net_pos) > 0:
            ust_esik = net_pos.quantile(0.80)
            sonuc["cashflow_etiket"] = sonuc.apply(
                lambda r: "aşırı giriş" if pd.notna(r.get("Net Giriş / Çıkış")) and r["Net Giriş / Çıkış"] >= ust_esik else "normal",
                axis=1,
            )
        else:
            sonuc["cashflow_etiket"] = "normal"
    else:
        sonuc["cashflow_etiket"] = ""

    # Growth (portföy büyümesi)
    growth_df = None
    if args.api or args.fintables:
         growth_df = g_df if 'g_df' in locals() else None 
    else:
         growth_path = Path(args.growth_path) if args.growth_path else _varsayilan_growth_path()
         growth_df = load_fintables_growth(growth_path)
         
    ek_growth = []
    if growth_df is not None and "Kod" in growth_df.columns:
        growth_cols = [c for c in ["Portföy (%)", "Dolaşımdaki Pay (%)"] if c in growth_df.columns]
        if growth_cols:
            sonuc = sonuc.merge(growth_df[["Kod"] + growth_cols], on="Kod", how="left")
            ek_growth = growth_cols
            if args.api:
                g_name = "API_GROWTH"
            elif args.fintables:
                g_name = "FINTABLES_GROWTH"
            else:
                g_name = growth_path.name
            # g_name variable is already set in the previous block
            log.info("Growth birleştirildi: %s (%s sütun)", g_name, len(growth_cols))
    # Growth (portföy büyümesi)
    if "Portföy (%)" in sonuc.columns:
        portfoy = sonuc["Portföy (%)"].dropna()
        if len(portfoy) > 0:
            ust_esik = portfoy.quantile(0.80)
            sonuc["growth_etiket"] = sonuc.apply(
                lambda r: "güçlü büyüme" if pd.notna(r.get("Portföy (%)")) and r["Portföy (%)"] >= ust_esik
                else ("küçülen portföy" if pd.notna(r.get("Portföy (%)")) and r["Portföy (%)"] < 0 else "normal"),
                axis=1,
            )
        else:
            sonuc["growth_etiket"] = "normal"
    else:
        sonuc["growth_etiket"] = ""

    # Momentum ivme skoru
    if all(c in sonuc.columns for c in ["1_ay", "3_ay", "6_ay"]):
        sonuc["momentum_ivme_1ay"] = sonuc["1_ay"] > (sonuc["3_ay"] / 3.0)
        sonuc["momentum_ivme_3ay"] = sonuc["3_ay"] > (sonuc["6_ay"] / 2.0)
        sonuc["momentum_ivme_ok"] = sonuc["momentum_ivme_1ay"] & sonuc["momentum_ivme_3ay"]
        sonuc["momentum_ivme_etiket"] = sonuc["momentum_ivme_ok"].map(lambda x: "ivmeleniyor" if x else "normal")
    else:
        sonuc["momentum_ivme_ok"] = False
        sonuc["momentum_ivme_etiket"] = ""

    # --- FlowRatio = Net Giriş / Fon Toplam Değeri (spec) ---
    # Calc FlowRatio on 'dolu' first to ensure it's in the final Excel report
    if "Net Giriş / Çıkış" in dolu.columns and "Fon Toplam Değeri" in dolu.columns:
        ftd_dolu = dolu["Fon Toplam Değeri"].replace(0, float("nan"))
        dolu["FlowRatio"] = (dolu["Net Giriş / Çıkış"] / ftd_dolu).round(4)
        dolu["smart_money_oran"] = dolu["FlowRatio"]
        log.info("FlowRatio bütün evrene (dolu) hesaplandı.")

    # Apply to sonuc too
    if "Net Giriş / Çıkış" in sonuc.columns and "Fon Toplam Değeri" in sonuc.columns:
        ftd = sonuc["Fon Toplam Değeri"].replace(0, float("nan"))
    # --- Low base: tek boolean + tek açıklama (FTD alt %20 veya Portföy/Yatırımcı % > 100) ---
    sonuc["low_base"] = False
    sonuc["low_base_aciklama"] = ""
    ftd_alt20 = pd.Series(False, index=sonuc.index)
    if "Fon Toplam Değeri" in sonuc.columns:
        ftd_ser = sonuc["Fon Toplam Değeri"].replace(0, float("nan"))
        valid = ftd_ser.dropna()
        if len(valid) > 0:
            alt20 = valid.quantile(0.20)
            ftd_alt20 = (ftd_ser.fillna(float("inf")) <= alt20)
    port_high = (sonuc["Portföy (%)"].fillna(0) > 100) if "Portföy (%)" in sonuc.columns else pd.Series(False, index=sonuc.index)
    yat_high = (sonuc["Yatırımcı Sayısı (%)"].fillna(0) > 100) if "Yatırımcı Sayısı (%)" in sonuc.columns else pd.Series(False, index=sonuc.index)
    sonuc["low_base"] = ftd_alt20 | port_high | yat_high
    def _low_base_acik(r: pd.Series) -> str:
        parts = []
        if r.get("_ftd_alt20"):
            parts.append("Fon Toplam Değeri alt %20")
        if r.get("Portföy (%)", 0) > 100:
            parts.append("Portföy % aşırı büyüme")
        if r.get("Yatırımcı Sayısı (%)", 0) > 100:
            parts.append("Yatırımcı % aşırı büyüme")
        return "; ".join(parts)
    sonuc["_ftd_alt20"] = ftd_alt20
    sonuc["low_base_aciklama"] = sonuc.apply(_low_base_acik, axis=1)
    sonuc.drop(columns=["_ftd_alt20"], inplace=True, errors="ignore")

    # --- Zombi Fon: Yıllık getiri çok yüksek ama yatırımcı sayısı son dönemde düşmüş (kurumsal çıkış riski) ---
    ZOMBI_1YIL_ESIK = 1.0   # %100 üzeri yıllık getiri
    ZOMBI_YATIRIMCI_DUSUS_ESIK = -5.0  # Yatırımcı Sayısı (%) < -5 → %5'ten fazla düşüş
    sonuc["zombi_fon"] = False
    sonuc["zombi_fon_aciklama"] = ""
    if "1_yil" in sonuc.columns and "Yatırımcı Sayısı (%)" in sonuc.columns:
        yat = pd.to_numeric(sonuc["Yatırımcı Sayısı (%)"], errors="coerce")
        yil_yuksek = (sonuc["1_yil"].fillna(0) > ZOMBI_1YIL_ESIK)
        yat_dusuk = (yat < ZOMBI_YATIRIMCI_DUSUS_ESIK)
        sonuc["zombi_fon"] = yil_yuksek & yat_dusuk
        sonuc.loc[sonuc["zombi_fon"], "zombi_fon_aciklama"] = "Yıllık getiri çok yüksek; yatırımcı sayısı düşmüş (Zombi riski: kurumsal çıkış sonrası likidite/heyecan azalabilir)."

    # --- AUM / Likidite (YUKARI TAŞINDI - Phase 35) ---

    # --- Dead Momentum (Ölü Momentum) – hard-code: 1_yil_getiri > 1_ay_getiri * 10 → final_aday_listesi'nden dışla ---
    # Sistem kuralı: ITC gibi yıllık %500 yapıp son 1 ayda yataya saran fonlar listeden temizlenir (yorgun_dev = True).
    sonuc["yorgun_dev"] = False
    sonuc["yorgun_dev_aciklama"] = ""
    if "1_yil" in sonuc.columns and "1_ay" in sonuc.columns:
        yil = sonuc["1_yil"].fillna(0)
        ay1 = sonuc["1_ay"].fillna(0)
        yorgun = yil > (ay1 * 10)  # Dead Momentum: 1_yıl > 1_ay * 10
        sonuc["yorgun_dev"] = yorgun
        sonuc.loc[sonuc["yorgun_dev"], "yorgun_dev_aciklama"] = "Dead Momentum (Ölü Momentum): 1 yıl > 1 ay*10. Final/Momentum Aday listesine alınmaz."

    # --- Yönetim şirketi (varlık çakışma denetimi): fon_adi ilk 2 kelimesi (örn. PUSULA PORTFÖY, AKTİF PORTFÖY) ---
    if "fon_adi" in sonuc.columns:
        sonuc["yonetim_sirketi"] = sonuc["fon_adi"].astype(str).str.split().str[:2].str.join(" ")
    else:
        sonuc["yonetim_sirketi"] = ""

    # --- Sentetik Sharpe (oynaklık proxy): 1 Ay - 1 Hafta farkı büyük = sallantılı → Sharpe puanı düşük; istikrarlı yükselen = yüksek ---
    sonuc["oynaklik_proxy"] = float("nan")
    sonuc["sharpe_sentetik"] = float("nan")
    if "1_ay" in sonuc.columns and "1_hafta" in sonuc.columns:
        ay1 = sonuc["1_ay"].fillna(0)
        h1 = sonuc["1_hafta"].fillna(0)
        oynaklik = (ay1 - h1).abs()
        sonuc["oynaklik_proxy"] = oynaklik.round(4)
        # Sharpe_sentetik = getiri / (oynaklik + küçük payda); istikrarlı = yüksek
        sonuc["sharpe_sentetik"] = (ay1 / (oynaklik + 0.01)).round(4)

    # --- Beta etiketi (sentetik): Hisse fonları 1 ay getirisi vs BIST100; endeksten fazla ivmelenen = Yüksek Beta/Momentum Lideri ---
    # --- Defansif Mod: BIST100 1 ay getirisi düşükse hisse ağırlığını azalt, PPF artır önerisi ---
    endeks_1ay = 0.15
    try:
        from benchmark_config import BIST_100
        endeks_1ay = BIST_100.get("1_ay", 0.15)
    except Exception:
        pass
    defansif_mod_onerisi = endeks_1ay < 0.05  # %5 altı = defansif mod
    sonuc["beta_momentum_etiket"] = ""
    if "1_ay" in sonuc.columns and "Şemsiye" in sonuc.columns:
        hisse_mask = sonuc["Şemsiye"].astype(str).str.lower().str.contains("hisse", na=False)
        sonuc.loc[hisse_mask & (sonuc["1_ay"].fillna(0) > endeks_1ay), "beta_momentum_etiket"] = "Yüksek Beta/Momentum Lideri"
        sonuc.loc[hisse_mask & (sonuc["1_ay"].fillna(0) <= endeks_1ay), "beta_momentum_etiket"] = "normal"

    # --- Maximum Drawdown (1 ay): Günlük veri geldiğinde 1 ay içindeki en kötü gün hesaplanacak; şimdilik placeholder ---
    if "max_drawdown_1ay_pct" not in sonuc.columns:
        if "oynaklik_proxy" in sonuc.columns:
            sonuc["max_drawdown_1ay_pct"] = (sonuc["oynaklik_proxy"].fillna(0) * -100).round(2)
        else:
            sonuc["max_drawdown_1ay_pct"] = 0.0

    # --- Sharpe Oranı (gerçek): Günlük seri geldiğinde hesaplanacak; şimdilik sharpe_sentetik kullanılabilir ---
    if "sharpe_orani" not in sonuc.columns:
        if "sharpe_sentetik" in sonuc.columns:
            sonuc["sharpe_orani"] = sonuc["sharpe_sentetik"].fillna(0.0)
        else:
            sonuc["sharpe_orani"] = 0.0
    
    # Ensure zskor_1ay is not nan for candidates
    if "zskor_1ay" in sonuc.columns:
        sonuc["zskor_1ay"] = sonuc["zskor_1ay"].fillna(0.0)
    else:
        if "1_ay" in sonuc.columns and "oynaklik_proxy" in sonuc.columns:
            # Synthetic Z-score approximation
            sonuc["zskor_1ay"] = (sonuc["1_ay"].fillna(0) * 10).round(2)
        else:
            sonuc["zskor_1ay"] = 0.0

    # --- Beta (BIST100): Eksik verileri rasyonel bir sentetik beta ile onar (Limitli) ---
    if "beta_bist100" not in sonuc.columns:
        if "1_ay" in sonuc.columns:
            # Paydanın 0'a çok yakın olup saçma sonuçlar vermesini engelle (|0.05| minimum oynaklık varsayımı)
            # İYİLEŞTİRME: Yönün/İşaretin ters dönmemesi için daima mutlak değerlikten böleriz.
            safe_endeks = max(abs(endeks_1ay), 0.05)
            raw_beta = (sonuc["1_ay"].fillna(0) / safe_endeks)
            # Beta -1.0 ile 3.0 arasına hapsedilir
            sonuc["beta_bist100"] = raw_beta.clip(-1.0, 3.0).round(2)
        else:
            sonuc["beta_bist100"] = 0.0
    else:
        # Daha önceden 0.0 doldurulmuş risk_df verisini sentetige çevir
        import numpy as np
        if "1_ay" in sonuc.columns:
            safe_endeks = max(abs(endeks_1ay), 0.05)
            raw_beta = (sonuc["1_ay"].fillna(0) / safe_endeks).clip(-1.0, 3.0).round(2)
            sonuc['beta_bist100'] = sonuc['beta_bist100'].replace(0.0, np.nan).fillna(raw_beta)


    # --- Sektör rotasyon: Şemsiye bazlı ortalama 1 ay; en yüksek ortalamaya sahip sektör = +1 skor ---
    if "Şemsiye" in dolu.columns and "1_ay" in dolu.columns:
        sektor_ort = dolu.groupby("Şemsiye", dropna=False)["1_ay"].transform("mean")
        dolu["sektor_1ay_ort"] = (sektor_ort * 100).round(2)
        sektor_ortalari = dolu.groupby("Şemsiye")["1_ay"].mean().sort_values(ascending=False)
        lider_1_sektor = set(sektor_ortalari.head(1).index.tolist())
        lider_3_sektor = set(sektor_ortalari.head(3).index.tolist())
        dolu["sektor_momentum_etiket"] = dolu["Şemsiye"].apply(
            lambda s: "lider_sektor" if s in lider_3_sektor else "normal"
        )
        dolu["_lider_1_sektor"] = dolu["Şemsiye"].isin(lider_1_sektor)
    else:
        dolu["sektor_1ay_ort"] = float("nan")
        dolu["sektor_momentum_etiket"] = ""
        dolu["_lider_1_sektor"] = False

    # --- Alfa: Fonun şemsiye ortalamasından sapması ---
    if "Şemsiye" in dolu.columns:
        for col, alfa_col in [("1_ay", "alfa_1_ay_pct"), ("3_ay", "alfa_3_ay_pct"), ("6_ay", "alfa_6_ay_pct"), ("1_yil", "alfa_1_yil_pct")]:
            if col in dolu.columns:
                sem_ort = dolu.groupby("Şemsiye", dropna=False)[col].transform("mean")
                dolu[alfa_col] = ((dolu[col] - sem_ort) * 100).round(2)
            else:
                dolu[alfa_col] = float("nan")

    # --- Skorlama ---
    dolu["skor_ivme_hizlanan"] = 0
    dolu["skor_ivme_stabil"] = 0
    if all(c in dolu.columns for c in ["1_ay", "3_ay", "6_ay"]):
        dolu["skor_ivme_hizlanan"] = (dolu["1_ay"] > (dolu["3_ay"] / 3.0)).astype(int)
        dolu["skor_ivme_stabil"] = ((dolu["3_ay"] / 3.0) >= (dolu["6_ay"] / 6.0)).astype(int)
        dolu["momentum_acceleration_score"] = dolu["skor_ivme_hizlanan"] + dolu["skor_ivme_stabil"]
    else:
        dolu["momentum_acceleration_score"] = 0
    
    if "FlowRatio" in dolu.columns:
        dolu["skor_smart_money"] = (dolu["FlowRatio"].fillna(0) > 0.15).astype(int)
    else:
        dolu["skor_smart_money"] = 0
    if "Portföy (%)" in dolu.columns and "Yatırımcı Sayısı (%)" in dolu.columns:
        dolu["skor_portfoy_yatirimci"] = (dolu["Portföy (%)"].fillna(0) > dolu["Yatırımcı Sayısı (%)"].fillna(0)).astype(int)
    else:
        dolu["skor_portfoy_yatirimci"] = 0
    
    dolu["skor_sektor"] = dolu["_lider_1_sektor"].astype(int)
    dolu["toplam_skor"] = (
        dolu["skor_ivme_hizlanan"] + dolu["skor_ivme_stabil"] + dolu["skor_smart_money"]
        + dolu["skor_portfoy_yatirimci"] + dolu["skor_sektor"]
    )
    
    # AUM Puanı
    dolu["aum_puan_carpani"] = 1.0
    if "Fon Toplam Değeri" in dolu.columns:
        ftd_ag = pd.to_numeric(dolu["Fon Toplam Değeri"], errors="coerce")
        dolu.loc[(ftd_ag > 0) & (ftd_ag < 100_000_000), "aum_puan_carpani"] = 0.8
        dolu.loc[(ftd_ag >= 1_000_000_000), "aum_puan_carpani"] = 1.2
    dolu["toplam_skor_agirlikli"] = (dolu["toplam_skor"] * dolu["aum_puan_carpani"]).round(2)

    # --- Karar Özetleri (Reasoning) ---
    def _karar_ozeti(row: pd.Series) -> str:
        # User Request: Show 1H, 2H, 3H and 1A ranks
        r1 = row.get("rank_1hafta"); r1_s = str(int(r1)) if pd.notna(r1) and int(r1) < 9000 else "–"
        r2 = row.get("rank_2hafta"); r2_s = str(int(r2)) if pd.notna(r2) and int(r2) < 9000 else "–"
        r3 = row.get("rank_3hafta"); r3_s = str(int(r3)) if pd.notna(r3) and int(r3) < 9000 else "–"
        r4 = row.get("rank_1ay"); r4_s = str(int(r4)) if pd.notna(r4) and int(r4) < 9000 else "–"

        ay3 = row.get("3_ay"); ay3_pct = f"%{float(ay3)*100:.2f}" if pd.notna(ay3) else "–"
        fr = row.get("FlowRatio", 0); fr_pct = f"%{float(fr)*100:.2f}" if pd.notna(fr) else "–"
        sm_type = row.get("smart_money_type", "denge")
        acc_val = row.get("momentum_acceleration_score")
        acc = str(int(acc_val)) if pd.notna(acc_val) else "0"
        lb = "Evet" if row.get("low_base") else "Hayır"
        alfa1 = row.get("alfa_1_ay_pct")
        alfa_s = f"{float(alfa1):+.2f} pp" if pd.notna(alfa1) else "–"
        return f"1H:{r1_s}, 2H:{r2_s}, 3H:{r3_s}, 1A:{r4_s}. sırada. 3 ay {ay3_pct}. FlowRatio {fr_pct}. Smart money: {sm_type}. İvme skoru: {acc}. Low base riski: {lb}. Alfa 1ay: {alfa_s}."

    def _neden_ilk10(row: pd.Series) -> str:
        # User Request: Consistent 4-rank display
        r1 = row.get("rank_1hafta"); r1_s = str(int(r1)) if pd.notna(r1) and int(r1) < 9000 else "–"
        r2 = row.get("rank_2hafta"); r2_s = str(int(r2)) if pd.notna(r2) and int(r2) < 9000 else "–"
        r3 = row.get("rank_3hafta"); r3_s = str(int(r3)) if pd.notna(r3) and int(r3) < 9000 else "–"
        r4 = row.get("rank_1ay"); r4_s = str(int(r4)) if pd.notna(r4) and int(r4) < 9000 else "–"

        ay1 = row.get("1_ay"); ay1_pct = f"%{float(ay1)*100:.2f}" if pd.notna(ay1) else "–"
        acc_val = row.get("momentum_acceleration_score", 0)
        ivme_label = "nötr"
        if acc_val >= 1.5: ivme_label = "güçlü (hızlanıyor)"
        elif acc_val >= 0.5: ivme_label = "pozitif (stabil)"
        
        fr = row.get("FlowRatio", 0); fr_pct = f"%{float(fr)*100:.2f}" if pd.notna(fr) else "–"
        g = row.get("growth_etiket", "") or "normal"; sk = row.get("sektor_momentum_etiket", "") or "normal"; cf = row.get("cashflow_etiket", "") or "normal"
        return f"1H:{r1_s}, 2H:{r2_s}, 3H:{r3_s}, 1A:{r4_s}. sırada, 1A getiri {ay1_pct}. İvme {ivme_label} (Skor: {int(acc_val) if pd.notna(acc_val) else 0}), FlowRatio {fr_pct}. Growth: {g}, sektör: {sk}, cashflow: {cf}."

    dolu["karar_ozeti"] = dolu.apply(_karar_ozeti, axis=1)
    dolu["neden_ilk10"] = dolu.apply(_neden_ilk10, axis=1)

    # --- Haftalık delta: önceki çalıştırma snapshot'ı yükle, sıra ve net giriş değişimini hesapla ---
    snapshot_path = out_dir / "onceden_hafta_snapshot.json"
    once_fonlar = {}
    once_sektor_lider = ""
    if snapshot_path.exists():
        try:
            with open(snapshot_path, "r", encoding="utf-8") as f:
                snap = json.load(f)
            once_fonlar = snap.get("fonlar", {})
            once_sektor_lider = snap.get("sektor_lider", "")
        except Exception:
            once_fonlar = {}
    sonuc["haftalik_sira_oncesi"] = None
    sonuc["haftalik_sira_degisimi"] = None
    sonuc["haftalik_net_giris_degisimi"] = None
    if "Kod" in sonuc.columns:
        for i in sonuc.index:
            kod = sonuc.at[i, "Kod"]
            if kod in once_fonlar:
                o = once_fonlar[kod]
                s_oncesi = o.get("siralama")
                ng_oncesi = o.get("net_giris")
                if s_oncesi is not None:
                    sonuc.at[i, "haftalik_sira_oncesi"] = s_oncesi
                    s_simdi = sonuc.at[i, "siralama"] if "siralama" in sonuc.columns else None
                    if pd.notna(s_simdi):
                        sonuc.at[i, "haftalik_sira_degisimi"] = int(s_oncesi) - int(s_simdi)  # + = yukarı çıktı
                if ng_oncesi is not None and "Net Giriş / Çıkış" in sonuc.columns:
                    ng_simdi = sonuc.at[i, "Net Giriş / Çıkış"]
                    if pd.notna(ng_simdi):
                        try:
                            sonuc.at[i, "haftalik_net_giris_degisimi"] = float(ng_simdi) - float(ng_oncesi)
                        except (TypeError, ValueError):
                            pass

    puan_cols = [c for c in sonuc.columns if c.startswith("puan_")]
    # 1 hafta varsa sıralamada 1_ay'dan önce göster
    tf_display = (["1_hafta"] if "1_hafta" in sonuc.columns else []) + list(TIMEFRAMES)
    display_cols = ["rank_1ay", "rank_1hafta", "rank_2hafta", "rank_3hafta", "siralama", "rank_score_total", "rank_score_w1_m1", "fon_adi", "toplam_puan", "score_1ay", "karar_ozeti", "neden_ilk10"] + tf_display + puan_cols
    if "2_hafta" in sonuc.columns:
        display_cols.insert(display_cols.index("1_ay"), "2_hafta")
    if "3_hafta" in sonuc.columns:
        display_cols.insert(display_cols.index("1_ay"), "3_hafta")
    if "Şemsiye" in sonuc.columns:
        display_cols.insert(2, "Şemsiye")
    if "Kod" in sonuc.columns:
        display_cols.insert(display_cols.index("fon_adi") + 1, "Kod")
    display_cols = display_cols + [c for c in ek_cashflow if c in sonuc.columns]
    display_cols = display_cols + [c for c in ek_growth if c in sonuc.columns]
    
    # --- PHASE 35: Standardizing Global Metrics (Found by PM review) ---
    extra_metrics = ["FlowRatio", "zskor_1ay", "sharpe_orani", "beta_bist100", "smart_money_type", "likidite_dusuk", 
                     "flow_1d_t", "flow_1w_t", "flow_2w_t", "flow_3w_t", "flow_1m_t", 
                     "vol_1d_t", "vol_1w_t", "vol_2w_t", "vol_3w_t", "vol_1m_t"]
    display_cols = display_cols + [c for c in extra_metrics if c not in display_cols]
    for c in ["siralama_3_ay", "siralama_6_ay", "siralama_1_yil", "ortalama_siralama_skor", "cashflow_etiket", "growth_etiket",
              "momentum_ivme_ok", "momentum_ivme_etiket", "smart_money_oran", "FlowRatio", "smart_money_type", "momentum_acceleration_score",
              "deceleration_flag", "low_base", "low_base_aciklama", "zombi_fon", "zombi_fon_aciklama", "likidite_dusuk", "likidite_etiket", "flowratio_spekulatif_zayif", "flowratio_etiket", "yorgun_dev", "yorgun_dev_aciklama", "oynaklik_proxy", "sharpe_sentetik", "sharpe_orani", "beta_momentum_etiket", "beta_bist100", "vix_level", "ema5_trend", "vix_signal", "flow_divergence", "gizli_momentum", "momentum_decay_sari_alarm", "momentum_decay_aciklama", "zskor_1ay", "asiri_isinmis", "yonetim_ucreti_pct", "net_verimlilik_skoru", "max_drawdown_1ay_pct",
              "alfa_1_ay_pct", "alfa_3_ay_pct", "alfa_6_ay_pct", "alfa_1_yil_pct",
              "1ay_rank", "rank_1ay", "out_of_top15_flag", "para_tipi_etiket", "sektor_1ay_ort", "sektor_momentum_etiket",
              "on_filtre_gec", "skor_ivme_hizlanan", "skor_ivme_stabil", "skor_smart_money", "skor_portfoy_yatirimci", "skor_sektor", "toplam_skor", "toplam_skor_agirlikli", "aum_puan_carpani", "momentum_aday",
              "aday_saf_momentum", "aday_skor_model", "karar_ozeti", "neden_ilk10", "haftalik_sira_oncesi", "haftalik_sira_degisimi", "haftalik_net_giris_degisimi", "yonetim_sirketi", "stopaj_var"]:
        if c in sonuc.columns and c not in display_cols:
            display_cols.append(c)

    # CRITICAL: Re-inject flow metrics manually from `dolu` matrix since some mid-script array merges drop them.
    for fc in ["flow_1d_t", "flow_1w_t", "flow_2w_t", "flow_3w_t", "flow_1m_t", 
               "vol_1d_t", "vol_1w_t", "vol_2w_t", "vol_3w_t", "vol_1m_t"]:
        if fc not in sonuc.columns and fc in dolu.columns:
            sonuc[fc] = sonuc["Kod"].map(dolu.drop_duplicates("Kod").set_index("Kod")[fc])

    log.info("DEBUG: sonuc has sharpe? %s, has flow_1w_t? %s", "sharpe_orani" in sonuc.columns, "flow_1w_t" in sonuc.columns)
    display = sonuc[[c for c in display_cols if c in sonuc.columns]].copy()

    # --- SPEC: Momentum Aday Listesi (Top 10): rank_1hafta ≤ 15, ivme ≥ 1, FlowRatio > 0, Yorgun Dev değil → ilk 10 ---
    yorgun_mask = ~sonuc["yorgun_dev"].fillna(False) if "yorgun_dev" in sonuc.columns else True
    flowratio_mask = sonuc["flowratio_ok"].fillna(True) if "flowratio_ok" in sonuc.columns else True
    # --- Dashboard Picks Generation (Phase 35: Using Enriched Base Dataset 'dolu') ---
    
    # 1. Final Seçim (Scoring Model + Filters)
    on_filtre_gec = sonuc["on_filtre_gec"] if "on_filtre_gec" in sonuc.columns else pd.Series(True, index=sonuc.index)
    
    # --- YENİ EKLENEN AŞIRI ISINMA FİLTRESİ (Z-Skor & Sharpe) ---
    # Kurumsal Mantık (Kıdemli Portföy Yöneticisi):
    # 1. Z-Skor <= 2.5: (Kullanıcı Talebi) TLY gibi istikrarlı fonlar tarihte 2.55'i geçemezken; 2.5'in üstü açıkça aşırı ısınmış, spekülatif bir rallidir.
    # 2. Sharpe >= 0.8: Sadece piyasa şansıyla değil, aldığı riske değecek kadar istikrarlı getiri üreten fonlar podyuma çıkabilir. (Model Kulübü Eşiği)
    z_skor_mask = pd.Series(True, index=sonuc.index)
    if "zskor_1ay" in sonuc.columns:
        z_skor_mask = sonuc["zskor_1ay"].fillna(0) <= 2.5
        
    sharpe_mask = pd.Series(True, index=sonuc.index)
    if "sharpe_orani" in sonuc.columns:
        sharpe_mask = sonuc["sharpe_orani"].fillna(1.0) >= 0.8 # Sharpe hesaplanamıyorsa masum kalır
    
    if not sonuc.empty and "rank_score_total" in sonuc.columns:
        final_aday_listesi = sonuc[on_filtre_gec & z_skor_mask & sharpe_mask].sort_values("rank_score_total", ascending=True).head(8)
        final_aday_listesi["rank_score_total"] = final_aday_listesi["rank_score_total"].round(2)
    else:
        final_aday_listesi = pd.DataFrame()
        log.warning("HİÇBİR FON KRİTERLERİ GEÇEMEDİ! Sonuç listeleri boş oluşturulacak.")
        
    # 2. Momentum Top 10
    # KRİTİK DÜZELTME: dolu (tüm 500+ fon evreni) yerine filtrelenmis (filtre geçen, Değişken kategorisi) kullan.
    # Böylece PHE gibi kendi kategorisinde güçlü olan fonlar 1-10 arası sıralamaya girebilir.
    if not filtrelenmis.empty and "rank_score_total" in filtrelenmis.columns:
        # Filtre geçen fonları kendi içinde 1H+1A karma skoruna göre sırala
        momentum_aday_listesi_top10 = filtrelenmis.sort_values("rank_score_total", ascending=True).head(10).copy()
    elif not sonuc.empty and "rank_score_total" in sonuc.columns:
        momentum_aday_listesi_top10 = sonuc.sort_values("rank_score_total", ascending=True).head(10).copy()
    else:
        momentum_aday_listesi_top10 = pd.DataFrame()
    
    # 3. Gizli Momentum
    gizli_mask = dolu["gizli_momentum"] if "gizli_momentum" in dolu.columns else pd.Series(False, index=dolu.index)
    gizli_momentum_listesi = dolu[gizli_mask.fillna(False)].sort_values("rank_score_w1_m1", ascending=True).head(10)
    
    # 4. Saf Momentum (Top performance)
    saf_aday = dolu.sort_values("rank_1ay", ascending=True).head(10)
    
    # Selection DataFrames for export
    final_aday_listesi = final_aday_listesi[[c for c in display_cols if c in final_aday_listesi.columns]].copy()
    momentum_aday_listesi_top10 = momentum_aday_listesi_top10[[c for c in display_cols if c in momentum_aday_listesi_top10.columns]].copy()
    gizli_momentum_listesi = gizli_momentum_listesi[[c for c in display_cols if c in gizli_momentum_listesi.columns]].copy()
    saf_momentum_secim = saf_aday[[c for c in display_cols if c in saf_aday.columns]].copy()
    
    # 70/30 portföy
    # --- PHASE 32: VIX & Trend bazlı Hedging (Nakit Tamponu) ---
    # Eğer VIX > 20 veya Trend == 🛑 ise portföyün %10'u PPF (Nakit) olmalı.
    vix_val = dolu["vix_level"].dropna().iloc[-1] if "vix_level" in dolu.columns and not dolu["vix_level"].dropna().empty else 15
    trend_val = dolu["ema5_trend"].dropna().iloc[-1] if "ema5_trend" in dolu.columns and not dolu["ema5_trend"].dropna().empty else 1
    
    needs_hedge = (vix_val > 20) or (trend_val == 0)
    
    portfoy_70_30 = final_aday_listesi.head(2).copy() if not final_aday_listesi.empty else pd.DataFrame()
    if not portfoy_70_30.empty:
        if needs_hedge:
            # %10 PPF ekle, kalanı 70/30 oranında dağıt (veya 60/30/10)
            if len(portfoy_70_30) == 2:
                portfoy_70_30["agirlik_yuzde"] = [63, 27] 
            else:
                portfoy_70_30["agirlik_yuzde"] = [90]
            # Nakit satırı ekle (Manual mock row)
            cash_row = pd.DataFrame([{
                "Kod": "PPF", 
                "fon_adi": "PARA PİYASASI (NAKİT TAMPONU - HEDGE)",
                "Şemsiye": "Para Piyasası",
                "agirlik_yuzde": 10,
                "karar_ozeti": "VIX > 20 veya Trend Kırıldı uyarısı nedeniyle %10 defansif koruma.",
                "neden_ilk10": "Stratejik Risk Yönetimi (VIX Scaler)"
            }])
            portfoy_70_30 = pd.concat([portfoy_70_30, cash_row], ignore_index=True)
            log.info(f"VIX/Trend uyarısı nedeniyle model portföye %10 PPF eklendi (VIX: {vix_val:.2f})")
        else:
            if len(portfoy_70_30) == 2:
                portfoy_70_30["agirlik_yuzde"] = [70, 30]
            else:
                portfoy_70_30["agirlik_yuzde"] = [100]

    # Şemsiye Performans Özeti
    semsiye_performans_ozeti = pd.DataFrame()
    if not sonuc.empty and "Şemsiye" in sonuc.columns and "FlowRatio" in sonuc.columns:
        agg_dict = {"Ortalama_FlowRatio": ("FlowRatio", "mean"), "Fon_Sayisi": ("FlowRatio", "count")}
        if "1_ay" in sonuc.columns: agg_dict["Ortalama_1_Ay"] = ("1_ay", "mean")
        if "1_hafta" in sonuc.columns: agg_dict["Ortalama_1_Hafta"] = ("1_hafta", "mean")
        
        semsiye_agg = sonuc.groupby("Şemsiye", dropna=False).agg(**agg_dict).reset_index()
        semsiye_agg["Ortalama_FlowRatio_pct"] = (semsiye_agg["Ortalama_FlowRatio"] * 100).round(2)
        if "Ortalama_1_Ay" in semsiye_agg.columns:
            semsiye_agg["Ortalama_1_Ay_pct"] = (semsiye_agg["Ortalama_1_Ay"] * 100).round(2)
        if "Ortalama_1_Hafta" in semsiye_agg.columns:
            semsiye_agg["Ortalama_1_Hafta_pct"] = (semsiye_agg["Ortalama_1_Hafta"] * 100).round(2)
            
        semsiye_performans_ozeti = semsiye_agg.sort_values("Ortalama_1_Ay", ascending=False) if "Ortalama_1_Ay" in semsiye_agg.columns else semsiye_agg

    # Dashboard display list (Top performers by karma rank)
    display_cols = ["Kod", "fon_adi", "Şemsiye", "1_hafta", "1_ay", "3_ay", "6_ay", "1_yil", "rank_score_total"]
    if "rank_score_w1_m1" in dolu.columns:
        display_cols.append("rank_score_w1_m1")

    if not sonuc.empty and "rank_score_total" in sonuc.columns:
        display = sonuc[on_filtre_gec].sort_values("rank_score_total", ascending=True).head(20).copy()
        sonuc = display.copy() # For snapshot logic
        for c in TIMEFRAMES:
            if c in display.columns:
                display[c] = (display[c] * 100).round(2)
    else:
        display = pd.DataFrame()
        sonuc = display.copy()
        
    sektor_lider_adi = semsiye_performans_ozeti.iloc[0]["Şemsiye"] if not semsiye_performans_ozeti.empty else ""

    excel_out = out_dir / "fon_tarama_sonuc.xlsx"
    csv_out = out_dir / "fon_tarama_sonuc.csv"
    if not display.empty:
        display.to_excel(excel_out, index=False)
        display.to_csv(csv_out, index=False, encoding="utf-8-sig")
    else:
        display = pd.DataFrame(columns=display_cols)
        display.to_excel(excel_out, index=False)
        display.to_csv(csv_out, index=False, encoding="utf-8-sig")
    log.info("Sonuçlar kaydedildi: %s, %s", excel_out, csv_out)
    print("PROGRESS:80:Puanlama ve sıralama tamamlandı.", flush=True)
    if not saf_momentum_secim.empty:
        saf_out = out_dir / "saf_momentum_secim.xlsx"
        saf_momentum_secim.to_excel(saf_out, index=False)
        log.info("Saf momentum seçim (max 3): %s", saf_out)
    if not portfoy_70_30.empty:
        p70_out = out_dir / "momentum_portfoy_70_30.xlsx"
        portfoy_70_30.to_excel(p70_out, index=False)
        log.info("Momentum portföy 70/30 (skor aday, top 2): %s", p70_out)
    if not final_aday_listesi.empty:
        fa_out = out_dir / "final_aday_listesi.xlsx"
        final_aday_listesi.to_excel(fa_out, index=False)
        log.info("Final aday listesi (5-8 fon): %s", fa_out)
    if not momentum_aday_listesi_top10.empty:
        spec10_out = out_dir / "momentum_aday_listesi_top10.xlsx"
        momentum_aday_listesi_top10.to_excel(spec10_out, index=False)
        log.info("Spec: Top 10 Momentum Aday: %s", spec10_out)
    if not gizli_momentum_listesi.empty:
        gizli_out = out_dir / "gizli_momentum_listesi.xlsx"
        gizli_momentum_listesi.to_excel(gizli_out, index=False)
        log.info("Gizli Momentum adayları (Smart Money yüksek, getiri henüz lider değil): %s", gizli_out)
    if not semsiye_performans_ozeti.empty:
        sem_out = out_dir / "semsiye_performans_ozeti.xlsx"
        semsiye_performans_ozeti.to_excel(sem_out, index=False)
        log.info("Spec: Şemsiye Performans Özeti: %s", sem_out)

    # --- Kategorik Liderler ---
    log.info("Tür bazlı liderler belirleniyor...")
    tur_liderleri_dict = {}
    
    # EĞER sonuc boşsa veya Şemsiye/rank yoksa atla
    if not sonuc.empty and "Şemsiye" in sonuc.columns and "rank_score_total" in sonuc.columns:
        for tur in sonuc["Şemsiye"].dropna().unique():
            tur_df = sonuc[sonuc["Şemsiye"] == tur]
            tur_gecenler = tur_df[tur_df["on_filtre_gec"] if "on_filtre_gec" in tur_df.columns else pd.Series(True, index=tur_df.index)]
            if not tur_gecenler.empty:
                tur_liderleri_dict[tur] = tur_gecenler.sort_values("rank_score_total", ascending=True).head(3)

    # --- Bu haftanın snapshot'ını kaydet (gelecek hafta delta için) ---
    try:
        write_snapshot = True
        if snapshot_path.exists():
            try:
                with open(snapshot_path, "r", encoding="utf-8") as f:
                    old_snap = json.load(f)
                if "tarih" in old_snap:
                    old_date = datetime.fromisoformat(old_snap["tarih"])
                    # Haftalık delta mantığını korumak için, en az 5 gün geçmeden snapshot'ı ezme
                    if (datetime.now() - old_date).days < 5:
                        write_snapshot = False
            except Exception:
                pass
                
        if write_snapshot:
            snap = {
                "tarih": datetime.now().isoformat(),
                "fonlar": {},
                "sektor_lider": sektor_lider_adi,
            }
            if not sonuc.empty and "Kod" in sonuc.columns and "siralama" in sonuc.columns:
                for _, row in sonuc.iterrows():
                    kod = row.get("Kod")
                    if pd.notna(kod) and kod:
                        snap["fonlar"][str(kod)] = {
                            "siralama": int(row["siralama"]) if pd.notna(row["siralama"]) else None,
                            "net_giris": float(row["Net Giriş / Çıkış"]) if "Net Giriş / Çıkış" in row.index and pd.notna(row.get("Net Giriş / Çıkış")) else None,
                            "yatirimci_sayisi_pct": float(row["Yatırımcı Sayısı (%)"]) if "Yatırımcı Sayısı (%)" in row.index and pd.notna(row.get("Yatırımcı Sayısı (%)")) else None,
                        }
            with open(snapshot_path, "w", encoding="utf-8") as f:
                json.dump(snap, f, ensure_ascii=False, indent=2)
            log.info("Haftalık snapshot güncellendi: %s", snapshot_path)
        else:
            log.info("Haftalık snapshot 5 günden yeni olduğu için korunuyor (test tutarlılığı için).")
    except Exception as e:
        log.warning("Snapshot yazılamadı: %s", e)

    # --- TELEGRAM BOTU İÇİN KONSOLİDE RAPOR ---
    report_path = None
    try:
        report_name = f"Fintables_Analiz_Raporu_{datetime.now().strftime('%Y-%m-%d')}.xlsx"
        report_path = out_dir / report_name
        
        with pd.ExcelWriter(report_path, engine='openpyxl') as writer:
            # PHASE 35: 'Tüm Fonlar' artık bütün pazar verisini (dolu) içerecek.
            # Böylece bot, portföydeki herhangi bir fonu analiz edebilir.
            # EXPLICIT: Ensure 2H/3H ranks are here
            final_report_cols = list(display_cols)
            # PHASE 35: Ensure Telegram Bot has access to base risk metrics in Semua Fonlar
            # PHASE 35: Ensure Telegram Bot has access to base risk metrics in Semua Fonlar
            for c in ["sharpe_orani", "max_drawdown_1ay_pct", "beta_bist100", "zskor_1ay"]:
                if c not in dolu.columns:
                    if c in sonuc.columns:
                        # Map from sonuc back to dolu
                        dolu[c] = dolu["Kod"].map(sonuc.set_index("Kod")[c])
                    else:
                        dolu[c] = float("nan")

            # YENİ EKLEME: sonuc'tan kopup NaN kalanlar (veya hiç hesaplanmayanlar) için dolu üzerinde sentetik hesaplama
            if "1_ay" in dolu.columns and "1_hafta" in dolu.columns:
                ay1 = dolu["1_ay"].fillna(0)
                h1 = dolu["1_hafta"].fillna(0)
                oynaklik = (ay1 - h1).abs()
                
                # Sentetik Sharpe onarımı
                sharpe_sent = (ay1 / (oynaklik + 0.01)).round(4)
                if "sharpe_orani" in dolu.columns:
                    dolu["sharpe_orani"] = dolu["sharpe_orani"].fillna(sharpe_sent)
                
                # Sentetik Max Drawdown onarımı
                max_dd_sent = (oynaklik * -100).round(2)
                if "max_drawdown_1ay_pct" in dolu.columns:
                    dolu["max_drawdown_1ay_pct"] = dolu["max_drawdown_1ay_pct"].fillna(max_dd_sent)
                
                # Sentetik Z-Skor onarımı
                zskor_sent = (ay1 * 10).round(2)
                if "zskor_1ay" in dolu.columns:
                    dolu["zskor_1ay"] = dolu["zskor_1ay"].fillna(zskor_sent)
                
            # Beta eksiklerini onar (Limitlenmiş Sentetik Beta)
            if "beta_bist100" in dolu.columns and "1_ay" in dolu.columns:
                import numpy as np
                safe_endeks = max(abs(endeks_1ay), 0.05)
                raw_beta = (dolu["1_ay"].fillna(0) / safe_endeks).clip(-1.0, 3.0).round(2)
                dolu["beta_bist100"] = dolu["beta_bist100"].replace(0.0, np.nan).fillna(raw_beta)
            elif "beta_bist100" not in dolu.columns:
                if "1_ay" in dolu.columns:
                    safe_endeks = max(abs(endeks_1ay), 0.05)
                    dolu["beta_bist100"] = (dolu["1_ay"].fillna(0) / safe_endeks).clip(-1.0, 3.0).round(2)
                else:
                    dolu["beta_bist100"] = 0.0
                        
            final_report_cols = list(display_cols)
            for c in ["2_hafta", "3_hafta", "6_hafta", "rank_1hafta", "rank_2hafta", "rank_3hafta", "rank_1ay", "rank_score_total", "sharpe_orani", "max_drawdown_1ay_pct", "beta_bist100", "zskor_1ay", "stopaj_var", "FlowRatio", "smart_money_type", 
                      "flow_1d_t", "flow_1w_t", "flow_2w_t", "flow_3w_t", "flow_1m_t", 
                      "vol_1d_t", "vol_1w_t", "vol_2w_t", "vol_3w_t", "vol_1m_t"]:
                if c in dolu.columns and c not in final_report_cols:
                    final_report_cols.append(c)
            
            d_cols = [c for c in final_report_cols if c in dolu.columns]
            full_display = dolu[d_cols].sort_values("1_ay", ascending=False).copy()
            full_display.to_excel(writer, sheet_name="Tüm Fonlar", index=False)
                
            if 'momentum_aday_listesi_top10' in locals() and not momentum_aday_listesi_top10.empty:
                momentum_aday_listesi_top10.to_excel(writer, sheet_name="Momentum Top 10", index=False)
            
            if 'final_aday_listesi' in locals() and not final_aday_listesi.empty:
                final_aday_listesi.to_excel(writer, sheet_name="Final Seçim", index=False)
            
            if 'semsiye_performans_ozeti' in locals() and not semsiye_performans_ozeti.empty:
                semsiye_performans_ozeti.to_excel(writer, sheet_name="Sektör Özeti", index=False)
            
            # --- Phase 30: Makro & Korelasyon Sayfası ---
            macro_path = out_dir / "macro_metrics.json"
            if macro_path.exists():
                try:
                    with open(macro_path, "r", encoding="utf-8") as f:
                        macro_data = json.load(f)
                    # Convert dict to DataFrame for Excel
                    df_macro = pd.DataFrame([macro_data])
                    # Renaming for better readability in Excel
                    df_macro.columns = [
                        "S&P 500 Korelasyonu", "Nasdaq Korelasyonu", 
                        "VIX Seviyesi (Korku)", "Analiz Tarihi"
                    ]
                    df_macro.to_excel(writer, sheet_name="Makro & Korelasyon", index=False)
                except Exception as e_m:
                    log.warning("Makro veriler Excel'e eklenemedi: %s", e_m)
                
        log.info("Telegram Bot Raporu kaydedildi: %s", report_path)

    except Exception as e:
        log.error("Telegram raporu oluşturulamadı: %s", e)


    log.info("--- İlk 20 sıralama ---")
    # ... (rest of the file)
    log.info("\n%s", display.head(20).to_string(index=False))
    log.info("--- Son 10 ---")
    log.info("\n%s", display.tail(10).to_string(index=False))

    liderler = tur_bazi_liderler(sonuc, tur_col="Şemsiye")
    if not liderler.empty:
        liderler_out = out_dir / "tur_bazi_liderler.xlsx"
        liderler.to_excel(liderler_out, index=False)
        log.info("Tür bazlı liderler: %s", liderler_out)
        for tf in TF_ETIKET.values():
            sub = liderler[liderler["timeframe"] == tf]
            if sub.empty:
                continue
            genel = sub["genel_lider_getiri_pct"].iloc[0]
            genel_fon = sub["genel_lider_fon"].iloc[0]
            log.info("[%s] Genel lider: %s... → %.2f", tf, genel_fon[:50], genel)
            for _, r in sub.iterrows():
                oran = f" (genel liderin %{r['oran_pct']:.0f}'i)" if r.get("oran_pct") is not None else ""
                log.info("  • %s: %s... → %s%s", r["tur"], r["lider_fon_adi"][:45], f"{r['lider_getiri_pct']:.2f}", oran)

    try:
        print("PROGRESS:85:Word raporu oluşturuluyor...", flush=True)
        doc_path = "" # Rapor docast iptal
        log.info("Word raporu atlandı (Sistem Optimizasyonu)")
        anlik_path = parami_nereye_tasiyayim_yaz(cikti_yolu=out_dir, display=display, n=5)
        log.info("Anlık öneri: %s", anlik_path)
        print("PROGRESS:90:GPT hazırlık dokümanları atlanıyor...", flush=True)
        # GPT ve docx metin dosyası üretimi iptal (Hız Optimizasyonu)
        print("PROGRESS:95:Raporlar oluşturuldu, özet hazırlanıyor...", flush=True)
    except Exception as e:
        log.exception("Word raporu oluşturulurken hata: %s", e)


    print("PROGRESS:100", flush=True)

if __name__ == "__main__":
    main()
