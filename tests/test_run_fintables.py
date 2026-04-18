"""run_fintables yardımcı fonksiyonları için pytest testleri (Excel dosyası gerekmez)."""
from __future__ import annotations

import pandas as pd
import pytest

from run_fintables import filtre_cashflow, COL_MAP, CASHFLOW_COLS
from fon_tarama import TIMEFRAMES


def test_filtre_cashflow_removes_negative_net():
    """Net Giriş/Çıkış < 0 olan satırlar elenir."""
    df = pd.DataFrame({
        "Kod": ["K1", "K2", "K3"],
        "Net Giriş / Çıkış": [100, -50, 0],
        "Fon Toplam Değeri": [1000, 2000, 3000],
        "Yatırımcı Sayısı (%)": [5, 3, 2],
    })
    out = filtre_cashflow(df)
    assert len(out) == 2
    assert out["Kod"].tolist() == ["K1", "K3"]


def test_filtre_cashflow_keeps_nan():
    """NaN olan Net Giriş satırı kalır (çıkış sayılmaz)."""
    df = pd.DataFrame({
        "Kod": ["K1", "K2"],
        "Net Giriş / Çıkış": [100, pd.NA],
        "Fon Toplam Değeri": [1000, 2000],
        "Yatırımcı Sayısı (%)": [5, 3],
    })
    out = filtre_cashflow(df)
    assert len(out) == 2


def test_col_map_keys():
    """COL_MAP Excel sütun adlarını pipeline sütunlarına çevirir."""
    assert COL_MAP.get("1 Ay (%)") == "1_ay"
    assert COL_MAP.get("1 Yıl (%)") == "1_yil"


def test_cashflow_cols_include_kod():
    """CASHFLOW_COLS Kod ve birleştirme sütunlarını içerir."""
    assert "Kod" in CASHFLOW_COLS
    assert "Net Giriş / Çıkış" in CASHFLOW_COLS
