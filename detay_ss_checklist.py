"""
Detay SS (ekran görüntüsü) checklist üretici.

Fintables'tan 3 Excel (yield, cashflow, growth) verisine dayanarak:
- Hangi fonlar için detay SS toplanacak short-list (10–20 fon) üretir.
- 3 kategori: Ana adaylar, İzleme listesi, Riskli ama fırsat.
- Her fon için standart 8 maddelik SS checklist çıkarır.
- SS'lerden sonra karar skoru nasıl güncellenecek özetini yazar.

Kullanım:
  python detay_ss_checklist.py [--yield PATH] [--cashflow PATH] [--growth PATH] [--out-dir DIR] [--max-fon 20]
  Ortam: FON_YIELD_PATH, FON_CASHFLOW_PATH, FON_GROWTH_PATH
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from run_fintables import (
    _varsayilan_yield_path,
    _varsayilan_cashflow_path,
    _varsayilan_growth_path,
    load_fintables_excel,
    load_fintables_cashflow,
    load_fintables_growth,
)

# Getiriler Excel'de yüzde (örn. 29.46); pipeline'da ondalık (0.2946). Bu script sayısal karşılaştırma için ondalık kullanır.
TIMEFRAMES = ["1_ay", "3_ay", "6_ay", "1_yil"]

# Yatırımcı Sayısı (%) Excel'de yüzde puan olarak (örn. -10 = %10 düşüş)
YATIRIMCI_DUSUS_ESIK = -15  # %15'ten fazla düşüş risk işareti

# Kategoriler
KAT_ANA_ADAY = "Aday"
KAT_IZLEME = "İzleme"
KAT_RISKLI = "Riskli"
SS_ONCELIK_YUKSEK = "Yüksek"
SS_ONCELIK_ORTA = "Orta"
SS_ONCELIK_DUSUK = "Düşük"


def _birlesik_veri(
    yield_path: Path,
    cashflow_path: Path | None,
    growth_path: Path | None,
) -> pd.DataFrame:
    """Yield + cashflow + growth birleştirir (Kod üzerinden). Filtre uygulanmaz; tüm yield satırları kalır."""
    df = load_fintables_excel(str(yield_path))
    if "Kod" not in df.columns:
        raise ValueError("Yield Excel'inde 'Kod' sütunu yok; cashflow/growth ile birleştirme yapılamaz.")
    df["Kod"] = df["Kod"].astype(str).str.strip()

    if cashflow_path and cashflow_path.exists():
        cf = load_fintables_cashflow(cashflow_path)
        if cf is not None and "Kod" in cf.columns:
            cf["Kod"] = cf["Kod"].astype(str).str.strip()
            # Filtre uygulanmaz; net çıkış / yatırımcı düşüşü olanlar da kalsın (Riskli ama fırsat için)
            df = df.merge(cf, on="Kod", how="left", suffixes=("", "_cf"))
    else:
        df["Net Giriş / Çıkış"] = float("nan")
        df["Fon Toplam Değeri"] = float("nan")
        df["Yatırımcı Sayısı (%)"] = float("nan")

    if growth_path and growth_path.exists():
        gr = load_fintables_growth(growth_path)
        if gr is not None and "Kod" in gr.columns:
            gr["Kod"] = gr["Kod"].astype(str).str.strip()
            df = df.merge(gr, on="Kod", how="left")
    else:
        if "Portföy (%)" not in df.columns:
            df["Portföy (%)"] = float("nan")
        if "Dolaşımdaki Pay (%)" not in df.columns:
            df["Dolaşımdaki Pay (%)"] = float("nan")

    return df


def _kategori_ve_oncelik(
    row: pd.Series,
) -> tuple[str, str]:
    """Satır için kategori (Aday/İzleme/Riskli) ve SS önceliği (Yüksek/Orta/Düşük) döner."""
    net = row.get("Net Giriş / Çıkış")
    yat_pct = row.get("Yatırımcı Sayısı (%)")
    net_negatif = pd.notna(net) and float(net) < 0
    yat_dusuk = pd.notna(yat_pct) and float(yat_pct) < YATIRIMCI_DUSUS_ESIK  # ciddi düşüş

    if net_negatif or yat_dusuk:
        return KAT_RISKLI, SS_ONCELIK_ORTA  # Riskli ama fırsat; SS ile doğrula
    # Net giriş >= 0 ve yatırımcı düşüşü ciddi değil
    port = row.get("Portföy (%)")
    if pd.notna(port) and float(port) < -10:  # Küçülen portföy
        return KAT_IZLEME, SS_ONCELIK_ORTA
    return KAT_ANA_ADAY, SS_ONCELIK_YUKSEK


def short_list_olustur(
    df: pd.DataFrame,
    max_fon: int = 20,
    min_1ay_pct: float | None = None,
) -> pd.DataFrame:
    """
    Momentum (1ay > 3ay > 6ay) ile sıralayıp 10–20 fonluk short-list döner.
    Her satıra kategori ve SS önceliği ekler.
    """
    if df.empty:
        return pd.DataFrame()
    # 1ay, 3ay, 6ay varsa sayısal sıralama
    for c in TIMEFRAMES:
        if c not in df.columns:
            df = df.copy()
            df[c] = float("nan")
    df = df.copy()
    df["_1ay"] = df["1_ay"].fillna(-999)
    df["_3ay"] = df["3_ay"].fillna(-999)
    df["_6ay"] = df["6_ay"].fillna(-999)
    if min_1ay_pct is not None:
        df = df[df["_1ay"] >= min_1ay_pct].copy()
    df = df.sort_values(by=["_1ay", "_3ay", "_6ay"], ascending=[False, False, False]).reset_index(drop=True)
    df = df.head(max_fon * 2)  # Önce 2x al; kategorilere göre sonra kırpılabilir

    kategoriler = []
    oncelikler = []
    for _, row in df.iterrows():
        kat, onc = _kategori_ve_oncelik(row)
        kategoriler.append(kat)
        oncelikler.append(onc)
    df["kategori"] = kategoriler
    df["ss_oncelik"] = oncelikler

    # Aday sayısı fazlaysa İzleme/Riskli'yi de dengeli al (en fazla max_fon)
    out = df.head(max_fon).copy()
    out = out.drop(columns=["_1ay", "_3ay", "_6ay"], errors="ignore")
    return out.reset_index(drop=True)


def _format_pct(val) -> str:
    if pd.isna(val):
        return "eksik"
    try:
        return f"%{float(val) * 100:.2f}"
    except (TypeError, ValueError):
        return "eksik"


def _format_num(val, decimals=0) -> str:
    if pd.isna(val):
        return "eksik"
    try:
        return f"{float(val):,.{decimals}f}"
    except (TypeError, ValueError):
        return "eksik"


def metin_raporu_olustur(tablo: pd.DataFrame, out_path: Path) -> None:
    """Short-list tablosu + SS talimatları + SS'lerden sonra ne yapılacak metnini yazar."""
    lines = []
    lines.append("=" * 70)
    lines.append("DETAY SS (EKRAN GÖRÜNTÜSÜ) CHECKLIST – FON SHORT-LIST VE TALİMATLAR")
    lines.append("=" * 70)
    lines.append("")
    lines.append("Bu rapor yalnızca Fintables yield, cashflow ve growth Excel verilerine dayanır.")
    lines.append("Web veya harici veri kullanılmamıştır.")
    lines.append("")

    # --- 1) Short-list tablosu ---
    lines.append("## 1) SHORT-LIST FONLAR (SS toplanacak fonlar)")
    lines.append("-" * 60)
    if tablo.empty:
        lines.append("(Veri yok veya uygun fon bulunamadı.)")
    else:
        lines.append("Kod | Şemsiye | 1ay | 3ay | 6ay | 1yıl | net akış | yatırımcı% | büyüklük | kategori | SS önceliği")
        lines.append("-" * 60)
        for _, row in tablo.iterrows():
            kod = str(row.get("Kod", ""))
            semsiye = str(row.get("Şemsiye", ""))[:25] if pd.notna(row.get("Şemsiye")) else "eksik"
            ay1 = _format_pct(row.get("1_ay"))
            ay3 = _format_pct(row.get("3_ay"))
            ay6 = _format_pct(row.get("6_ay"))
            ay1y = _format_pct(row.get("1_yil"))
            net = _format_num(row.get("Net Giriş / Çıkış"))
            yat = row.get("Yatırımcı Sayısı (%)")
            try:
                yat_s = f"%{float(yat):.2f}" if pd.notna(yat) else "eksik"
            except (TypeError, ValueError):
                yat_s = "eksik"
            buyukluk = _format_num(row.get("Fon Toplam Değeri"))
            kat = row.get("kategori", "")
            onc = row.get("ss_oncelik", "")
            lines.append(f"{kod} | {semsiye} | {ay1} | {ay3} | {ay6} | {ay1y} | {net} | {yat_s} | {buyukluk} | {kat} | {onc}")
    lines.append("")

    # --- 2) SS talimatları (8 madde) ---
    lines.append("## 2) SS TALİMATLARI – Her fon için alınacak ekran görüntüleri")
    lines.append("-" * 60)
    lines.append("Aşağıdaki 8 maddeyi her short-list fonu için Fintables detay sayfasından işaretleyerek al.")
    lines.append("")
    ss_maddeler = [
        "1) Fon özet sayfası (isim, kod, şemsiye, risk seviyesi varsa)",
        "2) Günlük fiyat / birim pay grafiği (1 yıl görünüm)",
        "3) Fon toplam değeri (AUM) grafiği (varsa 1 yıl)",
        "4) Portföy dağılımı (varlık sınıfı %: hisse/borçlanma/altın/döviz vb.)",
        "5) İlk 10 varlık / ilk 10 hisse tablosu (varsa)",
        "6) Risk metrikleri (volatilite, max drawdown, sharpe/beta varsa)",
        "7) Ücret/komisyon + yönetim gideri (varsa)",
        "8) Benchmark / karşılaştırma bilgisi (varsa)",
    ]
    for m in ss_maddeler:
        lines.append(f"  [ ] {m}")
    lines.append("")
    lines.append("Not: Para piyasası veya sadece altın/emtia fonlarında bazı maddeler (örn. ilk 10 hisse) uygulanmayabilir; o satırı 'uygulanmıyor' işaretle.")
    lines.append("")

    # --- 3) Fon bazlı checkbox (kısa) ---
    lines.append("## 2b) Fon bazlı SS checklist (özet)")
    lines.append("-" * 60)
    for _, row in tablo.iterrows():
        kod = str(row.get("Kod", ""))
        ad = str(row.get("fon_adi", ""))[:40]
        lines.append(f"  [{kod}] {ad}")
        for m in ss_maddeler:
            lines.append(f"      [ ] {m}")
        lines.append("")
    lines.append("")

    # --- 4) SS'lerden sonra ne yapılacak ---
    lines.append("## 3) SS'LERDEN SONRA NE YAPACAĞIZ?")
    lines.append("-" * 60)
    lines.append(
        "SS verileriyle final karar skoru şu bileşenlerle güncellenebilir:\n"
        "  • Momentum: Getiri grafiği (1 yıl) ile trend teyidi; düzeltme/dip yapısı.\n"
        "  • Akış: AUM grafiği ile nakit girişi/çıkışı görsel kontrol.\n"
        "  • Konsantrasyon: İlk 10 varlık/hisse ile portföy yoğunlaşma riski.\n"
        "  • Drawdown/volatilite: Risk metrikleri ile aynı getiriyi daha az riskle veren fon tercihi.\n"
        "  • Benchmark: Endeks/faiz karşılaştırması ile performansın kaynağı.\n"
        "  • Ücret: Yönetim gideri aynı getiriye sahip fonlar arasında seçimde kullanılır.\n"
        "Bu güncellemeden sonra short-list 3–8 fona indirilerek nihai portföy seçimi yapılır."
    )
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def excel_short_list_yaz(tablo: pd.DataFrame, out_path: Path) -> None:
    """Short-list tablosunu Excel'de yazar (Kod, Şemsiye, 1ay, 3ay, 6ay, 1yıl, net akış, yatırımcı%, büyüklük, kategori, SS önceliği)."""
    if tablo.empty:
        return
    cols = ["Kod", "fon_adi", "Şemsiye", "1_ay", "3_ay", "6_ay", "1_yil", "Net Giriş / Çıkış", "Yatırımcı Sayısı (%)", "Fon Toplam Değeri", "Portföy (%)", "Dolaşımdaki Pay (%)", "kategori", "ss_oncelik"]
    export = tablo[[c for c in cols if c in tablo.columns]].copy()
    for tf in ["1_ay", "3_ay", "6_ay", "1_yil"]:
        if tf in export.columns:
            export[tf] = (pd.to_numeric(export[tf], errors="coerce") * 100).round(2)
    export.to_excel(out_path, index=False, sheet_name="Short-list")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Detay SS toplanacak fon short-list ve checklist üretir (yield + cashflow + growth)."
    )
    parser.add_argument("--yield", dest="yield_path", default=None, help="Getiri Excel (varsayılan: FON_YIELD_PATH veya Downloads)")
    parser.add_argument("--cashflow", dest="cashflow_path", default=None, help="Cashflow Excel")
    parser.add_argument("--growth", dest="growth_path", default=None, help="Growth Excel")
    parser.add_argument("--out-dir", default=None, help="Çıktı klasörü (varsayılan: script klasörü)")
    parser.add_argument("--max-fon", type=int, default=20, help="Short-list en fazla fon sayısı (varsayılan: 20)")
    parser.add_argument("--min-1ay", type=float, default=None, help="Minimum 1 ay getirisi (ondalık, örn. 0.05 = %%5)")
    args = parser.parse_args()

    out_dir = Path(args.out_dir) if args.out_dir else Path(__file__).resolve().parent
    yield_path = Path(args.yield_path) if args.yield_path else _varsayilan_yield_path()
    cashflow_path = Path(args.cashflow_path) if args.cashflow_path else _varsayilan_cashflow_path()
    growth_path = Path(args.growth_path) if args.growth_path else _varsayilan_growth_path()

    if not yield_path.exists():
        print(f"Hata: Getiri dosyası bulunamadı: {yield_path}")
        return

    if not cashflow_path.exists():
        cashflow_path = yield_path.parent / "fintables_mutual_cashflow.xlsx"
    if not growth_path.exists():
        growth_path = yield_path.parent / "fintables_mutual_growth.xlsx"

    print("Veriler yükleniyor: yield, cashflow, growth...")
    df = _birlesik_veri(yield_path, cashflow_path if cashflow_path.exists() else None, growth_path if growth_path.exists() else None)
    print(f"  Birleşik satır: {len(df)}")

    min_1ay = args.min_1ay
    tablo = short_list_olustur(df, max_fon=args.max_fon, min_1ay_pct=min_1ay)
    print(f"  Short-list: {len(tablo)} fon")

    txt_path = out_dir / "detay_ss_checklist.txt"
    excel_path = out_dir / "detay_ss_short_list.xlsx"
    metin_raporu_olustur(tablo, txt_path)
    excel_short_list_yaz(tablo, excel_path)
    print(f"Çıktı: {txt_path}")
    print(f"Çıktı: {excel_path}")


if __name__ == "__main__":
    main()
