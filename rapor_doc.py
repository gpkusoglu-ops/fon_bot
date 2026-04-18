"""
Fon tarama raporunu Word belgesi (.docx) olarak üretir.
Haftalık analiz için tasarlanmıştır; yorumlarla birlikte metodoloji, özet istatistikler,
tür bazlı liderler ve sıralama tablosu eklenir.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
from docx import Document
from docx.shared import Pt

# Timeframe etiketleri
TF_ETIKET = {"1_ay": "1 Ay", "3_ay": "3 Ay", "6_ay": "6 Ay", "1_yil": "1 Yıl"}

# Cashflow sütunları (run_fintables merge ile gelir)
CASHFLOW_GOSTERIM = ["Net Giriş / Çıkış", "Fon Toplam Değeri", "Yatırımcı Sayısı (%)"]

# Growth sütunları (run_fintables merge ile gelir)
GROWTH_GOSTERIM = ["Portföy (%)", "Dolaşımdaki Pay (%)"]


def _aum_metin(val) -> str:
    """Fon Toplam Değeri (AUM) için okunabilir metin: milyar / milyon / bin TL."""
    if pd.isna(val):
        return "–"
    try:
        v = float(val)
    except (TypeError, ValueError):
        return "–"
    if v >= 1e9:
        return f"{v / 1e9:.2f} milyar TL"
    if v >= 1e6:
        return f"{v / 1e6:.1f} milyon TL"
    if v >= 1e3:
        return f"{v / 1e3:.1f} bin TL"
    return f"{v:,.0f} TL"


def _growth_satiri(row: pd.Series, columns: list) -> str:
    """Bir satır için growth (portföy büyümesi) değerlerini metin olarak döner."""
    parcalar = []
    for col in GROWTH_GOSTERIM:
        if col not in columns:
            continue
        val = row.get(col)
        if pd.isna(val):
            parcalar.append(f"{col}: –")
        else:
            try:
                v = float(val)
                parcalar.append(f"{col}: %{v:.2f}")
            except (TypeError, ValueError):
                parcalar.append(f"{col}: {val}")
    if not parcalar:
        return ""
    return "  |  Growth: " + "  |  ".join(parcalar)


def _getiri_yuzde(v, oran_mi: bool = True) -> str:
    """Raporlarda hep %29.46 formatında döner. oran_mi=True ise girdi oran (0.2946); False ise zaten yüzde (29.46)."""
    if pd.isna(v):
        return "–"
    x = float(v)
    if oran_mi:
        x = x * 100
    return f"%{x:.2f}"


def _cashflow_satiri(row: pd.Series, columns: list) -> str:
    """Bir satır için cashflow değerlerini metin olarak döner (5'li listelerde kullanım)."""
    parcalar = []
    for col in CASHFLOW_GOSTERIM:
        if col not in columns:
            continue
        val = row.get(col)
        if pd.isna(val):
            parcalar.append(f"{col}: –")
        else:
            try:
                v = float(val)
                if "Yatırımcı" in col or "%" in col:
                    parcalar.append(f"{col}: %{v:.2f}")
                else:
                    parcalar.append(f"{col}: {v:,.2f}".replace(",", " "))
            except (TypeError, ValueError):
                parcalar.append(f"{col}: {val}")
    if not parcalar:
        return ""
    return "  |  Cashflow: " + "  |  ".join(parcalar)


def _benchmark_degerleri_metni() -> list[str]:
    """Benchmark config'ten kıyaslama değerlerini metin olarak döner (GPT metni için). source ve as_of_date dahil."""
    try:
        from benchmark_config import (
            FAIZ,
            BIST_30,
            BIST_50,
            BIST_100,
            BIST_TUM,
            KIMETLI_MADEN_BENCHMARK,
            BENCHMARK_META,
        )
    except ImportError:
        return []
    lines = []
    if BENCHMARK_META:
        lines.append(f"Benchmark meta: source = {BENCHMARK_META.get('source', '–')}; as_of_date = {BENCHMARK_META.get('as_of_date', '–')}")
        lines.append("")
    tf_order = ["1_ay", "3_ay", "6_ay", "1_yil"]
    tf_label = {"1_ay": "1 ay", "3_ay": "3 ay", "6_ay": "6 ay", "1_yil": "1 yıl"}

    def pct_vals(d: dict) -> str:
        return " | ".join(f"{tf_label.get(c, c)}: %{d.get(c, 0) * 100:.2f}" for c in tf_order if c in d)

    lines.append("Faiz (mevduat/faiz) – Endeks vermeyen fonlar ve endeks vermeyen hisse ile kıyaslanır:")
    lines.append("  " + pct_vals(FAIZ))
    lines.append("")
    lines.append("BIST 30 (XU030) – Hisse fonu adında/şemsiyede 30/xu30/bist 30 geçenler:")
    lines.append("  " + pct_vals(BIST_30))
    lines.append("")
    lines.append("BIST 50 (XU050) – Hisse fonu adında/şemsiyede 50/xu50/bist 50 geçenler:")
    lines.append("  " + pct_vals(BIST_50))
    lines.append("")
    lines.append("BIST 100 (XU100) – Hisse fonu adında/şemsiyede 100/xu100/bist 100 geçenler:")
    lines.append("  " + pct_vals(BIST_100))
    lines.append("")
    lines.append("BIST Tüm (XUTUM) – Hisse fonu adında/şemsiyede tüm/xutum/bist tüm geçenler:")
    lines.append("  " + pct_vals(BIST_TUM))
    lines.append("  (Not: XUTUM 1 ay diğer endekslerle aynı dönemde benzer seviyede olmalı; çok düşükse fetch_benchmarks ile güncelleyin.)")
    lines.append("")
    if "altin" in KIMETLI_MADEN_BENCHMARK:
        cfg = KIMETLI_MADEN_BENCHMARK["altin"]
        lines.append("Kıymetli maden – Altın (fon adında/şemsiyede altın/gold geçenler):")
        lines.append("  " + pct_vals({k: v for k, v in cfg.items() if k in tf_order}))
        lines.append("")
    if "gumus" in KIMETLI_MADEN_BENCHMARK:
        cfg = KIMETLI_MADEN_BENCHMARK["gumus"]
        lines.append("Kıymetli maden – Gümüş (fon adında/şemsiyede gümüş/silver geçenler):")
        lines.append("  " + pct_vals({k: v for k, v in cfg.items() if k in tf_order}))
        lines.append("")
    lines.append("Genel kıymetli maden (hem altın hem gümüş veya sadece 'kıymetli maden' geçenler): her iki benchmark ile kıyaslanır; bir timeframe'de hem altın hem gümüşün altında kalan fon elenir.")
    return lines


def _paragraf(doc: Document, metin: str, bold: bool = False, italic: bool = False, font_size: int = 11):
    p = doc.add_paragraph(metin)
    for r in p.runs:
        r.bold = bold
        r.italic = italic
        r.font.size = Pt(font_size)
    return p


def _baslik(doc: Document, metin: str, seviye: int = 1):
    doc.add_heading(metin, level=seviye)


def _lines_to_docx(lines: list[str], doc_path: Path, font_size: int = 9) -> None:
    """Metin satırlarını Word belgesine yazar (her satır bir paragraf). GPT txt ile aynı içerik."""
    doc = Document()
    for ln in lines:
        p = doc.add_paragraph(ln)
        for r in p.runs:
            r.font.size = Pt(font_size)
    doc.save(doc_path)


def mevcut_portfoy_yukle(cikti_yolu: str | Path | None = None) -> list[dict]:
    """mevcut_portfoy.json dosyasından portföy listesini yükler. Her öğe: {Kod, tutar_tl}."""
    out_dir = Path(cikti_yolu) if cikti_yolu else Path(__file__).resolve().parent
    path = out_dir / "mevcut_portfoy.json"
    if not path.exists():
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("pozisyonlar", [])
    except (json.JSONDecodeError, OSError):
        return []


def parami_nereye_tasiyayim_metni(display: pd.DataFrame, n: int = 5, cikti_yolu: str | Path | None = None) -> str:
    """
    'Paramı nereye taşıyayım?' haftalık öneri metnini üretir (txt/md için).
    Son 1 ay getirisine göre ilk n fonu listeler. mevcut_portfoy.json varsa öneri portföyüne göre kişiselleşir.
    """
    lines = [
        "Paramı Nereye Taşıyayım? – Haftalık Öneri",
        "=" * 50,
        "",
    ]
    portfoy = mevcut_portfoy_yukle(cikti_yolu)
    if portfoy:
        toplam = sum(p.get("tutar_tl", 0) for p in portfoy)
        portfoy_satir = "  ".join(f"{p.get('Kod', '')} {p.get('tutar_tl', 0):,.0f} TL" for p in portfoy)
        lines.append("Mevcut portföyünüz (mevcut_portfoy.json):")
        lines.append(f"  {portfoy_satir}")
        lines.append(f"  Toplam: {toplam:,.0f} TL")
        lines.append("")
    lines.append(
        "Kenarda duran yatırım paranızı hangi fona taşıyabileceğinize dair haftalık öneri. "
        "Bu analiz her hafta güncellenir. Son 1 ay getirisine göre sıralanmış fonlar içinde ilk tercihler:"
    )
    lines.append("")
    if display.empty or "1_ay" not in display.columns:
        lines.append("(Yeterli veri yok; fon_tarama_sonuc.xlsx veya rapora bakın.)")
        return "\n".join(lines)
    for i, (_, row) in enumerate(display.head(n).iterrows()):
        ad = row.get("fon_adi", "")
        kod = row.get("Kod", "")
        bir_hafta = row.get("1_hafta", None)
        bir_ay = row.get("1_ay", None)
        uç_ay = row.get("3_ay", None)
        alti_ay = row.get("6_ay", None)
        bir_yil = row.get("1_yil", None)
        semsiye = row.get("Şemsiye", "")
        bir_hafta_str = f"%{float(bir_hafta):.2f}" if pd.notna(bir_hafta) else "–"
        bir_ay_str = f"%{float(bir_ay):.2f}" if pd.notna(bir_ay) else "–"
        uç_ay_str = f"%{float(uç_ay):.2f}" if pd.notna(uç_ay) else "–"
        alti_ay_str = f"%{float(alti_ay):.2f}" if pd.notna(alti_ay) else "–"
        bir_yil_str = f"%{float(bir_yil):.2f}" if pd.notna(bir_yil) else "–"
        kod_str = f" (Kod: {kod})" if kod else ""
        aum_str = _aum_metin(row.get("Fon Toplam Değeri"))
        z_skor = row.get("zskor_1ay")
        z_str = f"  |  Z-Skor: {float(z_skor):.2f}" if pd.notna(z_skor) else ""
        lik_str = "  |  ⚠️ [Sığ Tahta]" if row.get("likidite_dusuk") else ""
        lines.append(f"  {i + 1}. {ad}{kod_str}")
        getiri_blok = f"1 hafta: {bir_hafta_str}  |  1 ay: {bir_ay_str}  |  3 ay: {uç_ay_str}  |  6 ay: {alti_ay_str}  |  1 yıl: {bir_yil_str}" if "1_hafta" in display.columns else f"1 ay: {bir_ay_str}  |  3 ay: {uç_ay_str}  |  6 ay: {alti_ay_str}  |  1 yıl: {bir_yil_str}"
        lines.append(f"     {getiri_blok}  |  Tür: {semsiye}  |  AUM: {aum_str}{z_str}{lik_str}")
        gr = _growth_satiri(row, display.columns.tolist())
        if gr:
            lines.append(f"     {gr.strip()}")
        if row.get("growth_etiket"):
            lines.append(f"     Büyüme etiket: {row.get('growth_etiket')}")
        lines.append("")
    # Portföyüne göre kişiselleştirilmiş not: 1. sıradaki fon zaten portföyündeyse çeşitlendirme vurgula
    if portfoy and not display.empty:
        portfoy_kodlar = {str(p.get("Kod", "")).strip().upper() for p in portfoy if p.get("Kod")}
        birinci_kod = str(display.iloc[0].get("Kod", "") or "").strip().upper()
        birinci_tutar = next((p.get("tutar_tl") for p in portfoy if str(p.get("Kod", "")).strip().upper() == birinci_kod), None)
        if birinci_kod in portfoy_kodlar:
            tutar_str = f" ({birinci_tutar:,.0f} TL)" if birinci_tutar is not None else ""
            lines.append(f"→ {birinci_kod} zaten portföyünüzde{tutar_str}. Ek alım yapabilir veya çeşitlendirme için 2–{n} numaralı fonlara bakın.")
            lines.append("")
    lines.append("Bu liste geçmiş getiriye dayalıdır; yatırım tavsiyesi değildir. Analiz her hafta yenilenir.")
    return "\n".join(lines)


def parami_nereye_tasiyayim_yaz(cikti_yolu: str | Path | None = None, display: pd.DataFrame | None = None, n: int = 5) -> Path:
    """'Paramı nereye taşıyayım?' metnini parami_nereye_tasiyayim.txt olarak yazar. mevcut_portfoy.json varsa öneri kişiselleşir."""
    out_dir = Path(cikti_yolu) if cikti_yolu else Path(__file__).resolve().parent
    out_path = out_dir / "parami_nereye_tasiyayim.txt"
    if display is None:
        display = pd.DataFrame()
    metin = parami_nereye_tasiyayim_metni(display, n=n, cikti_yolu=out_dir)
    out_path.write_text(metin, encoding="utf-8")
    return out_path


def gpt_icin_tum_veriler_olustur(
    sonuc: pd.DataFrame,
    display: pd.DataFrame,
    liderler: pd.DataFrame,
    n_yuklenen: int,
    n_filtre_sonrasi: int,
    veri_yolu: str | Path | None = None,
    cikti_yolu: str | Path | None = None,
    ilk_n_fon: int = 50,
    final_aday_listesi: pd.DataFrame | None = None,
    sektor_lider_adi: str = "",
    once_sektor_lider: str = "",
    momentum_aday_listesi: pd.DataFrame | None = None,
    semsiye_ozet: pd.DataFrame | None = None,
    gizli_momentum_listesi: pd.DataFrame | None = None,
    defansif_mod_onerisi: bool = False,
    bist_1ay_pct: float = 15.0,
) -> Path:
    """
    Claude'a yapıştırıp yorumlatmak için tüm verileri başlıklarla tek metin dosyasında toplar.
    Haftalık analiz için; veriler her hafta güncellenir. Dosya: claude_icin_tum_veriler.txt
    """
    out_dir = Path(cikti_yolu) if cikti_yolu else Path(__file__).resolve().parent
    out_path = out_dir / "claude_icin_tum_veriler.txt"
    lines = []
    olusturulma = datetime.now().strftime("%d.%m.%Y %H:%M")

    # --- Başlık ---
    lines.append("=" * 70)
    lines.append("CLAUDE İÇİN TÜM VERİLER – FON TARAMA (YORUMLATMAK İÇİN BUNU YAPIŞTIR)")
    lines.append("=" * 70)
    lines.append("")
    lines.append(f"Bu dosya oluşturulma tarihi: {olusturulma}")
    lines.append("")
    lines.append("BU METİNDE NELER VAR – TÜM ÇIKTILAR DÂHİL (Excel/Doc/Txt ne varsa hepsi bu metinde veya referansı var)")
    lines.append("-" * 50)
    lines.append("• fon_tarama_sonuc.xlsx / .csv → Tam fon listesi orada; Yapma sınırı nedeniyle §5'te bu metinde tablo yok.")
    lines.append("• momentum_aday_listesi_top10.xlsx → Bu metinde: En üstte SPEC (1) Top 10 Momentum Aday + (3) Karar Özeti Metinleri.")
    lines.append("• gizli_momentum_listesi.xlsx → Bu metinde: GİZLİ MOMENTUM ADAYLARI (Smart Money girişi yüksek; getiri henüz lider değil – yeni trend adayları).")
    lines.append("• TERCİH TABLOSU → Bu metinde: İlk 15 fon tek satır (Kod, Şemsiye, 1_ay/3_ay/1_yıl %, FlowRatio, sharpe_sentetik, beta_momentum_etiket, yorgun_dev, flowratio_etiket) – Tercih için.")
    lines.append("• semsiye_performans_ozeti.xlsx → Bu metinde: SPEC (2) Şemsiye Performans Özeti.")
    lines.append("• final_aday_listesi.xlsx → Bu metinde: KARAR MOTORU İÇİN ÖZET – Final Aday (5-8 fon) bölümü.")
    lines.append("• momentum_portfoy_70_30.xlsx → Bu metinde: §3g Momentum Skorlama – 'Bu hafta 70/30 portföy' satırları.")
    lines.append("• saf_momentum_secim.xlsx → Bu metinde: §3e Saf Momentum Modeli (max 3 fon).")
    lines.append("• parami_nereye_tasiyayim.txt → Bu metinde: Aşağıda 'Paramı nereye taşıyayım – özet (ilk 5)' bölümü (aynı içerik).")
    lines.append("• fon_tarama_raporu.docx → Bu metinde: Metodoloji, özet istatistikler, tür bazlı liderler, ilk 20 yerine ilk 50 tablo; amaç/kapsam metni §2 ile aynı mantık.")
    lines.append("• tur_bazi_liderler.xlsx → Bu metinde: §7 Tür bazlı liderler (her timeframe, her şemsiye).")
    lines.append("• onceden_hafta_snapshot.json → Sadece bir sonraki çalıştırma için delta hesaplarında kullanılır; bu metinde haftalık delta değerleri ilgili fon satırlarında.")
    lines.append("• cikti_aciklamasi.docx → Çıktı dosyalarının ne olduğunu anlatan açıklama; bu metin zaten tüm veriyi içerdiği için Claude'a sadece bu dosyayı yapıştırmanız yeterli.")
    lines.append("• claude_icin_tum_veriler.docx → Bu metnin Word hali; doğrudan bu doc dosyasını da atabilirsiniz.")
    lines.append("")
    lines.append("Cursor = veri mühendisi (karar özeti hazırlar). Sen = strateji / yorum / karar motoru.")
    lines.append("Bu dosya ham tablo değil, karar motoru için ön-işlenmiş karar datası içerir.")
    lines.append("")

    # --- Phase 30: Küresel Makro & Korelasyon (Detaylı Rapor) ---
    lines.append("## KÜRESEL MAKRO & KORELASYON ANALİZİ (Detaylı Rapor)")
    lines.append("-" * 50)
    macro_path = out_dir / "macro_metrics.json"
    if macro_path.exists():
        try:
            with open(macro_path, "r", encoding="utf-8") as f:
                m = json.load(f)
            lines.append(f"• S&P 500 Korelasyonu: {m.get('bist_sp_corr', '–')}")
            lines.append(f"• Nasdaq Korelasyonu: {m.get('bist_nd_corr', '–')}")
            vix = m.get('vix_level')
            vix_str = f"{vix:.2f}" if vix is not None else "–"
            lines.append(f"• VIX (Korku Endeksi): {vix_str}")
            lines.append(f"• Analiz Tarihi: {m.get('date', '–')}")
            
            # Stratejik Yorum
            if vix is not None:
                if vix > 20: 
                    lines.append("⚠️ VIX 20 üstünde: Küresel piyasalarda oynaklık artıyor, defansif pozisyonlar değerlendirilmeli.")
                else: 
                    lines.append("🟢 VIX 20 altında: Küresel iştah yerinde, momentum fonları destekleniyor.")
        except:
            lines.append("  (Makro veri dosyası okunamadı.)")
    else:
        lines.append("  (Makro veri dosyası henüz oluşturulmadı.)")
    lines.append("")
    # --- Operasyonel Not: Takas ve Valör ---
    lines.append("## OPERASYONEL NOT (Takas & Valör)")
    lines.append("-" * 50)
    lines.append("⚠️ ÖNEMLİ: Saat 13:30 sonrası verilen fon alış/satış emirleri bir sonraki iş günü işleme alınır.")
    lines.append("Bu durum, özellikle Perşembe günü nakit ihtiyacı olan yatırımcılar için Çarşamba 13:30 sonrasına kalan emirlerin nakit girişini Cuma gününe sarkıtmasına neden olabilir.")
    lines.append("")
    # --- Paramı nereye taşıyayım (parami_nereye_tasiyayim.txt ile birebir aynı) ---
    lines.append("## PARAMI NEREYE TAŞIYAYIM? – ÖZET (parami_nereye_tasiyayim.txt ile aynı içerik)")
    lines.append("-" * 50)
    for ln in parami_nereye_tasiyayim_metni(display, 5, cikti_yolu=out_dir).split("\n"):
        lines.append(ln)
    lines.append("")
    # --- SPEC: 3 çıktı (ekstra yorum yok) ---
    lines.append("## MOMENTUM KARAR MOTORU – SPEC ÇIKTI (1) Top 10 Momentum Aday Tablosu")
    lines.append("-" * 50)
    if momentum_aday_listesi is not None and not momentum_aday_listesi.empty:
        for idx, (_, row) in enumerate(momentum_aday_listesi.iterrows(), 1):
            kod = row.get("Kod", ""); ad = str(row.get("fon_adi", ""))[:40] if pd.notna(row.get("fon_adi")) else "–"
            r = row.get("1ay_rank", row.get("siralama", "")); ay1 = row.get("1_ay"); ay1_pct = f"%{float(ay1)*100:.2f}" if pd.notna(ay1) else "–"
            fr = row.get("FlowRatio"); fr_pct = f"%{float(fr)*100:.2f}" if pd.notna(fr) else "–"
            f_1w = row.get("flow_1w_t"); f_1w_s = f"%{float(f_1w)*100:.2f}" if pd.notna(f_1w) else "–"
            f_2w = row.get("flow_2w_t"); f_2w_s = f"%{float(f_2w)*100:.2f}" if pd.notna(f_2w) else "–"
            f_3w = row.get("flow_3w_t"); f_3w_s = f"%{float(f_3w)*100:.2f}" if pd.notna(f_3w) else "–"
            alfa1 = row.get("alfa_1_ay_pct"); alfa1_s = f"{float(alfa1):+.2f} pp" if pd.notna(alfa1) else "–"
            aum = _aum_metin(row.get("Fon Toplam Değeri"))
            acc = row.get("momentum_acceleration_score", 0)
            acc_str = str(int(acc)) if pd.notna(acc) else "0"
            sm = row.get("smart_money_type", "–")
            lines.append(f"  {idx}. {kod} | 1ay_rank {r} | 1ay {ay1_pct} | Alfa 1ay: {alfa1_s} | Flow (1W/2W/3W/1M): {f_1w_s}/{f_2w_s}/{f_3w_s}/{fr_pct} | AUM: {aum} | İvme skoru {acc_str} | Smart money: {sm} | {ad}")
    else:
        lines.append("  (Bu hafta 1ay_rank≤15, ivme≥1, FlowRatio>0 koşulunu sağlayan aday yok veya <10.)")
    lines.append("")
    lines.append("## MOMENTUM KARAR MOTORU – SPEC ÇIKTI (2) Şemsiye Performans Özeti")
    lines.append("-" * 50)
    if semsiye_ozet is not None and not semsiye_ozet.empty:
        for _, row in semsiye_ozet.iterrows():
            sem = row.get("Şemsiye", ""); o1 = row.get("Ortalama_1_Ay_pct", "–"); ofr = row.get("Ortalama_FlowRatio_pct", "–")
            oh = row.get("Ortalama_1_Hafta_pct", "–")
            en = " [EN GÜÇLÜ ŞEMSİYE]" if row.get("en_guclu_semsiye") else ""
            lines.append(f"  {sem} | Ort. 1 Ay: {o1}% | Ort. 1 Hafta: {oh}% | Ort. FlowRatio: {ofr}%{en}")
    else:
        lines.append("  (Şemsiye verisi yok.)")
    lines.append("")
    lines.append("## MOMENTUM KARAR MOTORU – SPEC ÇIKTI (3) Karar Özeti Metinleri (Top 10 Aday)")
    lines.append("-" * 50)
    if momentum_aday_listesi is not None and not momentum_aday_listesi.empty and "karar_ozeti" in momentum_aday_listesi.columns:
        for idx, (_, row) in enumerate(momentum_aday_listesi.iterrows(), 1):
            aum = _aum_metin(row.get("Fon Toplam Değeri"))
            lines.append(f"  [{idx}] {row.get('Kod', '')}: {row.get('karar_ozeti', '')} | Fon Toplam Değeri (AUM): {aum}")
    else:
        lines.append("  (Karar özeti metni yok.)")
    lines.append("")
    lines.append("## GİZLİ MOMENTUM ADAYLARI (Smart Money girişi yüksek; getiri henüz lider değil – yeni başlayan trend)")
    lines.append("-" * 50)
    if gizli_momentum_listesi is not None and not gizli_momentum_listesi.empty:
        for idx, (_, row) in enumerate(gizli_momentum_listesi.iterrows(), 1):
            kod = row.get("Kod", ""); ad = str(row.get("fon_adi", ""))[:40]
            r = row.get("rank_1ay", row.get("siralama", "")); ay1 = row.get("1_ay"); ay1_pct = f"%{float(ay1)*100:.2f}" if pd.notna(ay1) else "–"
            fr = row.get("FlowRatio"); fr_pct = f"%{float(fr)*100:.2f}" if pd.notna(fr) else "–"
            f_1w = row.get("flow_1w_t"); f_1w_s = f"%{float(f_1w)*100:.2f}" if pd.notna(f_1w) else "–"
            f_2w = row.get("flow_2w_t"); f_2w_s = f"%{float(f_2w)*100:.2f}" if pd.notna(f_2w) else "–"
            f_3w = row.get("flow_3w_t"); f_3w_s = f"%{float(f_3w)*100:.2f}" if pd.notna(f_3w) else "–"
            sem = row.get("Şemsiye", "–")
            lines.append(f"  {idx}. {kod} | rank_1ay {r} | 1ay {ay1_pct} | Flow (1W/2W/3W/1M): {f_1w_s}/{f_2w_s}/{f_3w_s}/{fr_pct} | {sem} | {ad}")
    else:
        lines.append("  (Bu hafta FlowRatio>0.5, rank_1ay 11–50, net giriş>0 koşulunu sağlayan Gizli Momentum adayı yok.)")
    lines.append("")
    # --- SARI ALARM: Momentum Bozuluyor (1 hafta < 1_ay/4 + haftalık net çıkış) ---
    lines.append("## SARI ALARM – MOMENTUM BOZULUYOR (Çıkış stratejisi adayları)")
    lines.append("-" * 50)
    if sonuc is not None and not sonuc.empty and "momentum_decay_sari_alarm" in sonuc.columns:
        sarı_list = sonuc[sonuc["momentum_decay_sari_alarm"] == True]
        if not sarı_list.empty:
            for _, row in sarı_list.iterrows():
                kod = row.get("Kod", ""); ad = str(row.get("fon_adi", ""))[:40]
                ay1_s = _getiri_yuzde(row.get("1_ay")); ah1_s = _getiri_yuzde(row.get("1_hafta"))
                lines.append(f"  • {kod} | {ad} | 1 hafta: {ah1_s} | 1 ay: {ay1_s} | (1 hafta < 1 ay/4 ve haftalık net çıkış)")
        else:
            lines.append("  (Bu hafta SARI ALARM koşulunu sağlayan fon yok.)")
    else:
        lines.append("  (Momentum decay verisi yok.)")
    lines.append("")
    # --- Aşırı Isınmış (Z-Skor > 2): Kar al / azaltma zamanı ---
    lines.append("## AŞIRI ISINMIŞ (Z-Skor > 2 – kar al / pozisyon azaltma adayları)")
    lines.append("-" * 50)
    if sonuc is not None and not sonuc.empty and "asiri_isinmis" in sonuc.columns:
        asiri_list = sonuc[sonuc["asiri_isinmis"] == True].sort_values("zskor_1ay", ascending=False)
        if not asiri_list.empty:
            for _, row in asiri_list.head(15).iterrows():
                kod = row.get("Kod", ""); ad = str(row.get("fon_adi", ""))[:40]
                zs = row.get("zskor_1ay"); zs_s = f"{float(zs):.2f}" if pd.notna(zs) else "–"
                ay1_s = _getiri_yuzde(row.get("1_ay"))
                lines.append(f"  • {kod} | {ad} | Z-Skor 1ay: {zs_s} | 1 ay: {ay1_s}")
        else:
            lines.append("  (Bu hafta Z-Skor > 2 koşulunu sağlayan fon yok.)")
    else:
        lines.append("  (Z-Skor verisi yok.)")
    lines.append("")
    # --- Defansif Mod: BIST100 zayıfsa hisse ağırlığını düşür önerisi ---
    lines.append("## DEFANSİF MOD (Makro risk – BIST100 1 ay getirisi)")
    lines.append("-" * 50)
    lines.append(f"  BIST100 1 aylık getiri: %{bist_1ay_pct:.2f}.")
    if defansif_mod_onerisi:
        lines.append("  ÖNERİ: Defansif mod – hisse ağırlığını (%70 → %40 civarı) düşürüp kalanı para piyasası / düşük riskli fona kaydır.")
    else:
        lines.append("  ÖNERİ: Normal mod – momentum/agresif ağırlık sürdürülebilir.")
    lines.append("")
    lines.append("## TERCİH TABLOSU – İlk 15 fon (getiri + risk metrikleri)")
    lines.append("-" * 50)
    if display is not None and not display.empty and "1_ay" in display.columns:
        lines.append("  Kod | Şemsiye | 1_ay% | 3_ay% | 1_yıl% | Flow(1W/2W/3W/1M) | sharpe_sentetik | beta_momentum_etiket | yorgun_dev | flowratio_etiket")
        def _pct_fmt(val):
            if pd.isna(val) or str(val).lower() == "nan":
                return "–"
            try:
                v = float(val)
                return f"%{v*100:.2f}" if abs(v) <= 2.5 else f"%{v:.2f}"
            except ValueError:
                return "–"
        for _, row in display.head(15).iterrows():
            kod = row.get("Kod", "") or "–"
            sem = (str(row.get("Şemsiye", "")) or "–")[:25]
            ay1_s = _pct_fmt(row.get("1_ay"))
            ay3_s = _pct_fmt(row.get("3_ay"))
            ay1y_s = _pct_fmt(row.get("1_yil"))
            fr_s = _pct_fmt(row.get("FlowRatio"))
            f_1w_s = _pct_fmt(row.get("flow_1w_t"))
            f_2w_s = _pct_fmt(row.get("flow_2w_t"))
            f_3w_s = _pct_fmt(row.get("flow_3w_t"))
            sh = row.get("sharpe_sentetik"); sh_s = f"{float(sh):.2f}" if pd.notna(sh) else "–"
            beta_et = (str(row.get("beta_momentum_etiket", "")) or "–").strip() or "–"
            yorgun = "evet" if row.get("yorgun_dev") else "hayır"
            fr_et = (str(row.get("flowratio_etiket", "")) or "normal").strip() or "normal"
            lines.append(f"  {kod} | {sem} | {ay1_s} | {ay3_s} | {ay1y_s} | {f_1w_s}/{f_2w_s}/{f_3w_s}/{fr_s} | {sh_s} | {beta_et} | {yorgun} | {fr_et}")
    else:
        lines.append("  (Display verisi yok.)")
    lines.append("")
    lines.append("Bu veriler, kenarda duran yatırım paranızı nereye taşıyabileceğinize dair haftalık analiz için kullanılır.")
    lines.append("Bu analiz haftalık olarak güncellenir; veriler her hafta yenilenir.")
    lines.append(f"Oluşturulma: {olusturulma}")
    if veri_yolu:
        lines.append(f"Veri kaynağı: {Path(veri_yolu).name}")
    lines.append("")


    # --- 1. Özet istatistikler ---
    lines.append("## 1. ÖZET İSTATİSTİKLER")
    lines.append("-" * 50)
    lines.append(f"Yüklenen fon sayısı: {n_yuklenen}")
    lines.append(f"Filtre sonrası kalan fon sayısı: {n_filtre_sonrasi}")
    lines.append(f"Elenen fon sayısı: {n_yuklenen - n_filtre_sonrasi}")
    lines.append("")

    # --- Zombi Fon Uyarısı: Yıllık getiri çok yüksek ama yatırımcı düşmüş fonlar (tüm sonuçtan) ---
    if sonuc is not None and not sonuc.empty and "zombi_fon" in sonuc.columns:
        zombi_list = sonuc[sonuc["zombi_fon"] == True]
        if not zombi_list.empty:
            lines.append("## ZOMBİ FON UYARISI (Yıllık getiri çok yüksek; yatırımcı sayısı düşmüş – kurumsal çıkış riski)")
            lines.append("-" * 50)
            for _, row in zombi_list.iterrows():
                kod = row.get("Kod", ""); ad = str(row.get("fon_adi", ""))[:40]
                ay1y = row.get("1_yil"); ay1y_s = f"%{float(ay1y)*100:.2f}" if pd.notna(ay1y) else "–"
                yat = row.get("Yatırımcı Sayısı (%)"); yat_s = f"%{float(yat):.2f}" if pd.notna(yat) else "–"
                lines.append(f"  • {kod} | {ad} | 1 yıl: {ay1y_s} | Yatırımcı Sayısı (%): {yat_s}")
            lines.append("")

    # --- Yorgun Dev: Yıllık getiri çok yüksek ama 1 ay ivmesi makas açılmış – Momentum Adayı değil, listeye alınmaz ---
    if sonuc is not None and not sonuc.empty and "yorgun_dev" in sonuc.columns:
        yorgun_list = sonuc[sonuc["yorgun_dev"] == True]
        if not yorgun_list.empty:
            lines.append("## DEAD MOMENTUM / YORGUN DEV (1_yıl > 1_ay*10 – Final/Momentum Aday listesine alınmaz)")
            lines.append("-" * 50)
            for _, row in yorgun_list.iterrows():
                kod = row.get("Kod", ""); ad = str(row.get("fon_adi", ""))[:40]
                ay1 = row.get("1_ay"); ay1_s = f"%{float(ay1)*100:.2f}" if pd.notna(ay1) else "–"
                ay1y = row.get("1_yil"); ay1y_s = f"%{float(ay1y)*100:.2f}" if pd.notna(ay1y) else "–"
                lines.append(f"  • {kod} | {ad} | 1 ay: {ay1_s} | 1 yıl: {ay1y_s} | (1 ay ivmesi 1 yıla göre makas açılmış)")
            lines.append("")

    # --- Düşük Likidite Riski: AUM 100 Milyon TL altı (küçük fonlar sığ tahtalarda yapay yükseliş gösterebilir) ---
    if sonuc is not None and not sonuc.empty and "likidite_dusuk" in sonuc.columns:
        lik_list = sonuc[sonuc["likidite_dusuk"] == True]
        if not lik_list.empty:
            lines.append("## DÜŞÜK LİKİDİTE RİSKİ (AUM 100 Milyon TL altı)")
            lines.append("-" * 50)
            for _, row in lik_list.iterrows():
                kod = row.get("Kod", ""); ad = str(row.get("fon_adi", ""))[:40]
                aum = row.get("Fon Toplam Değeri"); aum_s = f"{float(aum)/1e6:.1f} milyon TL" if pd.notna(aum) and float(aum) >= 0 else "–"
                lines.append(f"  • {kod} | {ad} | AUM: {aum_s}")
            lines.append("")

    # --- Spekülatif/Zayıf: FlowRatio %80 altı (gerçek momentum para girişiyle desteklenmeli) ---
    if sonuc is not None and not sonuc.empty and "flowratio_spekulatif_zayif" in sonuc.columns:
        fr_zayif_list = sonuc[sonuc["flowratio_spekulatif_zayif"] == True]
        if not fr_zayif_list.empty:
            lines.append("## SPEKÜLATİF/ZAYIF (FlowRatio %80 altı – Final listeye alınmaz)")
            lines.append("-" * 50)
            for _, row in fr_zayif_list.iterrows():
                kod = row.get("Kod", ""); ad = str(row.get("fon_adi", ""))[:40]
                fr = row.get("FlowRatio"); fr_s = f"%{float(fr)*100:.1f}" if pd.notna(fr) else "–"
                lines.append(f"  • {kod} | {ad} | FlowRatio: {fr_s}")
            lines.append("")

    # --- KARAR MOTORU İÇİN ÖZET: Final aday (5-8 fon), neden_ilk10, delta, sektör rotasyonu ---
    lines.append("## KARAR MOTORU İÇİN ÖZET (Cursor = veri; sen = strateji/karar)")
    lines.append("-" * 50)
    if final_aday_listesi is not None and not final_aday_listesi.empty:
        lines.append("FINAL ADAY LİSTESİ (5-8 fon) – Portföy kurulumunda bu listeyi kullan.")
        if "cakisma_uyarisi" in final_aday_listesi.columns:
            uyari = final_aday_listesi["cakisma_uyarisi"].dropna().astype(str).str.strip()
            uyari = uyari[uyari != ""]
            if not uyari.empty:
                lines.append(f"Not (varlık çakışma): {uyari.iloc[0]}")
        lines.append("")
        for idx, (_, row) in enumerate(final_aday_listesi.iterrows(), 1):
            kod = row.get("Kod", "")
            ad = str(row.get("fon_adi", ""))[:45]
            ah1 = row.get("1_hafta"); ah1_pct = f"%{float(ah1)*100:.2f}" if pd.notna(ah1) else "–"
            ay1 = row.get("1_ay"); ay1_pct = f"%{float(ay1)*100:.2f}" if pd.notna(ay1) else "–"
            ay3 = row.get("3_ay"); ay3_pct = f"%{float(ay3)*100:.2f}" if pd.notna(ay3) else "–"
            ay6 = row.get("6_ay"); ay6_pct = f"%{float(ay6)*100:.2f}" if pd.notna(ay6) else "–"
            ay1y = row.get("1_yil"); ay1y_pct = f"%{float(ay1y)*100:.2f}" if pd.notna(ay1y) else "–"
            net = row.get("Net Giriş / Çıkış"); net_s = f"{float(net):,.0f}" if pd.notna(net) else "–"
            net_h = row.get("Net Giriş / Çıkış (1 hafta)"); net_h_s = f"{float(net_h):,.0f}" if pd.notna(net_h) else "–"
            fr = row.get("smart_money_oran"); fr_pct = f"%{float(fr)*100:.2f}" if pd.notna(fr) else "–"
            
            # Flow Multiple Timeframes
            def _pct_fmt_saf(val):
                if pd.isna(val) or str(val).lower() == "nan": return "–"
                try: return f"%{float(val)*100:.2f}"
                except ValueError: return "–"
            
            f_1w = _pct_fmt_saf(row.get("flow_1w_t"))
            f_2w = _pct_fmt_saf(row.get("flow_2w_t"))
            f_3w = _pct_fmt_saf(row.get("flow_3w_t"))
            f_1m = _pct_fmt_saf(row.get("flow_1m_t"))
            
            port = row.get("Portföy (%)"); port_s = f"%{float(port):.2f}" if pd.notna(port) else "–"
            yat = row.get("Yatırımcı Sayısı (%)"); yat_s = f"%{float(yat):.2f}" if pd.notna(yat) else "–"
            yat = row.get("Yatırımcı Sayısı (%)"); yat_s = f"%{float(yat):.2f}" if pd.notna(yat) else "–"
            zskor = row.get("zskor_1ay"); zskor_s = f"{float(zskor):.2f}" if pd.notna(zskor) else "–"
            sharpe = row.get("sharpe_orani"); sharpe_s = f"{float(sharpe):.2f}" if pd.notna(sharpe) else "–"
            beta = row.get("beta_bist100"); beta_s = f"{float(beta):.2f}" if pd.notna(beta) else "–"
            cf = row.get("cashflow_etiket", "") or "–"
            gr = row.get("growth_etiket", "") or "–"
            ivme = "evet" if row.get("momentum_ivme_ok") else "hayır"
            sk = row.get("sektor_momentum_etiket", "") or "–"
            low = row.get("low_base_aciklama", "") or ("DİKKAT baz" if row.get("low_base") else "normal")
            alfa1 = row.get("alfa_1_ay_pct"); alfa1_s = f"{float(alfa1):+.2f} pp" if pd.notna(alfa1) else "–"
            zombi = "DİKKAT Zombi riski" if row.get("zombi_fon") else "–"
            yorgun = "Dead Momentum" if row.get("yorgun_dev") else "–"
            lik = "Düşük Likidite riski" if row.get("likidite_dusuk") else "–"
            fr_etik = "Spekülatif/Zayıf" if row.get("flowratio_spekulatif_zayif") else "–"
            yonetim = str(row.get("yonetim_sirketi", "") or "").strip() or "–"
            neden = row.get("neden_ilk10", "")
            semsiye = str(row.get("Şemsiye", "Tanımsız"))
            lines.append(f"[{idx}] {kod} | {ad} ({semsiye})")
            if "1_hafta" in final_aday_listesi.columns:
                net_h_blok = f" | Net Giriş (1 hafta): {net_h_s}" if "Net Giriş / Çıkış (1 hafta)" in final_aday_listesi.columns else ""
                lines.append(f"    1 hafta: {ah1_pct} | 1ay: {ay1_pct} | 3ay: {ay3_pct} | 6ay: {ay6_pct} | 1yıl: {ay1y_pct} | Net Giriş: {net_s}{net_h_blok} | Flow(1W/2W/3W/1M): {f_1w}/{f_2w}/{f_3w}/{f_1m} | Z-Skor: {zskor_s} | Sharpe: {sharpe_s} | Beta: {beta_s} | Portföy%: {port_s} | Yatırımcı%: {yat_s}")
            else:
                lines.append(f"    1ay: {ay1_pct} | 3ay: {ay3_pct} | 6ay: {ay6_pct} | 1yıl: {ay1y_pct} | Net Giriş: {net_s} | Flow(1W/2W/3W/1M): {f_1w}/{f_2w}/{f_3w}/{f_1m} | Z-Skor: {zskor_s} | Portföy%: {port_s} | Yatırımcı%: {yat_s}")
            lines.append(f"    yonetim_sirketi: {yonetim} | Alfa 1ay: {alfa1_s} | zombi_fon: {zombi} | yorgun_dev: {yorgun} | likidite_etiket: {lik} | flowratio_etiket: {fr_etik} | cashflow_etiket: {cf} | growth_etiket: {gr} | momentum_ivme_ok: {ivme} | sektor_momentum_etiket: {sk} | low_base: {low}")
            lines.append(f"    Neden ilk 10'a girdi? {neden}")
            if "haftalik_sira_oncesi" in row.index and pd.notna(row.get("haftalik_sira_oncesi")):
                once_s = int(row["haftalik_sira_oncesi"]); simdi_s = int(row.get("siralama", 0))
                deg = row.get("haftalik_sira_degisimi"); deg_s = f"{int(deg):+d}" if pd.notna(deg) else "–"
                ng_deg = row.get("haftalik_net_giris_degisimi"); ng_deg_s = f"{float(ng_deg):+,.0f}" if pd.notna(ng_deg) else "–"
                
                div_warn = ""
                if pd.notna(deg) and pd.notna(ng_deg):
                    # Negative Divergence: Ranks up (deg > 0) but money flows out (ng_deg < 0)
                    if int(deg) >= 1 and float(ng_deg) < 0:
                        div_warn = " ⚠️ Negatif Diverjans (Para Çıkışına Rağmen Yükseliş)"
                
                lines.append(f"    Haftalık delta: önceki sıra {once_s} → bu hafta {simdi_s} (değişim: {deg_s}); net giriş değişimi: {ng_deg_s}{div_warn}")
            lines.append("")
    else:
        lines.append("Bu hafta final aday listesi (5-8 fon) boş; 1 ay top 15 ve skor≥3 kesişimine bak (final_aday_listesi.xlsx).")
        lines.append("")

    if momentum_aday_listesi is not None and not momentum_aday_listesi.empty:
        lines.append("MOMENTUM TOP 10 LİSTESİ (Trendi güçlenenler) – Alternatif veya ekleme olarak değerlendir.")
        lines.append("")
        for idx, (_, row) in enumerate(momentum_aday_listesi.iterrows(), 1):
            kod = row.get("Kod", "")
            ad = str(row.get("fon_adi", ""))[:45]
            semsiye = str(row.get("Şemsiye", "Tanımsız"))
            ah1 = row.get("1_hafta"); ah1_pct = f"%{float(ah1)*100:.2f}" if pd.notna(ah1) else "–"
            ay1 = row.get("1_ay"); ay1_pct = f"%{float(ay1)*100:.2f}" if pd.notna(ay1) else "–"
            fr = row.get("FlowRatio", row.get("smart_money_oran")); fr_pct = f"%{float(fr)*100:.2f}" if pd.notna(fr) else "–"
            acc = row.get("momentum_acceleration_score", 0)
            lines.append(f"  • {kod} | {ad} ({semsiye}) | 1 hafta: {ah1_pct} | 1 ay: {ay1_pct} | FlowRatio: {fr_pct} | İvme: {acc}")
        lines.append("")

    # Sektör rotasyonu özeti
    lines.append("SEKTÖR ROTASYONU ÖZETİ:")
    lines.append(f"  Bu hafta en yüksek ort. 1 ay sektör: {sektor_lider_adi or '–'}")
    lines.append(f"  Geçen hafta sektör lideri: {once_sektor_lider or '–'}")
    if sektor_lider_adi and once_sektor_lider:
        lines.append(f"  Sektör liderliği değişti mi? {'Evet' if sektor_lider_adi != once_sektor_lider else 'Hayır'}")
    else:
        lines.append("  Sektör liderliği değişti mi? (geçen hafta verisi yoksa bir sonraki çalıştırmada görünecek)")
    lines.append("")

    # --- 2. Metodoloji özeti ---
    lines.append("## 2. METODOLOJİ ÖZETİ")
    lines.append("-" * 50)
    lines.append("• Cashflow varsa önce cashflow filtreleri (para çıkışı / yatırımcı azalışı); evren = cashflow'da kalan Kod'lar.")
    lines.append("• Boşluk doldurma; tutarlılık filtresi; hisse fonları ilgili endeks ile kıyaslanır; gümüş fonu gümüş, altın fonu altın benchmark ile; genel kıymetli maden her iki benchmark ile kıyaslanır.")
    lines.append("• Sıralama: Son 1 hafta, 2 hafta, 3 hafta ve 1 ay (4-Nokta Momentum) sıralamalarının toplamına göre yapılır; en istikrarlı adaylar en tepeye çıkar.")
    lines.append("• Bu analiz her hafta güncellenir; veriler haftalık yenilenir.")
    lines.append("• Getiriler raporda tek biçimde gösterilir: yüzde (%29.46). Cashflow: evren daraltma hâlâ uygulanır; geçen fonlara ek olarak risk etiketi (aşırı giriş / normal) eklenir.")
    lines.append("• Growth (portföy büyümesi) dosyası varsa Kod ile birleştirilir; Portföy (%), Dolaşımdaki Pay (%) ve büyüme etiketi (güçlü büyüme / küçülen portföy / normal) rapora eklenir.")
    lines.append("• Usta işi: Zombi Fon işaretlenir. Dead Momentum (yorgun_dev): 1_yıl > 1_ay*10 → final listeye alınmaz. AUM ağırlık: AUM < 300M puan×0.8, AUM > 1B puan×1.2. FlowRatio <%80 = Spekülatif/Zayıf (final listeye alınmaz; PHE %91 altın standart). Varlık çakışma: ilk 3'te 2 fon aynı yönetim şirketindense 3. fon farklı şirketle değiştirilir. Sharpe oranı: Getiri/Standart Sapma (birim risk başına getiri); Beta: fonun BIST100’e duyarlılığı, piyasa yükselirken daha fazla yükselen gerçek momentum fonlarını ayrıştırmak için. Günlük/seri getiri verisi geldiğinde hesaplanacak.")
    lines.append("")

    # --- 2b. Filtreler neye göre yapıldı? – Tüm kıyaslamalar (GPT bilsin diye) ---
    lines.append("## 2b. FİLTRELER NEYE GÖRE YAPILDI? – TÜM KIYASLAMALAR VE BENCHMARK DEĞERLERİ")
    lines.append("-" * 50)
    lines.append("Filtre sırası (uygulama sırasıyla):")
    lines.append("")
    lines.append("1. CASHFLOW FİLTRESİ (evren daraltma):")
    lines.append("   • Neye göre: Net Giriş/Çıkış < 0 olan fonlar elenir (para çıkışı). Yatırımcı Sayısı (%) < 0 olan fonlar elenir (yatırımcı azalışı).")
    lines.append("   • Sonuç: Sadece cashflow tablosunda kalan Kod'lar getiri (yield) evrenine alınır; diğer fonlar hiç işlenmez.")
    lines.append("")
    lines.append("2. BOŞLUK DOLDURMA:")
    lines.append("   • Neye göre: Eksik getiri hücreleri, mevcut getirilerden aylık bileşik getiri türetilip ilgili periyoda vurularak doldurulur (aynı hücre için birden fazla türetme varsa ortalama alınır).")
    lines.append("")
    lines.append("3. TUTARLILIK FİLTRESİ:")
    lines.append("   • Neye göre: Bileşik getiri tutarlılığı. Örn. (1+R_1ay)^3 ile 1+R_3ay uyumlu olmalı; tolerans (varsayılan %50) dışındaysa satır tutarsız sayılır ve elenir.")
    lines.append("")
    lines.append("4. HİSSE FONU FİLTRESİ (kıyaslama):")
    lines.append("   • Neye göre: Fon adı veya Şemsiye'de 'hisse' / 'hisse senedi' / 'bist' / 'endeks' geçenler hisse fonu sayılır.")
    lines.append("   • Kıyaslama: Hisse fonu hangi endekse eşlendiyse (adında/şemsiyede 30, 50, 100, tüm, xu30, xu50, xu100, xutum, bist 30/50/100/tüm geçiyorsa) o endeksin getirisiyle kıyaslanır. Eşleşme yoksa faiz ile kıyaslanır.")
    lines.append("   • Eleme: Herhangi bir timeframe'de (1 ay, 3 ay, 6 ay, 1 yıl) ilgili benchmark getirisinin altında kalan hisse fonu elenir.")
    lines.append("")
    lines.append("5. KIYMETLİ MADEN FİLTRESİ (kıyaslama):")
    lines.append("   • Neye göre: Fon adında/şemsiyede altın/gümüş/gold/silver veya 'kıymetli maden' geçenler kıymetli maden fonu sayılır.")
    lines.append("   • Kıyaslama: Gümüş fonu (sadece gümüş geçen) → gümüş benchmark. Altın fonu (sadece altın geçen) → altın benchmark. Genel kıymetli maden (hem altın hem gümüş veya sadece 'kıymetli maden' geçen) → her iki benchmark ile; bir timeframe'de hem altın hem gümüş getirisinin altında kalan fon elenir.")
    lines.append("   • Eleme: İlgili benchmark(lar)ın altında kalan maden fonu elenir.")
    lines.append("")
    lines.append("6. ENDEKS VERMEYEN FON FİLTRESİ (kıyaslama):")
    lines.append("   • Neye göre: Ne hisse ne kıymetli maden sayılan fonlar (Serbest, Değişken, Karma, Para Piyasası, Borçlanma, Fon Sepeti, Katılım vb.).")
    lines.append("   • Kıyaslama: Faiz (mevduat/faiz) ile. Herhangi bir timeframe'de faizin altında kalan fon elenir.")
    lines.append("")
    lines.append("7. KATEGORİ ORTALAMASI FİLTRESİ:")
    lines.append("   • Neye göre: Fonlar 1 Ay, 3 Ay, 6 Ay ve 1 Yıllık periyotların TAMAMINDA kendi kategorilerinin (Şemsiye) ortalamasının üzerinde olmalıdır.")
    lines.append("")
    lines.append("8. GÖRECELİ İVME FİLTRESİ (Upside Capture):")
    lines.append("   • Neye göre: Piyasa yükseliş trendindeyken (Boğa), fonlar BIST100 getirisinin en az %75'ini yakalamış olmalıdır. Bu filtre ralli döneminde geride kalan hantal fonları eler.")
    lines.append("")
    lines.append("9. SIRALAMA (4-Puan Momentum Sistemi):")
    lines.append("   • Neye göre: 1 Hafta, 2 Hafta, 3 Hafta ve 1 Ay sıralamalarının toplamı (Karma Sıralama). En düşük puan (yani her periyotta zirvede olan) 1. sırada yer alır.")
    lines.append("")
    lines.append("Aşağıda kullanılan benchmark değerleri (1 ay, 3 ay, 6 ay, 1 yıl getiri %). Bu değerlerin altında kalan fonlar ilgili adımda elendi:")
    lines.append("")
    for line in _benchmark_degerleri_metni():
        lines.append(line)
    lines.append("")

    # --- 3. Paramı nereye taşıyayım (ilk 30, 1 aya göre) ---
    lines.append("## 3. PARAMI NEREYE TAŞIYAYIM? – HAFTALIK ÖNERİ (KENARDA DURAN YATIRIM PARASI)")
    lines.append("-" * 50)
    lines.append("Aşağıdaki liste son 1 ay getirisine göre ilk 15 fondur (GPT yapıştırma sınırı; tam 30 fon listesi Excel/Word'de). GPT sadece buna takılmamalı; ")
    lines.append("3 ay, 6 ay, 1 yıl listeleri (bölüm 3a) ve sektör bazlı en iyi 5 karşılaştırması (bölüm 3b) da yorumda kullanılmalı.")
    lines.append("")
    lines.append(parami_nereye_tasiyayim_metni(display, n=15, cikti_yolu=out_dir))
    lines.append("")

    # --- 3a. Alternatif listeler – farklı kriterlere göre ilk 5 (GPT sadece 1 aya bakmasın) ---
    lines.append("## 3a. ALTERNATİF LİSTELER – FARKLI KRİTERLERE GÖRE İLK 5 (GPT YORUMU İÇİN)")
    lines.append("-" * 50)
    lines.append("Sadece 1 aya göre değil; 3 ay, 6 ay, 1 yıl getirisine göre de ilk 5 ve her türden (şemsiye) 1 ay lideri aşağıda.")
    lines.append("")
    tf_cols = [c for c in ["1_hafta", "2_hafta", "3_hafta", "1_ay", "3_ay", "6_ay", "1_yil"] if c in sonuc.columns]
    if tf_cols:
        for col, etiket in [("3_ay", "3 Aya göre ilk 5"), ("6_ay", "6 Aya göre ilk 5"), ("1_yil", "1 Yıla göre ilk 5")]:
            if col not in sonuc.columns:
                continue
            sıralı = sonuc.sort_values(col, ascending=False).head(5)
            lines.append(f"** {etiket} **")
            for idx, (_, row) in enumerate(sıralı.iterrows(), 1):
                ad = str(row.get("fon_adi", ""))[:55]
                kod = row.get("Kod", "")
                v = row.get(col)
                v_str = _getiri_yuzde(v)
                diger = " | ".join(f"{c}: {_getiri_yuzde(row.get(c))}" for c in tf_cols if c != col)
                cf = _cashflow_satiri(row, sonuc.columns.tolist())
                gr = _growth_satiri(row, sonuc.columns.tolist())
                ek = f"  |  Risk etiket: {row.get('cashflow_etiket', '')}" if row.get("cashflow_etiket") else ""
                ek2 = f"  |  Büyüme etiket: {row.get('growth_etiket', '')}" if row.get("growth_etiket") else ""
                lines.append(f"  {idx}. {ad} (Kod: {kod}) → {col}: {v_str}  |  Diğer: {diger}{cf}{gr}{ek}{ek2}")
            lines.append("")
        if "Şemsiye" in sonuc.columns and "1_ay" in sonuc.columns:
            lines.append("** Tür çeşitliliği – Her şemsiyede 1 ay getirisi en yüksek fon (tür başına 1) **")
            gr = sonuc.groupby("Şemsiye", dropna=False)["1_ay"]
            lider_idx = gr.idxmax()
            for semsiye, idx in lider_idx.items():
                if pd.isna(idx):
                    continue
                row = sonuc.loc[idx]
                ad = str(row.get("fon_adi", ""))[:50]
                kod = row.get("Kod", "")
                g = row.get("1_ay")
                g_str = _getiri_yuzde(g)
                cf = _cashflow_satiri(row, sonuc.columns.tolist())
                gr = _growth_satiri(row, sonuc.columns.tolist())
                ek = f"  |  Risk etiket: {row.get('cashflow_etiket', '')}" if row.get("cashflow_etiket") else ""
                ek2 = f"  |  Büyüme etiket: {row.get('growth_etiket', '')}" if row.get("growth_etiket") else ""
                lines.append(f"  • {semsiye}: {ad} (Kod: {kod}) → 1 ay: {g_str}{cf}{gr}{ek}{ek2}")
            lines.append("")
    lines.append("")

    # --- 3b. Sektör bazlı en iyi 5 – sektörler arası karşılaştırma ---
    lines.append("## 3b. SEKTÖR BAZLI EN İYİ 5 – SEKTÖRLER ARASI KARŞILAŞTIRMA (GPT YORUMU İÇİN)")
    lines.append("-" * 50)
    lines.append("Her sektörün (şemsiye) 1 aya göre en iyi 5 fonu. Böylece bir sektörün en iyileri diğer sektörlerin en iyileriyle karşılaştırılabilir.")
    lines.append("")
    if "Şemsiye" in sonuc.columns and "1_ay" in sonuc.columns:
        # Sektörleri en yüksek 1 ay getirisine göre sırala (en güçlü sektör önce)
        sektor_max = sonuc.groupby("Şemsiye", dropna=False)["1_ay"].max().sort_values(ascending=False)
        for semsiye in sektor_max.index:
            if pd.isna(semsiye):
                continue
            sec = sonuc[sonuc["Şemsiye"] == semsiye].sort_values("1_ay", ascending=False).head(5)
            if sec.empty:
                continue
            lines.append(f"** {semsiye} – 1 aya göre ilk 5 **")
            for idx, (_, row) in enumerate(sec.iterrows(), 1):
                ad = str(row.get("fon_adi", ""))[:50]
                kod = row.get("Kod", "")
                g_str = _getiri_yuzde(row.get("1_ay"))
                u3_str = _getiri_yuzde(row.get("3_ay"))
                u6_str = _getiri_yuzde(row.get("6_ay"))
                y1_str = _getiri_yuzde(row.get("1_yil"))
                cf = _cashflow_satiri(row, sonuc.columns.tolist())
                gr = _growth_satiri(row, sonuc.columns.tolist())
                ek = f"  |  Risk etiket: {row.get('cashflow_etiket', '')}" if row.get("cashflow_etiket") else ""
                ek2 = f"  |  Büyüme etiket: {row.get('growth_etiket', '')}" if row.get("growth_etiket") else ""
                lines.append(f"  {idx}. {ad} (Kod: {kod}) → 1 ay: {g_str}  |  3 ay: {u3_str}  |  6 ay: {u6_str}  |  1 yıl: {y1_str}{cf}{gr}{ek}{ek2}")
            lines.append("")
    else:
        lines.append("(Şemsiye veya 1_ay verisi yok)")
    lines.append("")

    # --- 3c. İstikrarlı adaylar: 1 ay top 30 ∩ 3 ay top 30 ∩ 6 ay top 30 ---
    lines.append("## 3c. İSTİKRARLI ADAYLAR (1 AY, 3 AY VE 6 AYDA HEPSİNDE İLK 30’DA OLAN FONLAR)")
    lines.append("-" * 50)
    lines.append("Sadece 1 aya göre değil; 1 ay, 3 ay ve 6 ay getirisinde hep ilk 30’da yer alan fonlar (kesişim listesi).")
    lines.append("")
    rank_1 = "rank_1ay" if "rank_1ay" in sonuc.columns else "siralama"
    rank_3 = "siralama_3_ay"
    rank_6 = "siralama_6_ay"
    if all(c in sonuc.columns for c in [rank_1, rank_3, rank_6]):
        istikrarli = sonuc[(sonuc[rank_1] <= 30) & (sonuc[rank_3] <= 30) & (sonuc[rank_6] <= 30)].sort_values(rank_1)
        if not istikrarli.empty:
            for _, row in istikrarli.iterrows():
                ad = str(row.get("fon_adi", ""))[:50]
                kod = row.get("Kod", "")
                s1, s3, s6 = int(row[rank_1]), int(row[rank_3]), int(row[rank_6])
                g_str = _getiri_yuzde(row.get("1_ay"))
                lines.append(f"  • {ad} (Kod: {kod}) → 1ay sıra: {s1}, 3ay: {s3}, 6ay: {s6}  |  1 ay getiri: {g_str}")
            lines.append("")
        else:
            lines.append("  (Bu hafta hiçbir fon 1/3/6 ayın hepsinde ilk 30’da yok.)")
            lines.append("")
    else:
        lines.append("  (Çoklu dönem sıra sütunları yok.)")
        lines.append("")

    # --- 3d. Core–Satellite örnek sepetler (kurala dayalı şablon; tavsiye değil) ---
    lines.append("## 3d. CORE–SATELLITE ÖRNEK SEPETLER (KENARDA DURAN PARA – RİSK PROFİLİNE GÖRE ŞABLON)")
    lines.append("-" * 50)
    lines.append("Çekirdek (Core): düşük oynaklık (para piyasası / kısa vadeli borçlanma). Uydu (Satellite): getiri kovalayan (hisse, serbest, altın).")
    lines.append("Oranlar örnek; yatırım tavsiyesi değildir.")
    lines.append("")
    if "Şemsiye" in sonuc.columns and "Kod" in sonuc.columns:
        core_turler = ["Para Piyasası Şemsiye Fonu", "Borçlanma Araçları Şemsiye Fonu"]
        uydu_turler = ["Hisse Senedi Şemsiye Fonu", "Serbest Şemsiye Fonu", "Kıymetli Madenler Şemsiye Fonu"]
        core_kodlar = []
        for t in core_turler:
            sub = sonuc[sonuc["Şemsiye"] == t].sort_values("1_ay", ascending=False).head(2)
            core_kodlar.extend(sub["Kod"].dropna().astype(str).tolist())
        uydu_kodlar = []
        for t in uydu_turler:
            sub = sonuc[sonuc["Şemsiye"] == t].sort_values("1_ay", ascending=False).head(2)
            uydu_kodlar.extend(sub["Kod"].dropna().astype(str).tolist())
        core_str = ", ".join(core_kodlar[:5]) if core_kodlar else "–"
        uydu_str = ", ".join(uydu_kodlar[:6]) if uydu_kodlar else "–"
        lines.append("Bu haftanın verisine göre örnek Kod’lar:")
        lines.append(f"  Çekirdek (para piyasası / borçlanma): {core_str}")
        lines.append(f"  Uydu (hisse / serbest / kıymetli maden): {uydu_str}")
        lines.append("")
        lines.append("  • Düşük risk: ~%70–80 çekirdek + ~%20–30 uydu (likidite + düşük stres).")
        lines.append("  • Orta risk: ~%50 çekirdek + ~%50 uydu.")
        lines.append("  • Yüksek risk: ~%20–30 çekirdek + ~%70–80 uydu (getiri odaklı).")
        lines.append("")
    lines.append("")

    # --- 3e. Saf momentum modeli (1 ay top 10 → ivme + güçlü büyüme veya aşırı giriş → max 3) ---
    lines.append("## 3e. SAF MOMENTUM MODELİ (bu hafta – max 3 fon)")
    lines.append("-" * 50)
    lines.append("Kural: 1 aylık ilk 10’dan; momentum ivmesi (1ay>3ay/3, 3ay>6ay/2) + (güçlü büyüme veya aşırı giriş) olanlar; en fazla 3 fon. Her hafta yeniden değerlendir.")
    lines.append("")
    rank_col = "rank_1ay" if "rank_1ay" in sonuc.columns else "siralama"
    if rank_col in sonuc.columns and "momentum_ivme_ok" in sonuc.columns:
        top10 = sonuc[sonuc[rank_col] <= 10].copy()
        aday = top10[
            top10["momentum_ivme_ok"].fillna(False)
            & ((top10["growth_etiket"] == "güçlü büyüme") | (top10["cashflow_etiket"] == "aşırı giriş"))
        ].head(3)
        if aday.empty:
            aday = top10.head(3)
        for i, (_, row) in enumerate(aday.iterrows(), 1):
            kod = row.get("Kod", "")
            ad_ = str(row.get("fon_adi", ""))[:55]
            ay1 = row.get("1_ay", 0)
            ay1_pct = f"%{(ay1 * 100):.2f}" if pd.notna(ay1) else "–"
            ivme = "ivme" if row.get("momentum_ivme_ok") else "–"
            lines.append(f"  {i}. {kod} | {ad_}... | 1 ay: {ay1_pct} | {ivme} | growth: {row.get('growth_etiket', '')} | cashflow: {row.get('cashflow_etiket', '')}")
    else:
        lines.append("(Momentum/ivme verisi yok – 1 ay top 3 listelenir.)")
        for i, (_, row) in enumerate(sonuc.head(3).iterrows(), 1):
            lines.append(f"  {i}. {row.get('Kod', '')} | 1 ay: %{row.get('1_ay', 0)*100:.2f}")
    lines.append("")

    # --- 3f. Momentum filtreleri (veride hesaplanan) ---
    lines.append("## 3f. MOMENTUM FİLTRELERİ (VERİDE HESAPLANAN)")
    lines.append("-" * 50)
    lines.append("• momentum_ivme_ok: 1 ay > (3 ay/3) ve 3 ay > (6 ay/2) → fon hızlanıyor (ivmeleniyor).")
    lines.append("• smart_money_oran: Net Giriş / Fon Toplam Değeri; yüksek = agresif para girişi (küçük fonda büyük giriş).")
    lines.append("• para_tipi_etiket: Portföy (%) − Yatırımcı (%) farkı; büyük_para (portföy >> yatırımcı), küçük_yatirinci_akini (tersi), normal.")
    lines.append("• sektor_momentum_etiket: Şemsiye bazlı ortalama 1 ay; lider_sektor = 1 ay getirisi en yüksek 3 sektörden biri.")
    lines.append("")

    # --- 3g. Momentum skorlama sistemi (1–10) ve 70/30 portföy ---
    lines.append("## 3g. MOMENTUM SKORLAMA SİSTEMİ (1–10)")
    lines.append("-" * 50)
    lines.append("1. EVREN: Filtre sonrası tüm fonlar.")
    lines.append("2. ANA SIRALAMA: 1 Ay getirisine göre azalan.")
    lines.append("3. ÖN FİLTRE (kalite kontrol dahil): 1 Ay > 0; 3 Ay ve 6 Ay > 0 (veya çok hafif negatif); Net Giriş > 0; Growth ≠ küçülen portföy.")
    lines.append("   Momentum teyidi: Haftalık getiri > 0 tercih edilir (veri gelince eklenecek).")
    lines.append("4. MOMENTUM İVME: +1 skor if 1Ay > (3Ay/3); +1 skor if (3Ay/3) >= (6Ay/6) (orta vade stabil).")
    lines.append("5. SMART MONEY: FlowRatio = NetGiriş/FonToplamDeğeri; if > 0.15 → +1.")
    lines.append("6. PORTFÖY vs YATIRIMCI: if Portföy(%) > Yatırımcı(%) → +1.")
    lines.append("7. SEKTÖR ROTASYON: En yüksek ort. 1Ay’a sahip sektöre +1.")
    lines.append("8. TOPLAM SKOR: Skor >= 3 olanlar aday.")
    lines.append("9. PORTFÖY OLUŞTURMA: En yüksek skorlu 2 fon → %70 lider, %30 ikinci.")
    lines.append("10. HAFTALIK ÇIKIŞ: 1 Ay sıralaması 15 dışına düşerse çık; Net giriş negatife dönerse çık; Skor < 2 olursa çık.")
    lines.append("")
    if "momentum_aday" in sonuc.columns and "toplam_skor" in sonuc.columns:
        adaylar = sonuc[sonuc["momentum_aday"]].copy()
        if len(adaylar) >= 2:
            adaylar = adaylar.sort_values(by=["toplam_skor", "1_ay"], ascending=[False, False])
            top2 = adaylar.head(2)
            lines.append("Bu hafta 70/30 portföy (skor aday, top 2):")
            for i, (_, row) in enumerate(top2.iterrows(), 1):
                agir = 70 if i == 1 else 30
                kod = row.get("Kod", "")
                ad_ = str(row.get("fon_adi", ""))[:50]
                skor = int(row.get("toplam_skor", 0))
                ay1 = row.get("1_ay", 0)
                ay1_pct = f"%{(ay1*100):.2f}" if pd.notna(ay1) else "–"
                lines.append(f"  %{agir} | {kod} | {ad_}... | skor: {skor} | 1 ay: {ay1_pct}")
        elif len(adaylar) == 1:
            row = adaylar.iloc[0]
            lines.append("Bu hafta tek aday (skor >= 3): %%100 | %s | skor: %s" % (row.get("Kod", ""), int(row.get("toplam_skor", 0))))
        else:
            lines.append("Bu hafta skor >= 3 aday yok; 1 ay ilk 2’ye bak (momentum_portfoy_70_30.xlsx).")
    else:
        lines.append("(Skor sütunları yok – momentum_portfoy_70_30.xlsx’e bak.)")
    lines.append("")

    # --- 4. Sektör kıyaslaması (1 aya göre) ---
    lines.append("## 4. SEKTÖR KIYASLAMASI (1 AY GETİRİSİNE GÖRE)")
    lines.append("-" * 50)
    if "Şemsiye" in sonuc.columns and "toplam_puan" in sonuc.columns:
        agg_dict = {"fon_sayisi": ("toplam_puan", "count"), "ort_toplam_puan": ("toplam_puan", "mean")}
        if "1_ay" in sonuc.columns:
            agg_dict["ort_1_ay_getiri"] = ("1_ay", "mean")
        sektor_ozet = sonuc.groupby("Şemsiye", as_index=False).agg(**{k: v for k, v in agg_dict.items()})
        if "ort_1_ay_getiri" in sektor_ozet.columns:
            sektor_ozet["ort_1_ay_getiri"] = (sektor_ozet["ort_1_ay_getiri"] * 100).round(2)
        sort_col = "ort_1_ay_getiri" if "ort_1_ay_getiri" in sektor_ozet.columns else "ort_toplam_puan"
        sektor_ozet = sektor_ozet.sort_values(sort_col, ascending=False).reset_index(drop=True)
        lines.append("Şemsiye | Fon sayısı | Ort. toplam puan | Ort. 1 ay getiri (%)")
        lines.append("-" * 60)
        for _, row in sektor_ozet.iterrows():
            s = row.get("Şemsiye", "")
            n = int(row.get("fon_sayisi", 0))
            p = row.get("ort_toplam_puan", 0)
            g = row.get("ort_1_ay_getiri", "")
            lines.append(f"{s} | {n} | {p:.1f} | {g}")
    else:
        lines.append("(Şemsiye verisi yok)")
    lines.append("")

    # --- 5. Tüm fonlar – GPT yapıştırma sınırı nedeniyle tam tablo bu metinde yok; tam liste Excel'de ---
    lines.append("## 5. TÜM FONLAR (Tam tablo bu metinde yok – GPT yapıştırma sınırı)")
    lines.append("-" * 50)
    lines.append("Tüm fon listesi (sıra, Kod, Şemsiye, 1 ay %, 3 ay %, 6 ay %, 1 yıl %, Alfa, FlowRatio, zombi_fon, yorgun_dev vb.): fon_tarama_sonuc.xlsx ve fon_tarama_sonuc.csv dosyasında. Bu metinde sadece özet, karar motoru ve SPEC çıktıları yer alır.")
    lines.append("")

    # --- 6. İlk 30 sektör dağılımı ---
    lines.append("## 6. İLK 30 FONUN SEKTÖR DAĞILIMI (Şemsiye, Adet, Yüzde %)")
    lines.append("-" * 50)
    if "Şemsiye" in display.columns:
        ilk30 = display.head(30)
        vc = ilk30["Şemsiye"].value_counts()
        for s, adet in vc.items():
            pct = round(adet / 30 * 100, 1)
            lines.append(f"{s} | {adet} | %{pct}")
    else:
        lines.append("(Şemsiye yok)")
    lines.append("")

    # --- 7. Tür bazlı liderler (her timeframe) ---
    lines.append("## 7. TÜR BAZLI LİDERLER (Her timeframe için türde en yüksek getiri)")
    lines.append("-" * 50)
    if not liderler.empty:
        for tf in TF_ETIKET.values():
            sub = liderler[liderler["timeframe"] == tf]
            if sub.empty:
                continue
            genel_getiri = sub["genel_lider_getiri_pct"].iloc[0]
            genel_fon = sub["genel_lider_fon"].iloc[0]
            lines.append(f"[{tf}] Genel lider: {genel_fon} → %{genel_getiri:.2f}")
            for _, r in sub.iterrows():
                oran = f" (genel liderin %{r['oran_pct']:.0f}'i)" if r.get("oran_pct") is not None else ""
                lines.append(f"  • {r['tur']}: {r['lider_fon_adi']} → %{r['lider_getiri_pct']:.2f}{oran}")
            lines.append("")
    else:
        lines.append("(Tür bazlı lider verisi yok)")
    lines.append("")

    # --- Üç sistem seçeneği (GPT hangi mode ile önersin) ---
    lines.append("## ÜÇ SİSTEM SEÇENEĞİ (Hangisini istiyorsan ona göre öner)")
    lines.append("-" * 50)
    lines.append("• Saf agresif model: 1 ay liderliği + ivme + güçlü büyüme/aşırı giriş; max 2–3 fon; para piyasası/borçlanma yok.")
    lines.append("• Kurumsal disiplinli model: Çoklu dönem skoru (1+3+6 ay sıra ort.) + tutarlılık; istikrarlı adaylar (1+3+6 top 30 kesişimi); daha az oynak.")
    lines.append("• Smart money takip modeli: smart_money_oran yüksek + para_tipi_etiket büyük_para + sektor_momentum_etiket lider_sektor; kurumsal para akışı takibi.")
    lines.append("(Şu an profil: momentum/agresif; istersen 'disiplinli' veya 'smart money' alternatifi de isteyebilirsin.)")
    lines.append("")

    # --- 8. Notlar / uyarılar ---
    lines.append("## 8. NOTLAR / UYARILAR")
    lines.append("-" * 50)
    lines.append("• Getiriler yüzde (örn. 29.46 = %29,46).")
    lines.append("• Kod = Fon kısaltması (borsa/piyasa koduna benzer).")
    lines.append("• Bu veriler geçmiş getiriye dayalıdır; yatırım tavsiyesi değildir.")
    lines.append("• GPT'den istenenler: Bölüm 'GPT'DEN İSTEDİKLERİM'de (fon türü dağılımı, somut fon/Kod önerisi, özet tablo, uyarılar). Momentum filtreleri (3f) ve üç sistem seçeneği yukarıda. Veriler haftalık güncellenir.")
    lines.append("")
    lines.append("=" * 70)

    out_path.write_text("\n".join(lines), encoding="utf-8")
    # Aynı içeriği Word olarak da ver (direkt atılabilir)
    doc_path = out_path.with_suffix(".docx")
    _lines_to_docx(lines, doc_path, font_size=9)
    return out_path


def rapor_doc_olustur(
    sonuc: pd.DataFrame,
    display: pd.DataFrame,
    liderler: pd.DataFrame,
    n_yuklenen: int,
    n_filtre_sonrasi: int,
    veri_yolu: str | Path | None = None,
    cikti_yolu: str | Path | None = None,
) -> Path:
    """
    Fon tarama raporunu yorumlarla birlikte Word belgesi olarak oluşturur.
    cikti_yolu verilmezse proje klasörüne 'fon_tarama_raporu.docx' yazar.
    """
    doc = Document()
    out_dir = Path(cikti_yolu) if cikti_yolu else Path(__file__).resolve().parent
    out_path = out_dir / "fon_tarama_raporu.docx"

    # --- Başlık ve tarih ---
    _baslik(doc, "Haftalık Fon Tarama Raporu", seviye=0)
    _paragraf(doc, "Bu rapor her hafta güncellenir.", italic=True, font_size=10)
    _paragraf(doc, f"Rapor tarihi: {datetime.now().strftime('%d.%m.%Y %H:%M')}", italic=True, font_size=10)
    if veri_yolu:
        _paragraf(doc, f"Veri kaynağı: {Path(veri_yolu).name}", italic=True, font_size=10)
    doc.add_paragraph()

    # --- Paramı nereye taşıyayım? (haftalık öneri) ---
    _baslik(doc, "Paramı Nereye Taşıyayım? – Haftalık Öneri", seviye=1)
    _paragraf(
        doc,
        "Kenarda duran yatırım paranızı hangi fona taşıyabileceğinize dair haftalık öneri. "
        "Bu analiz her hafta yenilenir. Son 1 ay getirisine göre sıralanmış fonlar içinde ilk tercihler aşağıdadır. "
        "Sıra: en yüksek 1 aylık getiri = 1. öneri.",
        font_size=11,
    )
    doc.add_paragraph()
    n_oneri = 5
    if not display.empty and "1_ay" in display.columns:
        for i, (_, row) in enumerate(display.head(n_oneri).iterrows()):
            ad = row.get("fon_adi", "")
            kod = row.get("Kod", "")
            bir_ay = row.get("1_ay", None)
            semsiye = row.get("Şemsiye", "")
            bir_ay_str = f"%{float(bir_ay):.2f}" if pd.notna(bir_ay) else "–"
            kod_str = f" (Kod: {kod})" if kod else ""
            _paragraf(doc, f"{i + 1}. {ad}{kod_str}", bold=True, font_size=11)
            _paragraf(doc, f"   Son 1 ay getiri: {bir_ay_str}. Tür: {semsiye}.", font_size=10)
        doc.add_paragraph()
        _paragraf(
            doc,
            "Bu liste geçmiş getiriye dayalıdır; yatırım tavsiyesi değildir. Risk toleransınıza göre karar verin.",
            italic=True,
            font_size=9,
        )
    else:
        _paragraf(doc, "Yeterli veri yok; rapor oluşturulduktan sonra ilk 20 tablosuna bakın.", font_size=10)
    doc.add_paragraph()

    # --- 1. Amaç ve kapsam (yorum) ---
    _baslik(doc, "1. Amaç ve Kapsam", seviye=1)
    _paragraf(
        doc,
        "Bu rapor, haftalık olarak güncellenen fon tarama çıktılarıdır. Yatırım fonlarının 1 ay, 3 ay, 6 ay ve 1 yıllık "
        "getirilerine göre taramasını, filtreleme kurallarını ve tür (şemsiye) bazında lider fonları özetler. "
        "Amaç, faizin üzerinde getiri sağlayan, hisse/kıymetli maden kategorilerinde benchmark’larını geçen "
        "ve veri tutarlılığı kontrolünden geçen fonları puanlayıp sıralamaktır. Analizler her hafta alınır."
    )
    doc.add_paragraph()

    # --- 2. Metodoloji (yorum) ---
    _baslik(doc, "2. Metodoloji", seviye=1)
    _paragraf(doc, "Adım 0 – Cashflow evreni (fintables_mutual_cashflow varsa):", bold=True)
    _paragraf(
        doc,
        "Önce cashflow tablosuna filtre uygulanır: net para çıkışı (Net Giriş/Çıkış < 0) ve "
        "yatırımcı azalışı (Yatırımcı Sayısı % < 0) olan fonlar elenir. Getiri (yield) evreni, "
        "yalnızca cashflow’da kalan fonların Kod’ları ile sınırlandırılır; yield Excel’inden "
        "sadece bu Kod’lar çekilir. Ardından aşağıdaki adımlar bu evren üzerinde uygulanır."
    )
    _paragraf(doc, "Adım 1 – Boşluk doldurma:", bold=True)
    _paragraf(
        doc,
        "Eksik getiri hücreleri, mevcut getirilerden aylık bileşik getiri türetilip ilgili periyoda "
        "vurularak doldurulur; aynı hücre için birden fazla türetme varsa ortalaması alınır. "
        "3 yıl, 5 yıl ve Ltd sütunları tarama dışı bırakılır."
    )
    _paragraf(doc, "Adım 2 – Filtreler (sırayla):", bold=True)
    _paragraf(
        doc,
        "Tutarlılık: Bileşik getiri tutarlılığı bozuk satırlar (kısa periyottan türetilen uzun periyot "
        "getirisi ile uyumsuz olanlar) elenir."
    )
    _paragraf(
        doc,
        "Hisse fonları: Fon türüne göre ilgili endeks (XU030, XU050, XU100 veya XUTUM) ile her timeframe'de kıyaslanır; "
        "ilgili endeksin altında kalan hisse fonları elenir."
    )
    _paragraf(
        doc,
        "Kıymetli maden: Gümüş fonu gümüş, altın fonu altın benchmark’ı ile kıyaslanır; genel kıymetli maden her iki benchmark ile kıyaslanır (ikisinin de altında kalan elenir). "
        "ilgili benchmark'ın altında kalanlar elenir."
    )
    _paragraf(
        doc,
        "Endeks vermeyen fonlar: Ne hisse (endeks atanmamış) ne kıymetli maden olan fonlar faiz ile kıyaslanır; "
        "herhangi bir timeframe'de faizin altında kalanlar elenir."
    )
    _paragraf(doc, "Adım 3 – Sıralama (sadece son 1 ay):", bold=True)
    _paragraf(
        doc,
        "Genel puanlama yok; sıralama yalnızca son 1 ay (1_ay) getirisine göre yapılır. "
        "En yüksek 1 aylık getiri 1. sırada yer alır."
    )
    _paragraf(doc, "Operasyonel Uyarı (Takas & Valör):", bold=True)
    _paragraf(
        doc,
        "⚠️ Saat 13:30 sonrası verilen emirler bir sonraki iş günü işleme alınır. "
        "Satış emirlerinde nakit çıkışının gecikmemesi için emirlerin 13:30'dan önce verilmesi önerilir."
    )
    doc.add_paragraph()

    # --- 3. Özet istatistikler ---
    _baslik(doc, "3. Özet İstatistikler", seviye=1)
    _paragraf(doc, f"Yüklenen fon sayısı: {n_yuklenen}")
    _paragraf(doc, f"Filtre sonrası kalan fon sayısı: {n_filtre_sonrasi}")
    _paragraf(doc, f"Elenen fon sayısı: {n_yuklenen - n_filtre_sonrasi}")
    _paragraf(
        doc,
        "Yorum: Filtreler tutarlılık, hisse (ilgili endeks) ve kıymetli maden (gümüş/altın/her ikisi) benchmark’larına göre "
        "uygun olmayan fonları çıkarır; kalan fonlar son 1 ay getirisine göre sıralanır. Bu rapor her hafta güncellenir."
    )
    if any(c in display.columns for c in ["Net Giriş / Çıkış", "Fon Toplam Değeri", "Yatırımcı Sayısı (%)"]):
        _paragraf(
            doc,
            "Nakit akışı verisi (fintables_mutual_cashflow) Kod üzerinden birleştirilmiştir: "
            "Net Giriş/Çıkış, Fon Toplam Değeri ve Yatırımcı Sayısı (%) sıralama tablosunda yer alır."
        )
    doc.add_paragraph()

    # --- 4. Sektör kıyaslaması (şemsiye bazında 1 aya göre ortalama getiri) ---
    _baslik(doc, "4. Sektör Kıyaslaması", seviye=1)
    _paragraf(
        doc,
        "Aşağıda her şemsiye (sektör) için fon sayısı, ortalama toplam puan ve ortalama 1 aylık getiri "
        "yer alır; sıralama 1 ay getirisine göre yapılır; böylece sektörler birbirleriyle kıyaslanabilir."
    )
    doc.add_paragraph()
    if "Şemsiye" in sonuc.columns and "toplam_puan" in sonuc.columns:
        agg_dict = {"fon_sayisi": ("toplam_puan", "count"), "ort_toplam_puan": ("toplam_puan", "mean")}
        if "1_ay" in sonuc.columns:
            agg_dict["ort_1_ay_getiri"] = ("1_ay", "mean")
        sektor_ozet = sonuc.groupby("Şemsiye", as_index=False).agg(**{k: v for k, v in agg_dict.items()})
        if "ort_1_ay_getiri" in sektor_ozet.columns:
            sektor_ozet["ort_1_ay_getiri"] = (sektor_ozet["ort_1_ay_getiri"] * 100).round(2)
        sort_col = "ort_1_ay_getiri" if "ort_1_ay_getiri" in sektor_ozet.columns else "ort_toplam_puan"
        sektor_ozet = sektor_ozet.sort_values(sort_col, ascending=False).reset_index(drop=True)
        cols_show = ["Şemsiye", "fon_sayisi", "ort_toplam_puan"]
        if "ort_1_ay_getiri" in sektor_ozet.columns:
            cols_show.append("ort_1_ay_getiri")
        sektor_ozet = sektor_ozet[[c for c in cols_show if c in sektor_ozet.columns]]
        table = doc.add_table(rows=1 + len(sektor_ozet), cols=len(sektor_ozet.columns))
        table.style = "Table Grid"
        hdr = table.rows[0].cells
        basliklar = {"fon_sayisi": "Fon sayısı", "ort_toplam_puan": "Ort. toplam puan", "ort_1_ay_getiri": "Ort. 1 ay getiri (%)"}
        for j, col in enumerate(sektor_ozet.columns):
            hdr[j].text = basliklar.get(col, str(col))
        for i, row in sektor_ozet.iterrows():
            r = table.rows[1 + i].cells
            for j, col in enumerate(sektor_ozet.columns):
                val = row[col]
                if col == "Şemsiye":
                    r[j].text = str(val)
                elif col == "fon_sayisi":
                    r[j].text = str(int(val))
                elif isinstance(val, (int, float)):
                    r[j].text = str(round(val, 2))
                else:
                    r[j].text = str(val)
        doc.add_paragraph()
    else:
        _paragraf(doc, "Şemsiye veya toplam puan sütunu bulunamadığı için sektör kıyaslaması üretilemedi.")
    doc.add_paragraph()

    # --- 5. Tür bazlı liderler (her timeframe için yorumlarla) ---
    _baslik(doc, "5. Her Timeframe İçin Tür Bazlı Liderler", seviye=1)
    _paragraf(
        doc,
        "Aşağıda her zaman dilimi (1 ay, 3 ay, 6 ay, 1 yıl) için hem genel lider (tüm fonlar içinde "
        "en yüksek getiri) hem de her şemsiye türünde o timeframe’de en yüksek getiriyi yapan "
        "lider fon listelenmiştir. Oran, tür liderinin getirisinin genel liderin getirisine oranıdır "
        "(%100 = tür lideri aynı zamanda genel lider)."
    )
    doc.add_paragraph()

    if not liderler.empty:
        for tf in TF_ETIKET.values():
            sub = liderler[liderler["timeframe"] == tf]
            if sub.empty:
                continue
            _baslik(doc, f"  {tf}", seviye=2)
            genel = sub["genel_lider_getiri_pct"].iloc[0]
            genel_fon = sub["genel_lider_fon"].iloc[0]
            _paragraf(doc, f"Genel lider: {genel_fon}", bold=True)
            _paragraf(doc, f"Getiri: %{genel:.2f}")
            _paragraf(doc, "Tür bazında liderler:")
            for _, r in sub.iterrows():
                oran_metin = f" — genel liderin %{r['oran_pct']:.0f}'i" if r.get("oran_pct") is not None else ""
                _paragraf(doc, f"  • {r['tur']}: {r['lider_fon_adi']} → %{r['lider_getiri_pct']:.2f}{oran_metin}", font_size=10)
            doc.add_paragraph()
    else:
        _paragraf(doc, "Tür bilgisi (Şemsiye) bulunamadığı için tür bazlı lider listesi üretilemedi.")

    # --- 6. İlk 20 sıralama tablosu ---
    _baslik(doc, "6. Genel Sıralama (İlk 20)", seviye=1)
    _paragraf(
        doc,
        "Aşağıda toplam puana göre sıralanmış ilk 20 fon yer almaktadır. Getiriler yüzde olarak verilmiştir."
    )
    doc.add_paragraph()

    tablo_sutunlari = [c for c in ["siralama", "fon_adi", "Kod", "Şemsiye", "toplam_puan", "1_ay", "3_ay", "6_ay", "1_yil"] if c in display.columns]
    tablo_veri = display.head(20)
    if tablo_sutunlari and not tablo_veri.empty:
        table = doc.add_table(rows=1 + len(tablo_veri), cols=len(tablo_sutunlari))
        table.style = "Table Grid"
        hdr = table.rows[0].cells
        for j, col in enumerate(tablo_sutunlari):
            hdr[j].text = "Kod (kısaltma)" if col == "Kod" else str(col)
        for satir_no, (_, row) in enumerate(tablo_veri.iterrows()):
            r = table.rows[1 + satir_no].cells
            for j, col in enumerate(tablo_sutunlari):
                val = row.get(col, "")
                r[j].text = str(val)[:80] if isinstance(val, str) else str(val)
    else:
        _paragraf(doc, "Tablo verisi yok.")

    doc.add_paragraph()
    _paragraf(
        doc,
        "Detaylı sonuçlar fon_tarama_sonuc.xlsx / fon_tarama_sonuc.csv dosyalarında; "
        "tür bazlı liderler tur_bazi_liderler.xlsx dosyasında bulunur.",
        italic=True,
        font_size=10,
    )
    _paragraf(doc, f"Oluşturulma: {datetime.now().strftime('%d.%m.%Y %H:%M')} — Haftalık analiz; rapor her hafta güncellenir.", italic=True, font_size=9)

    doc.save(str(out_path))
    return out_path


def cikti_aciklamasi_doc_olustur(cikti_yolu: str | Path | None = None) -> Path:
    """
    Projenin ne çıktı verdiğini anlatan Word belgesi oluşturur (cikti_aciklamasi.docx).
    """
    doc = Document()
    out_dir = Path(cikti_yolu) if cikti_yolu else Path(__file__).resolve().parent
    out_path = out_dir / "cikti_aciklamasi.docx"

    _baslik(doc, "Fon Tarama Projesi – Çıktı Açıklaması", seviye=0)
    _paragraf(doc, "Bu analizler her hafta alınır; tüm çıktılar (raporlar, tablolar, GPT metni) her hafta güncellenir.", italic=True, font_size=10)
    _paragraf(doc, f"Oluşturulma: {datetime.now().strftime('%d.%m.%Y %H:%M')}", italic=True, font_size=10)
    _paragraf(doc, "Kod = Fon kısaltması (ör. ITC, VPS, BVD). Tüm tablolarda yer alır.", italic=True, font_size=10)
    doc.add_paragraph()

    _baslik(doc, "1. en_iyi_fon.py çalıştırıldığında", seviye=1)
    _paragraf(doc, "Aşağıdaki dosyalar üretilir:", bold=True)
    _paragraf(
        doc,
        "• en_iyi_guncel_fonlar.xlsx — İki sayfa: (1) En iyi N fon (sıra, tür içi sıra, fon adı, Kod, Şemsiye, "
        "toplam puan, bileşik skor, neden, 1 ay/3 ay/6 ay/1 yıl getiri %, Net Giriş/Çıkış, Fon Toplam Değeri, "
        "Yatırımcı Sayısı %). (2) İlk 30 fonun sektör dağılımı (Şemsiye, Adet, Yüzde %)."
    )
    _paragraf(
        doc,
        "• en_iyi_guncel_fonlar_tam_liste.xlsx — Aynı sütunlarla tüm fonlar (bileşik skor sıralı)."
    )
    _paragraf(
        doc,
        "• ilk30_sektor_dagilimi.csv — İlk 30’daki fonların sektör (Şemsiye) dağılımı."
    )
    _paragraf(
        doc,
        "• yonlendirmeler.txt / yonlendirmeler.md — Yapay zeka yönlendirmeleri (timeframe, nakit akışı, "
        "tür çeşitlendirme, benchmark, faiz, uyarılar vb.)."
    )
    _paragraf(doc, "Konsol: Özet (kaç fon yüklendi, cashflow filtre sonrası kaç kaldı), ilk 15 fon tablosu, "
        "ilk 30 sektör dağılımı, yönlendirmeler metni. Word raporunda ayrıca sektör kıyaslaması (şemsiye bazında fon sayısı, ortalama toplam puan, ortalama 1 ay getiri; sıralama 1 aya göre) tablosu yer alır.")
    doc.add_paragraph()

    _baslik(doc, "2. run_fintables.py çalıştırıldığında", seviye=1)
    _paragraf(doc, "Aşağıdaki dosyalar üretilir:", bold=True)
    _paragraf(
        doc,
        "• fon_tarama_sonuc.xlsx / fon_tarama_sonuc.csv — Tüm fonlar: sıralama, fon adı, Kod, Şemsiye, "
        "toplam puan, 1 ay/3 ay/6 ay/1 yıl getiri %, her timeframe puanı, Net Giriş/Çıkış, Fon Toplam Değeri, "
        "Yatırımcı Sayısı %."
    )
    _paragraf(
        doc,
        "• tur_bazi_liderler.xlsx — Her timeframe (1 Ay, 3 Ay, 6 Ay, 1 Yıl) için her türde (Şemsiye) lider fon: "
        "timeframe, tür, lider fon adı, lider getiri %, genel lider getiri %, genel lider fon, oran %."
    )
    _paragraf(
        doc,
        "• fon_tarama_raporu.docx — Haftalık Word raporu: en üstte 'Paramı nereye taşıyayım? – Haftalık öneri' (ilk 5 fon), "
        "amaç/kapsam, metodoloji, özet istatistikler, sektör kıyaslaması, tür bazlı liderler, ilk 20 sıralama tablosu."
    )
    _paragraf(
        doc,
        "• parami_nereye_tasiyayim.txt — Haftalık öneri: Kenarda duran yatırım paranızı hangi fona taşıyabileceğinizi "
        "(son 1 ay getirisine göre ilk 5 fon) tek sayfada özetler; her hafta güncellenir."
    )
    _paragraf(
        doc,
        "• final_aday_listesi.xlsx — Karar motoru için final aday (5–8 fon): 1 ay top 15 ∩ skor ≥ 3; "
        "her fon için neden_ilk10 özeti, haftalık sıra/net giriş deltası, low_base. Portföy kurulumunda bu listeyi kullan."
    )
    _paragraf(
        doc,
        "• momentum_portfoy_70_30.xlsx — Skor adaylardan top 2 fon, %70 / %30 ağırlık."
    )
    _paragraf(
        doc,
        "• saf_momentum_secim.xlsx — 1 ay top 10 içinden ivme + güçlü büyüme/aşırı giriş ile en fazla 3 fon."
    )
    _paragraf(
        doc,
        "• onceden_hafta_snapshot.json — Bir sonraki çalıştırmada haftalık delta (sıra değişimi, net giriş değişimi) "
        "ve sektör rotasyonu için kullanılır; otomatik yazılır/okunur."
    )
    _paragraf(
        doc,
        "• gpt_icin_tum_veriler.txt — Karar özeti (ham tablo değil): final aday listesi, neden_ilk10, haftalık delta, "
        "sektör rotasyonu özeti, GPT'ye yapıştırılacak tüm veriler; GPT'den ayrıca 'detay ss istenen fonlar' listesi istenir."
    )
    _paragraf(doc, "Konsol: Yüklenen satır sayısı, filtre sonrası kalan, cashflow birleşti mi, "
        "ilk 20 ve son 10 sıralama, tür bazlı liderler özeti, Word raporu yolu.")
    doc.add_paragraph()

    _baslik(doc, "3. Özet", seviye=1)
    _paragraf(
        doc,
        "Proje çıktıları: Excel/CSV tabloları (en iyi fon listesi, tam liste, sektör dağılımı, tür bazlı liderler, "
        "genel tarama sonucu), Word raporu (fon_tarama_raporu.docx), yönlendirmeler (txt/md) ve konsol özeti. "
        "Analizler haftalık alınır; bu açıklama belgesi (cikti_aciklamasi.docx) ne çıktı verildiğini özetler."
    )

    doc.save(str(out_path))
    return out_path
