# Fon Tarama

Fon getirilerini işleyip boşluk doldurma, timeframe puanlama ve nihai sıralama üreten modül. **Analizler haftalık alınacak şekilde tasarlanmıştır;** raporlar, tablolar ve GPT metni her hafta güncellenir.

## Adımlar

1. **Boşlukları doldur**
   - `Ltd`, `3_yil`, `5_yil` sütunları kaldırılır.
   - Eksik getiriler, varolan getirilerden aylık oran türetilip ilgili periyoda vurularak hesaplanır; aynı hücre için birden fazla türetme varsa **ortalaması** alınır.

2. **Her timeframe için puan**
   - Her timeframe (1 ay, 3 ay, 6 ay, 1 yıl) için getiriye göre sıralama yapılır (yüksek getiri = daha iyi).
   - Sıralamaya göre puan: 1. = en yüksek puan, son sıra = 1.

3. **Toplam puan ve sıralama**
   - Tüm timeframe puanları toplanır, toplam puana göre nihai sıralama verilir.

## Kullanım

```python
import pandas as pd
from fon_tarama import fon_tara, bosluklari_doldur, timeframe_puanlari_ver, toplam_puan_ve_siralama

# DataFrame: fon adı + 1_ay, 3_ay, 6_ay, 1_yil (isteğe bağlı: 3_yil, 5_yil, Ltd — bunlar silinir)
# Getiriler ondalık olmalı (örn. 0.05 = %5)
df = pd.read_csv("fonlar.csv")

# Tüm pipeline
sonuc = fon_tara(df)
print(sonuc[["siralama", "fon_adi", "toplam_puan", "1_ay", "3_ay", "6_ay", "1_yil"]])

# Adım adım
dolu = bosluklari_doldur(df)
puanli = timeframe_puanlari_ver(dolu)
final = toplam_puan_ve_siralama(puanli)
```

## Filtreler (run_fintables ile)

2. **Enflasyon**: Tüm timeframelerde getirisi enflasyonun altında kalan fonlar elenir (`benchmark_config.ENFLASYON`).
3. **Hisse fonları**: Şemsiye/başlıkta "hisse" geçen fonlar BIST 30 ve BIST 100 ile karşılaştırılır; herhangi bir timeframe’de ikisinden birinin altında kalanlar elenir.
4. **Kıymetli maden**: "Altın", "gümüş" vb. geçen fonlar ilgili maden benchmark’ı ile kıyaslanır; altında kalanlar elenir (`benchmark_config.KIMETLI_MADEN_BENCHMARK`).
5. **Tutarlılık**: Bileşik getiri tutarlılığı bozuk satırlar (kısa periyottan türetilen uzun periyot ile uyumsuz) elenir.

Filtre sırası: tutarlılık → enflasyon → hisse/BIST → kıymetli maden.

## Benchmark ayarı

`benchmark_config.py` içinde **ENFLASYON**, **BIST_30**, **BIST_100** ve **KIMETLI_MADEN_BENCHMARK** getirileri ondalık (0.05 = %5). Gerçek TÜFE ve BIST getirileri ile güncelleyin.

## Sütun isimleri

- Fon adı: herhangi bir sayısal olmayan ilk sütun (örn. `fon_adi`).
- Zaman dilimleri: `1_ay`, `3_ay`, `6_ay`, `1_yil`. İstenmeyen: `Ltd`, `3_yil`, `5_yil`.
- Filtreler için Excel’de **Şemsiye** sütunu kullanılır (hisse / kıymetli maden ayrımı).

## En iyi güncel fon (getiri + cashflow)

**`en_iyi_fon.py`** hem getiri (`fintables_mutual_yield-2.xlsx`) hem cashflow (`fintables_mutual_cashflow.xlsx`) dosyalarını kullanır:

1. Getiri pipeline’ı çalışır (boşluk doldurma, filtreler, puanlama).
2. Cashflow **Kod** üzerinden birleştirilir (Net Giriş/Çıkış, Fon Toplam Değeri, Yatırımcı Sayısı %).
3. **Cashflow filtreleri:** Para çıkışı olanlar (Net Giriş/Çıkış &lt; 0) ve faiz altında getirisi olanlar (her timeframe’de getiri &lt; `benchmark_config.FAIZ`) elenir.
4. **Bileşik skor** = getiri puanı (normalize 0–100) × 0,85 + nakit girişi/yatırımcı artışı bonusu × 0,15.
5. En iyi N fon listelenir; her satırda **neden** sütunu (yüksek getiri puanı; net nakit girişi; yatırımcı artışı vb.) yer alır.
6. **Yönlendirmeler** (yapay zeka önerileri) `yonlendirmeler.txt` ve `yonlendirmeler.md` olarak kaydedilir. Faiz oranı `benchmark_config.FAIZ` ile güncellenebilir.

**Çıktılar:** `en_iyi_guncel_fonlar.xlsx` (top N), `en_iyi_guncel_fonlar_tam_liste.xlsx`, `yonlendirmeler.txt` / `.md`.

```bash
python3 en_iyi_fon.py
python3 en_iyi_fon.py --yield /path/to/yield.xlsx --cashflow /path/to/cashflow.xlsx --top 20 --out-dir ./cikti
```

## Testler

```bash
python3 -m pytest tests/ -v
```

`tests/test_fon_tarama.py`, `tests/test_fon_filtre.py`, `tests/test_run_fintables.py` — boşluk doldurma, sıralama, filtre maskeleri, cashflow filtreleri.

## CLI ve ortam değişkenleri

**run_fintables.py**
- `--yield` getiri Excel yolu, `--cashflow` cashflow Excel yolu, `--out-dir` çıktı klasörü.
- `--guncelle-benchmark`: Önce BIST 30/50/100/Tüm getirilerini internetten (Yahoo Finance) çekip `benchmark_config.py` günceller, sonra pipeline çalışır.
- `--log-file` / `--no-log-file`: Log dosyası (`fon_tarama.log`) yazılıp yazılmayacağı. Varsayılan: yazılır.
- `--debug`: DEBUG seviyesinde log.
- Ortam değişkeni: **FON_YIELD_PATH**, **FON_CASHFLOW_PATH** (varsayılan dosya yolları).

```bash
python3 run_fintables.py --yield /path/to/yield.xlsx --cashflow /path/to/cashflow.xlsx --out-dir ./cikti
python3 run_fintables.py --guncelle-benchmark
```

**en_iyi_fon.py**
- `--yield`, `--cashflow`, `--out-dir`, `--top`; **--guncelle-benchmark** (önce BIST güncelle).
- Varsayılan yollar: **FON_YIELD_PATH**, **FON_CASHFLOW_PATH**.

## Benchmark (BIST) internetten güncelleme

```bash
python3 fetch_benchmarks.py --update-config
```

BIST_30 (XU030.IS), BIST_50 (XU050.IS), BIST_100 (XU100.IS), BIST_TUM (XUTUM.IS) getirileri Yahoo Finance üzerinden hesaplanıp `benchmark_config.py` yazılır. TÜFE manuel (TÜİK bültenleri).

---

Örnek çalıştırma: `python3 fon_tarama.py`  
Fintables Excel ile (filtreli): `python3 run_fintables.py`  
En iyi güncel fon (getiri + cashflow): `python3 en_iyi_fon.py`
