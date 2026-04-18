"""
Benchmark getirileri (timeframe bazlı).
Enflasyon (TÜFE), BIST 30, BIST 100, kıymetli maden getirileri.
Ondalık format: 0.05 = %5.

- BIST değerleri: python fetch_benchmarks.py --update-config ile internetten (Yahoo Finance) güncellenebilir.
- TÜFE/Enflasyon: TÜİK (data.tuik.gov.tr) bültenlerinden manuel güncelleyin.
- Kıymetli maden fonları endeks vermeyen sayılmaz; sadece altın/gümüş benchmark ile kıyaslanır.
"""

# Benchmark meta: raporlarda source ve as_of_date gösterilir
BENCHMARK_META = {
    "source": "fetch_benchmarks.py (Yahoo Finance) / manuel (TÜİK, config)",
    "as_of_date": "2026-02-13",  # fetch_benchmarks veya manuel güncelleme tarihi
}

# Timeframe sütun adları
TIMEFRAMES = ["1_ay", "3_ay", "6_ay", "1_yil"]

# Enflasyon (TÜFE) – örnek; gerçek veri ile güncelleyin
ENFLASYON = {
    "1_ay": 0.0060,   # %0.6
    "3_ay": 0.0180,   # %1.8
    "6_ay": 0.0360,   # %3.6
    "1_yil": 0.0750,  # %7.5
}

# Hisse endeksleri (XU030, XU050, XU100, XUTUM) – fon türüne göre kıyaslama
# Bu endeksin altında kalan hisse fonları elenir (örn. XU030 1 ay %17.23 ise, 1 ay getirisi %17.23'ün altındaki fon elenir).
# Güncel endeks getirileri ile güncelleyin. Ondalık: 0.1723 = %17.23.
BIST_30 = {  # XU030 – grafikteki güncel 1 ay getiri örnek: %17.23
    "1_ay": 0.0210,   # %17.23 (XU030 1 ay – güncel veri ile güncelleyin)
    "3_ay": 0.2999,
    "6_ay": 0.2483,
    "1_yil": 0.4682,
}
BIST_50 = {  # XU050
    "1_ay": 0.16,
    "3_ay": 0.058,
    "6_ay": 0.115,
    "1_yil": 0.245,
}
BIST_100 = {  # XU100 – grafikteki güncel 1 ay örnek: %15.71
    "1_ay": -0.0082,   # %15.71 (XU100 1 ay – güncel veri ile güncelleyin)
    "3_ay": 0.2587,
    "6_ay": 0.2161,
    "1_yil": 0.4514,
}
# XUTUM (BIST Tüm): 1_ay diğer endekslerle (XU030/XU050/XU100) aynı dönemde benzer seviyede olmalı;
# %1.80 şüpheli düşüktür. fetch_benchmarks.py --update-config ile güncel değer alınır; yoksa aşağıdaki placeholder kullanılır.
BIST_TUM = {  # XUTUM (BIST Tüm)
    "1_ay": 0.16,   # placeholder; XU050'e yakın (--guncelle-benchmark ile güncellenmeli)
    "3_ay": 0.055,
    "6_ay": 0.11,
    "1_yil": 0.23,
}
# Hisse fonu hangi endeksle eşleşir (fon adı/Şemsiye'de aranacak anahtar)
HISSE_BENCHMARK_ANAHTAR = {
    "30": BIST_30,
    "xu30": BIST_30,
    "bist 30": BIST_30,
    "50": BIST_50,
    "xu50": BIST_50,
    "bist 50": BIST_50,
    "100": BIST_100,
    "xu100": BIST_100,
    "bist 100": BIST_100,
    "tüm": BIST_TUM,
    "xutum": BIST_TUM,
    "bist tüm": BIST_TUM,
}

# Faiz (mevduat/faiz) – getiri bu oranın altındaysa fon elenir (cashflow filtre)
# Ondalık: 0.05 = %5. Kaynak: TL vadeli mevduat yıllık nominal aralıkları → dönem getirisi (basit bölüm).
# 1 ay: kaynak ~%40–45 → 0.035 (~%3,5) | 3 ay: ~%42–46 → 0.11 (~%11) | 6 ay: ~%40–44 → 0.21 (~%21) | 1 yıl: ~%40–42 → 0.41 (~%41)
FAIZ = {
    "1_ay": 0.0383,    # kaynak ~%40–45 → ~%3,5
    "3_ay": 0.1150,     # kaynak ~%42–46 → ~%11
    "6_ay": 0.2300,     # kaynak ~%40–44 → ~%21
    "1_yil": 0.4600,    # kaynak ~%40–42 → ~%41
}

# Kıymetli maden getirileri (fon adı/şemsiye eşleşmesi -> getiriler)
# Gümüş fonu → sadece gümüş benchmark; altın fonu → sadece altın benchmark;
# "Kıymetli maden" (genel, sadece altın/gümüş değil) → her iki benchmark ile kıyaslanır (ikisinin de altında kalan elenir).
KIMETLI_MADEN_BENCHMARK = {
    "altin": {
        "anahtar_kelimeler": ["altin", "altın", "gold"],
        "1_ay": 0.03,
        "3_ay": 0.08,
        "6_ay": 0.15,
        "1_yil": 0.40,
    },
    "gumus": {
        "anahtar_kelimeler": ["gümüş", "gumus", "silver"],
        "1_ay": 0.02,
        "3_ay": 0.06,
        "6_ay": 0.12,
        "1_yil": 0.30,
    },
    # "her_ikisi": config'te getiri yok; fon_filtre'de altın ve gümüş benchmark'larıyla birlikte kıyaslanır
}
