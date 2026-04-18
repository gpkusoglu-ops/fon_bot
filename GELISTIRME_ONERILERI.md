# Fon Tarama – Geliştirme Önerileri

Aşağıdaki maddeler öncelik ve etkiye göre gruplanmıştır. İstediğiniz başlığı söylerseniz adım adım uygulayabiliriz.

---

## 1. Testler

- **Durum:** Projede şu an unit test yok.
- **Öneri:** `pytest` ile temel fonksiyonlara test ekleyin:
  - `fon_tarama`: `bosluklari_doldur`, `siralama_1_ay` (küçük örnek DataFrame ile)
  - `fon_filtre`: `hisse_fonu_mask`, `kıymetli_maden_fonu_ve_benchmark`, `filtrele` (sabit benchmark ile)
  - `run_fintables`: `load_fintables_excel` sütun eşlemesi, `filtre_cashflow`
- **Fayda:** Değişiklik yaparken regresyonları hemen görürsünüz.

---

## 2. Benchmark’ları pipeline’a entegre etmek

- **Durum:** BIST verisi `fetch_benchmarks.py --update-config` ile ayrı çalıştırılıyor.
- **Öneri:** `run_fintables.py` ve/veya `en_iyi_fon.py` başlarken isteğe bağlı “benchmark’ları güncelle” seçeneği:
  - Örnek: `python run_fintables.py --guncelle-benchmark` çalışınca önce `fetch_benchmarks --update-config` çağrılsın, sonra mevcut pipeline devam etsin.
- **Fayda:** Tek komutla güncel BIST + tarama/rapor.

---

## 3. Dosya yolları ve CLI

- **Durum:** `run_fintables.py` içinde yield/cashflow yolları sabit (`/Users/.../Downloads/...`).
- **Öneri:**
  - `run_fintables.py` için de `en_iyi_fon.py` gibi tam CLI: `--yield`, `--cashflow`, `--out-dir` (ve isteğe bağlı `--guncelle-benchmark`).
  - İsteğe bağlı ortam değişkeni: `FON_YIELD_PATH`, `FON_CASHFLOW_PATH` tanımlıysa varsayılan path yerine bunlar kullanılsın.
- **Fayda:** Farklı bilgisayar/kullanıcıda aynı repo, farklı dosya konumu.

---

## 4. Logging

- **Durum:** Çıktılar `print` ile.
- **Öneri:** `logging` modülü: seviye (INFO/DEBUG), isteğe bağlı dosyaya yazma, daha tutarlı mesajlar.
- **Fayda:** Hata ayıklama ve ileride log dosyasıyla takip.

---

## 5. TÜFE / enflasyon verisi

- **Durum:** TÜFE `benchmark_config.py` içinde manuel; `fetch_benchmarks.py` sadece BIST çekiyor.
- **Öneri:** TÜİK veya Trading Economics vb. kaynaktan (API veya kontrollü scraping) aylık/yıllık TÜFE çekip config’i güncelleyen bir fonksiyon (veya ayrı script). Kaynak değişebileceği için önce “tek seferlik script” veya dokümante edilmiş manuel adım olarak tasarlanabilir.
- **Fayda:** Enflasyon benchmark’ı da otomatik güncellenir.

---

## 6. Config / ortam değişkenleri

- **Durum:** Benchmark ve faiz `benchmark_config.py` içinde sabit.
- **Öneri:** İsteğe bağlı `.env` veya `config.yaml`: dosya yolları, `TOP_N`, toleranslar, benchmark dosya yolu. Uygulama önce env/config’e bakar, yoksa `benchmark_config.py` ve kod içi varsayılanlar kullanılır.
- **Fayda:** Ortama göre ayar değiştirmek için kodu değiştirmek gerekmez.

---

## 7. README ve dokümantasyon

- **Durum:** README’deki filtre açıklaması kısmen eski (enflasyon filtresi, hisse/kıymetli maden ayrımı güncel değil).
- **Öneri:** README’yi güncelleyin:
  - Filtre sırası: tutarlılık → hisse (endeks/enflasyon) → kıymetli maden (gümüş/altın/her ikisi) → endeks vermeyen (enflasyon).
  - Gümüş/altın/genel kıymetli maden kıyaslama mantığı.
  - `fetch_benchmarks.py` ve `--update-config` kullanımı.
  - İsteğe bağlı: “Çıktılar nerede, ne anlama geliyor?” kısa kılavuz (cikti_aciklamasi ile uyumlu).
- **Fayda:** Yeni bakan biri veya siz 6 ay sonra hızlıca hatırlarsınız.

---

## 8. Raporlara basit grafikler

- **Durum:** Raporlar tablo ve metin; görsel yok.
- **Öneri:** `matplotlib` veya `plotly` ile:
  - Sektör/tür dağılımı (ilk N fon) pasta veya çubuk,
  - 1 ay getirisi ilk 20 fon için çubuk grafik.
  Grafikler PNG/HTML olarak rapor klasörüne yazılabilir; Word raporuna “grafik dosyası eklenir” şeklinde referans verilebilir.
- **Fayda:** Sunum ve hızlı görsel özet.

---

## 9. BIST 50 / XUTUM otomatik

- **Durum:** `fetch_benchmarks.py` sadece XU030.IS ve XU100.IS kullanıyor.
- **Öneri:** Yahoo’da sembol varsa XU050.IS ve XUTUM (veya karşılığı) ekleyip `BIST_50` ve `BIST_TUM` değerlerini de `--update-config` ile güncellemek.
- **Fayda:** Hisse fonu–endeks eşlemesi tam set ile güncel kalır.

---

## 10. Hata mesajları ve kullanıcı yönlendirmesi

- **Durum:** Bazı hatalar genel (ör. `Exception`), dosya bulunamadığında ne yapılacağı her yerde aynı netlikte değil.
- **Öneri:** Dosya bulunamadığında: “Şu path kullanıldı; --yield / --cashflow ile path verebilirsiniz” gibi Türkçe, aksiyon odaklı mesajlar. Gerekirse `argparse` ile usage örneği ekleyin.
- **Fayda:** Kullanıcı (siz veya başkası) hatayı hemen anlar ve düzeltir.

---

## Özet öncelik

| Öncelik | Madde              | Neden                          |
|---------|--------------------|---------------------------------|
| Yüksek  | 2, 3               | Günlük kullanımı kolaylaştırır |
| Orta    | 1, 7               | Güven ve dokümantasyon         |
| Orta    | 5, 9               | Veri güncelliği                |
| Düşük   | 4, 6, 8, 10        | Bakım, raporlama, kullanım     |

İstediğiniz maddeyi söylerseniz (örn. “2 ve 3’ü yap” veya “sadece testleri ekle”) o adımları kodla birlikte uygulayabilirim.
