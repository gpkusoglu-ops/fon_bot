"""fon_filtre modülü için pytest testleri."""
from __future__ import annotations

import pandas as pd
import pytest

from fon_filtre import (
    hisse_fonu_mask,
    kıymetli_maden_fonu_ve_benchmark,
    filtrele,
    veri_tutarliligi_mask,
)


def test_hisse_fonu_mask_semsiye():
    """Şemsiye'de 'hisse' geçen satır True."""
    df = pd.DataFrame({
        "fon_adi": ["X", "Y"],
        "Şemsiye": ["Hisse Senedi Serbest", "Değişken"],
        "1_ay": [0.02, 0.01],
        "3_ay": [0.05, 0.03],
        "6_ay": [0.08, 0.05],
        "1_yil": [0.15, 0.10],
    })
    mask = hisse_fonu_mask(df, semsiye_col="Şemsiye", baslik_col="fon_adi")
    assert mask.iloc[0]
    assert not mask.iloc[1]


def test_kıymetli_maden_fonu_ve_benchmark_altin():
    """Altın geçen satır maden=True, benchmark_key=altin."""
    df = pd.DataFrame({
        "fon_adi": ["Altın Fon A", "Gümüş Fon B", "Hisse C"],
        "Şemsiye": ["Kıymetli Maden", "Kıymetli Maden", "Hisse"],
        "1_ay": [0.03, 0.02, 0.05],
        "3_ay": [0.08, 0.06, 0.10],
        "6_ay": [0.15, 0.12, 0.18],
        "1_yil": [0.40, 0.30, 0.35],
    })
    is_maden, bench_key = kıymetli_maden_fonu_ve_benchmark(df, semsiye_col="Şemsiye", baslik_col="fon_adi")
    assert is_maden.iloc[0]
    assert bench_key.iloc[0] == "altin"
    assert is_maden.iloc[1]
    assert bench_key.iloc[1] == "gumus"
    assert not is_maden.iloc[2]


def test_filtrele_returns_subset():
    """filtrele tutarlı ve benchmark üstü fonları döner; en az sütunlar korunur."""
    df = pd.DataFrame({
        "fon_adi": ["Hisse 30 A", "Değişken B"],
        "Şemsiye": ["Hisse Senedi BIST 30", "Değişken"],
        "1_ay": [0.20, 0.02],
        "3_ay": [0.25, 0.02],
        "6_ay": [0.30, 0.03],
        "1_yil": [0.40, 0.05],
    })
    out = filtrele(df, tutarlilik_tolerans=0.50, semsiye_col="Şemsiye", baslik_col="fon_adi")
    assert isinstance(out, pd.DataFrame)
    assert len(out) <= len(df)
    assert "fon_adi" in out.columns
    assert "1_ay" in out.columns


def test_veri_tutarliligi_mask_consistent():
    """Tutarlı getiriler (1_ay^3 ~ 3_ay) True kalır."""
    df = pd.DataFrame({
        "fon_adi": ["F"],
        "1_ay": [0.02],
        "3_ay": (1.02 ** 3 - 1),
        "6_ay": [0.08],
        "1_yil": [0.18],
    })
    mask = veri_tutarliligi_mask(df, tolerans=0.25)
    assert mask.iloc[0]
