"""
Maximum Decision Dataset – Sadece 3 Excel (yield, cashflow, growth).
Tüm anlamlı türetilmiş metrikleri üretir; GPT'ye gönderilecek tek master dataset + özet tablolar.
Harici veri kullanılmaz. Eksik değerler NULL (sessiz doldurma yok).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


# Ham kolon adları (çıktıda kullanılacak)
HAM_KOD = "Kod"
HAM_BASLIK = "Başlık"
HAM_SEMSIYE = "Şemsiye"
HAM_1AY = "1 Ay"
HAM_3AY = "3 Ay"
HAM_6AY = "6 Ay"
HAM_1YIL = "1 Yıl"
HAM_NET_GIRIS = "Net Giriş"
HAM_FON_TOPLAM = "Fon Toplam Değeri"
HAM_YATIRIMCI_PCT = "Yatırımcı %"
HAM_PORTFOY_PCT = "Portföy %"
HAM_DOLASIMDAKI_PAY = "Dolaşımdaki Pay"


def _numeric_clean(ser: pd.Series) -> pd.Series:
    """Numeric kolonu temizle; geçersiz değerler NULL. Sessiz doldurma yok."""
    out = pd.to_numeric(ser.astype(str).str.replace(",", ".", regex=False), errors="coerce")
    return out


def load_yield(path: Path) -> pd.DataFrame:
    """Yield Excel: Sadece Kod, Başlık, Şemsiye, 1 Ay, 3 Ay, 6 Ay, 1 Yıl (ondalık: 0.05 = %5)."""
    df = pd.read_excel(path, sheet_name="data", header=0)
    # Sadece istenen ham kolonlar
    getiri_map = {"1 Ay (%)": HAM_1AY, "3 Ay (%)": HAM_3AY, "6 Ay (%)": HAM_6AY, "1 Yıl (%)": HAM_1YIL}
    for col, new_name in getiri_map.items():
        if col in df.columns:
            v = _numeric_clean(df[col])
            if v.notna().any() and v.abs().max() > 1.5:
                v = v / 100.0
            df[new_name] = v
            df = df.drop(columns=[col], errors="ignore")
    for old, new in [("Başlık", HAM_BASLIK), ("Şemsiye", HAM_SEMSIYE), ("Kod", HAM_KOD)]:
        if old in df.columns and old != new:
            df = df.rename(columns={old: new})
    if HAM_KOD not in df.columns and "Kod" in df.columns:
        df[HAM_KOD] = df["Kod"]
    df[HAM_KOD] = df[HAM_KOD].astype(str).str.strip()
    ham_yield_cols = [HAM_KOD, HAM_BASLIK, HAM_SEMSIYE, HAM_1AY, HAM_3AY, HAM_6AY, HAM_1YIL]
    df = df[[c for c in ham_yield_cols if c in df.columns]].copy()
    return df


def load_cashflow(path: Path) -> pd.DataFrame | None:
    """Cashflow Excel: Kod, Net Giriş, Fon Toplam Değeri, Yatırımcı %."""
    if not path.exists():
        return None
    df = pd.read_excel(path, sheet_name="data", header=0)
    if "Kod" not in df.columns:
        return None
    df = df.copy()
    df["Kod"] = df["Kod"].astype(str).str.strip()
    col_map = {
        "Net Giriş / Çıkış": HAM_NET_GIRIS,
        "Fon Toplam Değeri": HAM_FON_TOPLAM,
        "Yatırımcı Sayısı (%)": HAM_YATIRIMCI_PCT,
    }
    for old, new in col_map.items():
        if old in df.columns:
            df[new] = _numeric_clean(df[old])
            df = df.drop(columns=[old], errors="ignore")
    out_cols = [HAM_KOD] + [c for c in [HAM_NET_GIRIS, HAM_FON_TOPLAM, HAM_YATIRIMCI_PCT] if c in df.columns]
    return df[out_cols].copy()


def load_growth(path: Path) -> pd.DataFrame | None:
    """Growth Excel: Kod, Portföy %, Dolaşımdaki Pay."""
    if not path.exists():
        return None
    df = pd.read_excel(path, sheet_name="data", header=0)
    if "Kod" not in df.columns:
        return None
    df = df.copy()
    df["Kod"] = df["Kod"].astype(str).str.strip()
    col_map = {"Portföy (%)": HAM_PORTFOY_PCT, "Dolaşımdaki Pay (%)": HAM_DOLASIMDAKI_PAY}
    for old, new in col_map.items():
        if old in df.columns:
            df[new] = _numeric_clean(df[old])
            df = df.drop(columns=[old], errors="ignore")
    out_cols = [HAM_KOD] + [c for c in [HAM_PORTFOY_PCT, HAM_DOLASIMDAKI_PAY] if c in df.columns]
    return df[out_cols].copy()


def merge_all(yield_df: pd.DataFrame, cashflow_df: pd.DataFrame | None, growth_df: pd.DataFrame | None) -> pd.DataFrame:
    """Kod üzerinden left merge. Eksik NULL kalır. Ham kolonlar yoksa NULL sütun eklenir."""
    df = yield_df.copy()
    if cashflow_df is not None:
        df = df.merge(cashflow_df, on=HAM_KOD, how="left")
    else:
        for c in [HAM_NET_GIRIS, HAM_FON_TOPLAM, HAM_YATIRIMCI_PCT]:
            df[c] = np.nan
    if growth_df is not None:
        df = df.merge(growth_df, on=HAM_KOD, how="left")
    else:
        for c in [HAM_PORTFOY_PCT, HAM_DOLASIMDAKI_PAY]:
            df[c] = np.nan
    return df


def add_return_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Ortalama aylıklaştırma, momentum oranları, ivme skoru, deceleration, rank, score."""
    out = df.copy()
    # A) avg_3m, avg_6m, avg_12m (basit bölüm; NULL yayılır)
    out["avg_3m"] = out[HAM_3AY] / 3.0 if HAM_3AY in out.columns else np.nan
    out["avg_6m"] = out[HAM_6AY] / 6.0 if HAM_6AY in out.columns else np.nan
    out["avg_12m"] = out[HAM_1YIL] / 12.0 if HAM_1YIL in out.columns else np.nan
    # B) Momentum oranları (bölüm; 0 payda NULL)
    ay1 = out[HAM_1AY]
    a3 = out["avg_3m"]
    a6 = out["avg_6m"]
    out["mom_ratio_1_3"] = ay1 / a3.replace(0, np.nan) if a3 is not None else np.nan
    out["mom_ratio_3_6"] = a3 / a6.replace(0, np.nan) if a6 is not None else np.nan
    out["mom_ratio_1_6"] = ay1 / a6.replace(0, np.nan) if a6 is not None else np.nan
    # C) İvme skoru 0-3
    out["momentum_acceleration_score"] = 0
    if HAM_1AY in out.columns:
        out["momentum_acceleration_score"] = (
            (out[HAM_1AY] > out["avg_3m"]).astype(int)
            + (out["avg_3m"] > out["avg_6m"]).astype(int)
            + (out[HAM_1AY] > out["avg_6m"]).astype(int)
        )
    # D) Deceleration flag
    out["deceleration_flag"] = out[HAM_1AY] < out["avg_3m"] if HAM_1AY in out.columns else False
    # E) Getiri sıra (descending: en yüksek = 1)
    for col, rank_col in [(HAM_1AY, "rank_1m"), (HAM_3AY, "rank_3m"), (HAM_6AY, "rank_6m"), (HAM_1YIL, "rank_12m")]:
        if col in out.columns:
            out[rank_col] = out[col].rank(ascending=False, method="min", na_option="keep").astype("Int64")
    # F) Reverse rank score
    if "rank_1m" in out.columns:
        max_r = out["rank_1m"].max()
        if pd.isna(max_r):
            max_r = 0
        out["score_1m"] = (int(max_r) - out["rank_1m"].fillna(0).astype(int) + 1).astype("Int64")
        out.loc[out["rank_1m"].isna(), "score_1m"] = pd.NA
    return out


def add_cashflow_derived(df: pd.DataFrame) -> pd.DataFrame:
    """FlowRatio, flow_intensity_rank, smart_money, positive_flow, negative_flow."""
    out = df.copy()
    net = out.get(HAM_NET_GIRIS)
    ftd = out.get(HAM_FON_TOPLAM)
    if net is not None and ftd is not None:
        ftd_safe = ftd.replace(0, np.nan)
        out["FlowRatio"] = net / ftd_safe
    else:
        out["FlowRatio"] = np.nan
    out["flow_intensity_rank"] = out["FlowRatio"].rank(ascending=False, method="min", na_option="keep").astype("Int64")
    port = out.get(HAM_PORTFOY_PCT)
    yat = out.get(HAM_YATIRIMCI_PCT)
    if port is not None and yat is not None:
        out["smart_money"] = "neutral"
        out.loc[port.fillna(0) > yat.fillna(0), "smart_money"] = "big_money"
        out.loc[yat.fillna(0) > port.fillna(0), "smart_money"] = "retail_flow"
    else:
        out["smart_money"] = None
    if net is not None:
        out["positive_flow"] = net > 0
        out["negative_flow"] = net < 0
    else:
        out["positive_flow"] = pd.NA
        out["negative_flow"] = pd.NA
    return out


def add_growth_derived(df: pd.DataFrame) -> pd.DataFrame:
    """Growth strength 0-2, growth_rank."""
    out = df.copy()
    out["growth_strength_score"] = 0
    port = out.get(HAM_PORTFOY_PCT)
    dolar = out.get(HAM_DOLASIMDAKI_PAY)
    if port is not None and port.notna().any():
        med_p = port.median()
        out["growth_strength_score"] = out["growth_strength_score"] + (port > med_p).fillna(False).astype(int)
    if dolar is not None and dolar.notna().any():
        med_d = dolar.median()
        out["growth_strength_score"] = out["growth_strength_score"] + (dolar > med_d).fillna(False).astype(int)
    out["growth_rank"] = out["growth_strength_score"].rank(ascending=False, method="min", na_option="keep").astype("Int64")
    return out


def add_risk_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """low_base_risk, extreme_return_flag, vol_proxy."""
    out = df.copy()
    ftd = out.get(HAM_FON_TOPLAM)
    out["low_base_risk"] = False
    if ftd is not None:
        valid = ftd.dropna()
        if len(valid) > 0:
            p20 = valid.quantile(0.20)
            out["low_base_risk"] = (ftd <= p20) & ftd.notna()
    a6 = out.get(HAM_6AY)
    a12 = out.get(HAM_1YIL)
    out["extreme_return_flag"] = False
    if a6 is not None:
        v = a6.dropna()
        if len(v) > 0:
            out["extreme_return_flag"] = out["extreme_return_flag"] | (a6 >= v.quantile(0.95))
    if a12 is not None:
        v = a12.dropna()
        if len(v) > 0:
            out["extreme_return_flag"] = out["extreme_return_flag"] | (a12 >= v.quantile(0.95))
    ay1 = out.get(HAM_1AY)
    a3 = out.get("avg_3m")
    if ay1 is not None and a3 is not None:
        out["vol_proxy"] = (ay1 - a3).abs()
    else:
        out["vol_proxy"] = np.nan
    return out


def _rank_to_norm_100(rank_ser: pd.Series) -> pd.Series:
    """Rank (1=best) → 0-100 (100=best). NULL kalır."""
    r = rank_ser.astype(float)
    mx = r.max()
    if pd.isna(mx) or mx == 0:
        return rank_ser
    n = len(rank_ser)
    return ( (n - r + 1) / n * 100 ).round(2)


def add_composite_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Momentum composite, Smart Money composite, Overall quant 0-100."""
    out = df.copy()
    for rcol, ncol in [("rank_1m", "mom_comp_norm"), ("rank_3m", "_n3"), ("rank_6m", "_n6")]:
        if rcol in out.columns:
            out[ncol] = _rank_to_norm_100(out[rcol])
    if "_n3" in out.columns and "_n6" in out.columns and "mom_comp_norm" in out.columns:
        out["momentum_composite_score"] = (out["mom_comp_norm"] + out["_n3"] + out["_n6"]) / 3.0
    else:
        out["momentum_composite_score"] = np.nan
    out.drop(columns=["_n3", "_n6", "mom_comp_norm"], errors="ignore", inplace=True)
    if "FlowRatio" in out.columns and "growth_strength_score" in out.columns:
        fr_rank = out["FlowRatio"].rank(ascending=False, na_option="keep")
        fr_norm = _rank_to_norm_100(fr_rank)
        gr = out["growth_strength_score"].fillna(0) / 2.0 * 100
        out["smart_money_composite"] = (fr_norm.fillna(0) + gr) / 2.0
    else:
        out["smart_money_composite"] = np.nan
    # Overall Quant: 40% rank_1m, 20% rank_3m, 15% rank_6m, 15% FlowRatio rank, 10% Growth rank
    r1 = out["rank_1m"] if "rank_1m" in out.columns else pd.Series(np.nan, index=out.index)
    r3 = out["rank_3m"] if "rank_3m" in out.columns else pd.Series(np.nan, index=out.index)
    r6 = out["rank_6m"] if "rank_6m" in out.columns else pd.Series(np.nan, index=out.index)
    fr_r = out["flow_intensity_rank"] if "flow_intensity_rank" in out.columns else pd.Series(np.nan, index=out.index)
    gr_r = out["growth_rank"] if "growth_rank" in out.columns else pd.Series(np.nan, index=out.index)
    n = len(out)
    s1 = _rank_to_norm_100(r1)
    s3 = _rank_to_norm_100(r3)
    s6 = _rank_to_norm_100(r6)
    sf = _rank_to_norm_100(fr_r)
    sg = _rank_to_norm_100(gr_r)
    out["overall_quant_score"] = (
        0.40 * s1.fillna(0) + 0.20 * s3.fillna(0) + 0.15 * s6.fillna(0)
        + 0.15 * sf.fillna(0) + 0.10 * sg.fillna(0)
    ).round(2)
    return out


def add_flags(df: pd.DataFrame) -> pd.DataFrame:
    """out_of_top15_flag, flow_deterioration_flag, momentum_loss_flag."""
    out = df.copy()
    out["out_of_top15_flag"] = (out["rank_1m"] > 15) if "rank_1m" in out.columns else pd.NA
    out["flow_deterioration_flag"] = out["negative_flow"] if "negative_flow" in out.columns else pd.NA
    out["momentum_loss_flag"] = (out["momentum_acceleration_score"] <= 1) if "momentum_acceleration_score" in out.columns else pd.NA
    return out


def add_semsiye_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """Şemsiye bazlı ort_1m, ort_3m, ort_FlowRatio, ort_momentum_score, toplam_fon_sayısı → satırlara ekle."""
    if HAM_SEMSIYE not in df.columns:
        return df
    out = df.copy()
    agg_dict = {HAM_KOD: "count"}
    if HAM_1AY in out.columns:
        agg_dict[HAM_1AY] = "mean"
    if HAM_3AY in out.columns:
        agg_dict[HAM_3AY] = "mean"
    if "FlowRatio" in out.columns:
        agg_dict["FlowRatio"] = "mean"
    if "momentum_composite_score" in out.columns:
        agg_dict["momentum_composite_score"] = "mean"
    gr = out.groupby(HAM_SEMSIYE, dropna=False)
    agg = gr.agg(agg_dict)
    agg = agg.rename(columns={
        HAM_KOD: "toplam_fon_sayisi",
        HAM_1AY: "ort_1m",
        HAM_3AY: "ort_3m",
        "FlowRatio": "ort_FlowRatio",
        "momentum_composite_score": "ort_momentum_score",
    })
    for c in agg.columns:
        if c in out.columns:
            out = out.drop(columns=[c], errors="ignore")
    agg = agg.reset_index()
    out = out.merge(agg, on=HAM_SEMSIYE, how="left")
    return out


def build_master(df: pd.DataFrame) -> pd.DataFrame:
    """Tüm türetilmiş metrikleri sırayla ekle."""
    df = add_return_metrics(df)
    df = add_cashflow_derived(df)
    df = add_growth_derived(df)
    df = add_risk_analysis(df)
    df = add_composite_scores(df)
    df = add_flags(df)
    df = add_semsiye_analysis(df)
    return df


def write_master_csv(df: pd.DataFrame, path: Path) -> None:
    """Master dataset CSV; NULL boş veya NA."""
    df.to_csv(path, index=False, encoding="utf-8-sig", na_rep="NULL", date_format="%Y-%m-%d")


def write_master_excel(df: pd.DataFrame, path: Path) -> None:
    """Master dataset Excel."""
    df.to_excel(path, index=False, sheet_name="Master", na_rep="NULL")


def write_report(df: pd.DataFrame, path: Path) -> None:
    """1) Top 20 rank_1m  2) Top 10 Overall Quant  3) En güçlü 3 şemsiye  4) Riskli + yüksek momentum."""
    lines = []
    lines.append("=" * 60)
    lines.append("MAXIMUM DECISION DATASET – ÖZET RAPOR")
    lines.append("(Sadece 3 Excel; harici veri yok)")
    lines.append("=" * 60)
    lines.append("")
    # 1) Top 20 rank_1m
    lines.append("## 1) TOP 20 (rank_1m)")
    lines.append("-" * 50)
    if "rank_1m" in df.columns:
        top20 = df.dropna(subset=["rank_1m"]).nsmallest(20, "rank_1m")
        for _, row in top20.iterrows():
            kod = row.get(HAM_KOD, "")
            ad = str(row.get(HAM_BASLIK, ""))[:35]
            r = int(row["rank_1m"])
            ay1 = row.get(HAM_1AY)
            ay1_s = f"%{float(ay1)*100:.2f}" if pd.notna(ay1) else "NULL"
            lines.append(f"  {r} | {kod} | {ay1_s} | {ad}")
    else:
        lines.append("  (rank_1m yok)")
    lines.append("")
    # 2) Top 10 Overall Quant Score
    lines.append("## 2) TOP 10 OVERALL QUANT SCORE")
    lines.append("-" * 50)
    if "overall_quant_score" in df.columns:
        top10 = df.nlargest(10, "overall_quant_score")
        for _, row in top10.iterrows():
            kod = row.get(HAM_KOD, "")
            ad = str(row.get(HAM_BASLIK, ""))[:35]
            sc = row["overall_quant_score"]
            sc_s = f"{float(sc):.2f}" if pd.notna(sc) else "NULL"
            lines.append(f"  {kod} | score {sc_s} | {ad}")
    else:
        lines.append("  (overall_quant_score yok)")
    lines.append("")
    # 3) En güçlü 3 şemsiye
    lines.append("## 3) EN GÜÇLÜ 3 ŞEMSİYE (ort_1m yüksek)")
    lines.append("-" * 50)
    if "ort_1m" in df.columns and HAM_SEMSIYE in df.columns:
        sem_agg = df.groupby(HAM_SEMSIYE, dropna=False)["ort_1m"].mean().sort_values(ascending=False).head(3)
        for i, (sem, val) in enumerate(sem_agg.items(), 1):
            v_s = f"%{float(val)*100:.2f}" if pd.notna(val) else "NULL"
            lines.append(f"  {i}. {sem} | ort_1m: {v_s}")
    else:
        lines.append("  (Şemsiye/ort_1m yok)")
    lines.append("")
    # 4) Riskli ama yüksek momentum
    lines.append("## 4) RİSKLİ AMA YÜKSEK MOMENTUM (low_base_risk=True veya extreme_return_flag=True; rank_1m ≤ 30)")
    lines.append("-" * 50)
    risk = df[(df.get("low_base_risk", False) | df.get("extreme_return_flag", False)) & (df.get("rank_1m", 999) <= 30)]
    risk = risk.dropna(subset=["rank_1m"]).head(20)
    for _, row in risk.iterrows():
        kod = row.get(HAM_KOD, "")
        ad = str(row.get(HAM_BASLIK, ""))[:35]
        r = int(row["rank_1m"])
        lb = row.get("low_base_risk", False)
        ex = row.get("extreme_return_flag", False)
        lines.append(f"  {kod} | rank_1m={r} | low_base={lb} extreme_ret={ex} | {ad}")
    if len(risk) == 0:
        lines.append("  (Kriterlere uyan yok)")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Maximum Decision Dataset (3 Excel, tek master + özet).")
    parser.add_argument("--yield", dest="yield_path", default=None)
    parser.add_argument("--cashflow", dest="cashflow_path", default=None)
    parser.add_argument("--growth", dest="growth_path", default=None)
    parser.add_argument("--out-dir", default=None)
    args = parser.parse_args()

    out_dir = Path(args.out_dir) if args.out_dir else Path(__file__).resolve().parent
    yield_path = Path(args.yield_path or "/Users/alimacpc/Downloads/fintables_mutual_yield.xlsx")
    cashflow_path = Path(args.cashflow_path or "/Users/alimacpc/Downloads/fintables_mutual_cashflow.xlsx")
    growth_path = Path(args.growth_path or "/Users/alimacpc/Downloads/fintables_mutual_growth.xlsx")
    if not yield_path.exists():
        cashflow_path = yield_path.parent / "fintables_mutual_cashflow.xlsx"
        growth_path = yield_path.parent / "fintables_mutual_growth.xlsx"

    if not yield_path.exists():
        print(f"Hata: Yield dosyası yok: {yield_path}")
        return

    print("Yükleniyor: yield, cashflow, growth...")
    yield_df = load_yield(yield_path)
    cashflow_df = load_cashflow(cashflow_path) if cashflow_path.exists() else None
    growth_df = load_growth(growth_path) if growth_path.exists() else None
    df = merge_all(yield_df, cashflow_df, growth_df)
    print(f"  Merge sonrası satır: {len(df)}")

    print("Türetilmiş metrikler hesaplanıyor...")
    master = build_master(df)

    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / "maximum_decision_dataset.csv"
    xlsx_path = out_dir / "maximum_decision_dataset.xlsx"
    report_path = out_dir / "maximum_decision_dataset_ozet.txt"
    write_master_csv(master, csv_path)
    write_master_excel(master, xlsx_path)
    write_report(master, report_path)
    print(f"Master CSV: {csv_path}")
    print(f"Master Excel: {xlsx_path}")
    print(f"Özet rapor: {report_path}")


if __name__ == "__main__":
    main()
