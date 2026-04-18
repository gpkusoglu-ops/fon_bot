"""fon_tarama modülü için pytest testleri."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from fon_tarama import (
    TIMEFRAMES,
    bosluklari_doldur,
    siralama_1_ay,
    timeframe_puanlari_ver,
    toplam_puan_ve_siralama,
    fon_tara,
)


def test_bosluklari_doldur_timed_cols_removed():
    """Ltd, 3_yil, 5_yil sütunları kaldırılır."""
    df = pd.DataFrame({
        "fon_adi": ["A", "B"],
        "1_ay": [0.01, 0.02],
        "3_ay": [0.03, 0.04],
        "6_ay": [0.05, 0.06],
        "1_yil": [0.10, 0.12],
        "3_yil": [0.20, 0.22],
        "Ltd": [0.50, 0.55],
    })
    out = bosluklari_doldur(df)
    assert "3_yil" not in out.columns
    assert "Ltd" not in out.columns
    assert "1_ay" in out.columns


def test_bosluklari_doldur_derives_missing():
    """Eksik 6_ay, var olan 1_ay ve 3_ay'dan türetilir (yaklaşık)."""
    df = pd.DataFrame({
        "fon_adi": ["F1"],
        "1_ay": [0.02],
        "3_ay": [0.06],
        "6_ay": [np.nan],
        "1_yil": [np.nan],
    })
    out = bosluklari_doldur(df)
    assert not pd.isna(out.loc[0, "6_ay"])


def test_siralama_1_ay_order():
    """siralama_1_ay: en yüksek 1_ay getirisi sıra 1 olur; sonuç siralama ile sıralı döner."""
    df = pd.DataFrame({
        "fon_adi": ["A", "B", "C"],
        "1_ay": [0.05, 0.10, 0.02],
        "3_ay": [0.06, 0.07, 0.04],
        "6_ay": [0.08, 0.09, 0.05],
        "1_yil": [0.15, 0.18, 0.12],
    })
    out = siralama_1_ay(df)
    # Sıralama: B en yüksek 1_ay → 1; A → 2; C → 3. Sonuç siralama ile sıralı: B, A, C
    assert out["siralama"].tolist() == [1, 2, 3]
    assert out.loc[out["fon_adi"] == "B", "siralama"].iloc[0] == 1


def test_timeframe_puanlari_ver_adds_columns():
    """timeframe_puanlari_ver puan_* sütunları ekler."""
    df = pd.DataFrame({
        "fon_adi": ["A", "B"],
        "1_ay": [0.01, 0.02],
        "3_ay": [0.03, 0.04],
        "6_ay": [0.05, 0.06],
        "1_yil": [0.10, 0.12],
    })
    out = timeframe_puanlari_ver(df)
    for tf in TIMEFRAMES:
        assert f"puan_{tf}" in out.columns


def test_toplam_puan_ve_siralama():
    """toplam_puan ve siralama sütunları oluşur."""
    df = pd.DataFrame({
        "fon_adi": ["A", "B"],
        "1_ay": [0.01, 0.02],
        "3_ay": [0.03, 0.04],
        "6_ay": [0.05, 0.06],
        "1_yil": [0.10, 0.12],
        "puan_1_ay": [1, 2],
        "puan_3_ay": [1, 2],
        "puan_6_ay": [1, 2],
        "puan_1_yil": [1, 2],
    })
    out = toplam_puan_ve_siralama(df)
    assert "toplam_puan" in out.columns
    assert "siralama" in out.columns


def test_fon_tara_pipeline():
    """fon_tara: boşluk doldur -> puan -> sıralama."""
    df = pd.DataFrame({
        "fon_adi": ["F1", "F2", "F3"],
        "1_ay": [0.02, 0.05, 0.03],
        "3_ay": [0.06, 0.10, 0.08],
        "6_ay": [0.10, 0.15, 0.12],
        "1_yil": [0.20, 0.25, 0.22],
    })
    out = fon_tara(df)
    assert len(out) == 3
    assert "siralama" in out.columns
    assert "toplam_puan" in out.columns
    assert out["siralama"].max() == 3
    assert out["siralama"].min() == 1
