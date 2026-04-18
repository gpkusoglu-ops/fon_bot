"""
GPT'ye gönderilecek haftalık "karar-ready" tek rapor üretir.
Sadece 3 Excel: fintables_mutual_yield, cashflow, growth. SS talep yok.

Çıktı: Tek metin dosyası (gpt_karar_raporu.txt) – 5 bölüm:
  1) Evren özeti
  2) Ana sıralama (sadece 1 ay; rank_1ay, getiriler, FlowRatio, momentum_ivme_skoru, low_base_flag, out_of_top15_flag)
  3) Momentum aday listesi (max 10–15; neden aday özeti)
  4) Şemsiye özeti
  5) Çıkış uyarıları

Kullanım:
  python gpt_karar_raporu.py [--yield PATH] [--cashflow PATH] [--growth PATH] [--out-dir DIR]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from fon_tarama import bosluklari_doldur, siralama_1_ay, TIMEFRAMES
from run_fintables import (
    _varsayilan_yield_path,
    _varsayilan_cashflow_path,
    _varsayilan_growth_path,
    load_fintables_excel,
    load_fintables_cashflow,
    load_fintables_growth,
    CASHFLOW_COLS,
)


def _evren_ve_filtre(
    df_yield: pd.DataFrame,
    cashflow_df: pd.DataFrame | None,
) -> tuple[pd.DataFrame, int, int, dict]:
    """
    Yield + cashflow ile evren ve filtre uygula.
    Döner: (filtre_sonrasi_df, n_toplam, n_filtre_sonrasi, elenen_nedenleri).
    Sadece 3 Excel: tutarsızlık (Kod eksik/tekrarlı), net çıkış, yatırımcı düşüş.
    """
    if "Kod" not in df_yield.columns:
        raise ValueError("Yield Excel'inde 'Kod' sütunu yok.")
    df = df_yield.copy()
    df["Kod"] = df["Kod"].astype(str).str.strip()
    # Tutarsızlık: Kod boş veya tekrarlı (ilkini tut)
    kod_eksik = df["Kod"].eq("") | df["Kod"].str.lower().eq("nan")
    n_kod_eksik = kod_eksik.sum()
    df = df[~kod_eksik].copy()
    df = df.drop_duplicates(subset=["Kod"], keep="first")
    n_tekrarlı = len(df_yield) - n_kod_eksik - len(df)
    n_toplam = len(df)

    elenen_nedenleri = {"tutarsızlık (Kod eksik/tekrarlı)": int(n_kod_eksik) + int(n_tekrarlı), "net çıkış": 0, "yatırımcı düşüş": 0}

    if cashflow_df is None or "Kod" not in cashflow_df.columns:
        return df, n_toplam, n_toplam, elenen_nedenleri

    cf = cashflow_df.copy()
    cf["Kod"] = cf["Kod"].astype(str).str.strip()
    for c in ["Net Giriş / Çıkış", "Yatırımcı Sayısı (%)"]:
        if c in cf.columns:
            cf[c] = pd.to_numeric(cf[c], errors="coerce")
    df = df.merge(cf[["Kod", "Net Giriş / Çıkış", "Fon Toplam Değeri", "Yatırımcı Sayısı (%)"]], on="Kod", how="left")
    net_neg = df["Net Giriş / Çıkış"].lt(0)
    yat_neg = df["Yatırımcı Sayısı (%)"].lt(0)
    elenen_nedenleri["net çıkış"] = int(net_neg.sum())
    elenen_nedenleri["yatırımcı düşüş"] = int(yat_neg.sum())
    df = df[~(net_neg | yat_neg)].copy()
    n_filtre = len(df)
    return df, n_toplam, n_filtre, elenen_nedenleri


def _flow_ratio_low_base_ivme(sonuc: pd.DataFrame) -> pd.DataFrame:
    """FlowRatio, momentum_ivme_skoru (0-2), low_base_flag ekler."""
    if "Net Giriş / Çıkış" in sonuc.columns and "Fon Toplam Değeri" in sonuc.columns:
        ftd = sonuc["Fon Toplam Değeri"].replace(0, float("nan"))
        sonuc["FlowRatio"] = pd.to_numeric(sonuc["Net Giriş / Çıkış"] / ftd, errors="coerce")
    else:
        sonuc["FlowRatio"] = float("nan")
    # momentum_ivme_skoru 0-2 (momentum_acceleration_score ile aynı)
    if all(c in sonuc.columns for c in ["1_ay", "3_ay", "6_ay"]):
        sonuc["momentum_ivme_skoru"] = (
            (sonuc["1_ay"] > (sonuc["3_ay"] / 3.0)).astype(int)
            + ((sonuc["3_ay"] / 3.0) > (sonuc["6_ay"] / 6.0)).astype(int)
        )
    else:
        sonuc["momentum_ivme_skoru"] = 0
    # low_base_flag: FTD alt %20 veya Portföy% > 100 veya Yatırımcı% > 100
    sonuc["low_base_flag"] = False
    if "Fon Toplam Değeri" in sonuc.columns:
        ftd = sonuc["Fon Toplam Değeri"].replace(0, float("nan"))
        valid = ftd.dropna()
        if len(valid) > 0:
            alt20 = valid.quantile(0.20)
            sonuc["low_base_flag"] = sonuc["low_base_flag"] | (ftd.fillna(float("inf")) <= alt20)
    if "Portföy (%)" in sonuc.columns:
        sonuc["low_base_flag"] = sonuc["low_base_flag"] | (sonuc["Portföy (%)"].fillna(0) > 100)
    if "Yatırımcı Sayısı (%)" in sonuc.columns:
        sonuc["low_base_flag"] = sonuc["low_base_flag"] | (sonuc["Yatırımcı Sayısı (%)"].fillna(0) > 100)
    return sonuc


def _neden_aday(row: pd.Series) -> str:
    """2-3 cümlelik 'Neden aday?' özeti."""
    parts = []
    r = int(row.get("rank_1ay", 0))
    parts.append(f"1 ayda {r}. sırada.")
    ay1 = row.get("1_ay")
    if pd.notna(ay1):
        parts.append(f"1 ay getirisi %{float(ay1)*100:.2f}.")
    fr = row.get("FlowRatio")
    if pd.notna(fr) and float(fr) > 0:
        parts.append(f"FlowRatio %{float(fr)*100:.2f} (pozitif akış).")
    ivme = int(row.get("momentum_ivme_skoru", 0))
    parts.append(f"Momentum ivme skoru {ivme}; " + ("ivmeleniyor." if ivme >= 1 else "orta vade zayıf."))
    if row.get("low_base_flag"):
        parts.append("Düşük baz (küçük fon / aşırı büyüme) uyarısı var.")
    return " ".join(parts)


def _rapor_metni(
    n_toplam: int,
    n_filtre_sonrasi: int,
    elenen_nedenleri: dict,
    ana_siralama: pd.DataFrame,
    momentum_aday: pd.DataFrame,
    semsiye_ozet: pd.DataFrame,
    en_guclu_semsiye: str,
    cikis_uyarilari: dict,
    benchmark_meta: dict | None,
) -> str:
    lines = []
    lines.append("=" * 70)
    lines.append("GPT KARAR RAPORU – Haftalık (Karar-Ready)")
    lines.append("Sadece 3 Excel: yield, cashflow, growth. SS talep yok.")
    lines.append("=" * 70)
    lines.append("")

    # 1) EVREN ÖZETİ
    lines.append("## 1) EVREN ÖZETİ")
    lines.append("-" * 50)
    lines.append(f"Toplam fon sayısı (yield, Kod ile): {n_toplam}")
    lines.append(f"Filtre sonrası kalan fon sayısı: {n_filtre_sonrasi}")
    elenen_toplam = n_toplam - n_filtre_sonrasi
    lines.append(f"Elenen toplam: {elenen_toplam}")
    for neden, sayi in elenen_nedenleri.items():
        if sayi > 0:
            lines.append(f"  - {neden}: {sayi}")
    lines.append("(Not: Bu rapor sadece 3 Excel kullanır; faiz/endeks benchmark elemesi yapılmadı.)")
    lines.append("")

    # 2) ANA SIRALAMA (HAFTALIK EKLENDI)
    lines.append("## 2) ANA SIRALAMA")
    lines.append("(rank_1ay: 1 = en iyi. rank_1hafta, rank_2hafta, rank_3hafta verileri eklendi. toplam_puan = puan_1_ay = score_1ay, 0–100. low_base_flag: tek alan.)")
    lines.append("-" * 50)
        cols = ["rank_1hafta", "rank_2hafta", "rank_3hafta", "rank_1ay", "Kod", "fon_adi", "Şemsiye", "score_1ay", "1_hafta", "2_hafta", "3_hafta", "1_ay", "3_ay", "6_ay", "1_yil", "FlowRatio", "Yatırımcı Sayısı (%)", "Portföy (%)", "momentum_ivme_skoru", "low_base_flag", "out_of_top15_flag"]
    disp = ana_siralama[[c for c in cols if c in ana_siralama.columns]].head(80)
    # Sayıları temiz göster (getiriler %)
    for _, row in disp.iterrows():
        kod = row.get("Kod", "")
        ad = str(row.get("fon_adi", ""))[:42]
        sem = str(row.get("Şemsiye", ""))[:22] if pd.notna(row.get("Şemsiye")) else "–"
        r = int(row.get("rank_1ay", 0))
        rh1 = int(row.get("rank_1hafta", 0)) if pd.notna(row.get("rank_1hafta")) else "-"
        rh2 = int(row.get("rank_2hafta", 0)) if pd.notna(row.get("rank_2hafta")) else "-"
        rh3 = int(row.get("rank_3hafta", 0)) if pd.notna(row.get("rank_3hafta")) else "-"
        
        sc = row.get("score_1ay", row.get("toplam_puan", row.get("puan_1_ay")))
        sc_s = f"{float(sc):.1f}" if pd.notna(sc) else "–"
        def _pct(v):
            if pd.isna(v): return "eksik"
            try: return f"%{float(v)*100:.2f}"
            except (TypeError, ValueError): return "eksik"
        
        hafta1 = _pct(row.get("1_hafta", float("nan")))
        # Note: fintables output format depends if they provide 2/3 haftas straight or derived. 
        # Safely pulling whatever is passed.
        hafta2 = _pct(row.get("2_hafta", float("nan"))) 
        hafta3 = _pct(row.get("3_hafta", float("nan"))) 

        ay1 = _pct(row.get("1_ay"))
        ay3 = _pct(row.get("3_ay"))
        ay6 = _pct(row.get("6_ay"))
        ay1y = _pct(row.get("1_yil"))
        fr = row.get("FlowRatio")
        fr_s = f"%{float(fr)*100:.2f}" if pd.notna(fr) else "eksik"
        yat = row.get("Yatırımcı Sayısı (%)")
        yat_s = f"%{float(yat):.2f}" if pd.notna(yat) else "eksik"
        port = row.get("Portföy (%)")
        port_s = f"%{float(port):.2f}" if pd.notna(port) else "eksik"
        ivme = int(row.get("momentum_ivme_skoru", 0))
        lb = "True" if row.get("low_base_flag") else "False"
        out15 = "True" if row.get("out_of_top15_flag") else "False"
        lines.append(f"  {r} ({rh1}h-{rh2}h-{rh3}h) | {kod} | {ad} | {sem} | puan_1ay:{sc_s} | 1h:{hafta1} 2h:{hafta2} 3h:{hafta3} 1ay:{ay1} 3ay:{ay3} 6ay:{ay6} 1yıl:{ay1y} | FlowRatio:{fr_s} Yat%:{yat_s} Port%:{port_s} | ivme:{ivme} low_base:{lb} out_of_top15:{out15}")
    lines.append("")

    # 3) MOMENTUM ADAY LİSTESİ (Max 10-15)
    lines.append("## 3) MOMENTUM ADAY LİSTESİ (rank_1ay≤15, FlowRatio>0, momentum_ivme_skoru≥1)")
    lines.append("-" * 50)
    if momentum_aday.empty:
        lines.append("(Bu kriterlere uyan fon yok.)")
    else:
        for idx, (_, row) in enumerate(momentum_aday.head(15).iterrows(), 1):
            kod = row.get("Kod", "")
            ad = str(row.get("fon_adi", ""))[:40]
            lines.append(f"  [{idx}] {kod} – {ad}")
            lines.append(f"      Neden aday? {_neden_aday(row)}")
            lines.append("")
    lines.append("")

    # 4) ŞEMSİYE ÖZETİ
    lines.append("## 4) ŞEMSİYE ÖZETİ")
    lines.append("-" * 50)
    if semsiye_ozet.empty:
        lines.append("(Şemsiye verisi yok.)")
    else:
        for _, row in semsiye_ozet.iterrows():
            sem = row.get("Şemsiye", "")
            o1 = row.get("Ort_1_ay")
            ofr = row.get("Ort_FlowRatio")
            o1_s = f"%{float(o1)*100:.2f}" if pd.notna(o1) else "–"
            ofr_s = f"%{float(ofr)*100:.2f}" if pd.notna(ofr) else "–"
            lines.append(f"  {sem} | Ort. 1 ay: {o1_s} | Ort. FlowRatio: {ofr_s}")
    lines.append(f"En güçlü şemsiye: {en_guclu_semsiye or '–'}")
    lines.append("")

    # 5) ÇIKIŞ UYARILARI
    lines.append("## 5) ÇIKIŞ UYARILARI")
    lines.append("-" * 50)
    lines.append("rank_1ay > 15 olan fonlar (top 15 dışı):")
    for item in cikis_uyarilari.get("rank_15_disinda", [])[:30]:
        lines.append(f"  {item}")
    lines.append("")
    lines.append("Net Giriş negatif olan fonlar (bu veri setinde filtreden sonra kalan yok; zaten elendi):")
    lines.append("  (Filtre net çıkış/yatırımcı düşüş uygulandığı için listede negatif akışlı fon yok.)")
    lines.append("")
    lines.append("Momentum ivme skoru 0 olan üst sıra fonlar (ivme düşük uyarısı):")
    for item in cikis_uyarilari.get("ivme_0_uyari", [])[:20]:
        lines.append(f"  {item}")
    lines.append("")

    if benchmark_meta:
        lines.append("Benchmark (referans):")
        lines.append(f"  source: {benchmark_meta.get('source', '–')}")
        lines.append(f"  as_of_date: {benchmark_meta.get('as_of_date', '–')}")
        lines.append("")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="GPT karar-ready haftalık rapor (3 Excel, tek çıktı).")
    parser.add_argument("--yield", dest="yield_path", default=None)
    parser.add_argument("--cashflow", dest="cashflow_path", default=None)
    parser.add_argument("--growth", dest="growth_path", default=None)
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args()

    out_dir = Path(args.out_dir) if args.out_dir else Path(__file__).resolve().parent
    yield_path = Path(args.yield_path) if args.yield_path else _varsayilan_yield_path()
    cashflow_path = Path(args.cashflow_path) if args.cashflow_path else _varsayilan_cashflow_path()
    growth_path = Path(args.growth_path) if args.growth_path else _varsayilan_growth_path()

    if not yield_path.exists():
        print(f"Hata: Getiri dosyası yok: {yield_path}")
        return
    if not cashflow_path.exists():
        cashflow_path = yield_path.parent / "fintables_mutual_cashflow.xlsx"
    if not growth_path.exists():
        growth_path = yield_path.parent / "fintables_mutual_growth.xlsx"

    # Yükle
    df_yield = load_fintables_excel(str(yield_path))
    cashflow_df = load_fintables_cashflow(cashflow_path) if cashflow_path.exists() else None
    growth_df = load_fintables_growth(growth_path) if growth_path.exists() else None

    # Evren + filtre (sadece net çıkış, yatırımcı düşüş, tutarsızlık)
    filtrelenmis, n_toplam, n_filtre_sonrasi, elenen_nedenleri = _evren_ve_filtre(df_yield, cashflow_df)
    # Boşluk doldur, sadece 1 ay sıralama
    dolu = bosluklari_doldur(filtrelenmis)
    sonuc = siralama_1_ay(dolu)
    # toplam_puan / puan_1_ay = score_1ay (zaten siralama_1_ay'da atanıyor)
    if "score_1ay" in sonuc.columns:
        sonuc["toplam_puan"] = sonuc["score_1ay"]
        sonuc["puan_1_ay"] = sonuc["score_1ay"]
    # Cashflow zaten _evren_ve_filtre'de merge edildi; sadece growth ekle
    if growth_df is not None and "Kod" in growth_df.columns:
        gr = growth_df.copy()
        gr["Kod"] = gr["Kod"].astype(str).str.strip()
        sonuc = sonuc.merge(gr, on="Kod", how="left")
    sonuc = _flow_ratio_low_base_ivme(sonuc)
    sonuc["out_of_top15_flag"] = sonuc["rank_1ay"] > 15

    # Momentum aday: rank_1ay ≤ 15, FlowRatio > 0, momentum_ivme_skoru ≥ 1
    aday_mask = (sonuc["rank_1ay"] <= 15) & (sonuc["FlowRatio"].fillna(0) > 0) & (sonuc["momentum_ivme_skoru"] >= 1)
    momentum_aday = sonuc[aday_mask].copy().head(15)

    # Şemsiye özeti
    if "Şemsiye" in sonuc.columns and "1_ay" in sonuc.columns:
        sem_ort = sonuc.groupby("Şemsiye", dropna=False).agg(
            Ort_1_ay=("1_ay", "mean"),
            Ort_FlowRatio=("FlowRatio", "mean"),
        ).reset_index()
        sem_ort = sem_ort.sort_values("Ort_1_ay", ascending=False).reset_index(drop=True)
        en_guclu_semsiye = sem_ort["Şemsiye"].iloc[0] if len(sem_ort) else ""
    else:
        sem_ort = pd.DataFrame()
        en_guclu_semsiye = ""

    # Çıkış uyarıları
    dis15 = sonuc[sonuc["out_of_top15_flag"]].head(50)
    cikis_rank15 = [f"{row['Kod']} rank_1ay={int(row['rank_1ay'])} 1ay=%{float(row['1_ay'])*100:.2f}" for _, row in dis15.iterrows() if pd.notna(row.get("1_ay"))]
    ivme0 = sonuc[(sonuc["rank_1ay"] <= 30) & (sonuc["momentum_ivme_skoru"] == 0)]
    cikis_ivme0 = [f"{row['Kod']} rank_1ay={int(row['rank_1ay'])} ivme=0" for _, row in ivme0.iterrows()]
    cikis_uyarilari = {"rank_15_disinda": cikis_rank15, "ivme_0_uyari": cikis_ivme0}

    # Benchmark meta (opsiyonel)
    benchmark_meta = None
    try:
        from benchmark_config import BENCHMARK_META
        benchmark_meta = BENCHMARK_META
    except Exception:
        pass

    rapor = _rapor_metni(
        n_toplam=n_toplam,
        n_filtre_sonrasi=n_filtre_sonrasi,
        elenen_nedenleri=elenen_nedenleri,
        ana_siralama=sonuc,
        momentum_aday=momentum_aday,
        semsiye_ozet=sem_ort,
        en_guclu_semsiye=en_guclu_semsiye,
        cikis_uyarilari=cikis_uyarilari,
        benchmark_meta=benchmark_meta,
    )
    out_path = out_dir / "gpt_karar_raporu.txt"
    out_path.write_text(rapor, encoding="utf-8")
    print(f"Rapor yazıldı: {out_path}")


if __name__ == "__main__":
    main()
