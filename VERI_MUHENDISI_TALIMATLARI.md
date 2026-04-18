# Veri Mühendisi (Cursor) Talimatları – Fon Tarama Pipeline

Bu belge, Cursor'ın **veriyi rafine eden bir filtreleme istasyonu** gibi çalışmasını sağlar. Amaç: verinin saflığını ve strateji motoruna (karar vericiye) gidecek bilginin kalitesini belirlemek. Cursor sadece bir "hesap makinesi" değil; birleştirme, filtreleme, etiketleme ve çıktı formatını bu talimatlara göre uygular.

---

## 1. Hedef ve Veri Birleştirme

- **Ekteki 3 dosyayı (Yield, Cashflow, Growth) `Kod` (Ticker) sütunu üzerinden birleştir.**
- **Sadece TEFAS = True olan fonları dikkate al.** (Veri kaynağında `TEFAS` sütunu varsa bu filtre uygulanır; yoksa tüm yield satırları işlenir.)
- Yield = ana evren (getiri tablosu). Cashflow varsa evreni cashflow'da kalan Kod'larla sınırla. Growth varsa Kod ile merge et; Portföy (%), Dolaşımdaki Pay (%) ekle.

---

## 2. Filtreleme Algoritması (Eleme Aşaması)

Sırasıyla şu filtreleri uygula ve elenenleri raporla:

1. **Cashflow Filtresi (evren daraltma):**
   - Net Giriş/Çıkış değeri negatif olan fonları ele (para çıkışı).
   - Yatırımcı Sayısı (%) azalan (negatif) fonları ele (Momentum Kaybı riski).
   - Sonuç: Sadece bu evrende kalan Kod'lar yield tablosunda işlenir.

2. **Benchmark Kontrolü:**
   - **Hisse fonları:** İlgili BIST endeksiyle kıyasla (XU030, XU050, XU100, XUTUM – fon adı/şemsiye ile eşleşme). Herhangi bir periyotta (1, 3, 6, 12 ay) ilgili benchmark'ın altında kalan hisse fonunu ele.
   - **Altın/Gümüş fonları:** Altın fonu → altın benchmark; gümüş fonu → gümüş benchmark. Genel kıymetli maden → her iki benchmark ile kıyasla; ikisinin de altında kalanı ele.
   - **Diğer (endeks vermeyen):** Faiz (referans getiri) ile kıyasla; faizin altında kalanı ele.

3. **Tutarlılık (veri hatası):**
   - 1 ay ile 3 aylık getiriler arasında matematiksel tutarsızlık varsa (tolerans aşımı) o satırı sil. (Örn. 1 ay çok yüksek ama 3 ay çok düşükse tutarsız kabul et.)

---

## 3. Akıllı Etiketleme (Veri Zenginleştirme)

Filtreden geçen fonlara şu sütunları hesaplayarak ekle:

- **FlowRatio:** (Net Giriş / Çıkış) / (Fon Toplam Değeri). Oran %50'den büyükse (veya üst çeyrek) **"Aşırı Giriş"** etiketi; değilse **"Normal"**.
- **GrowthTag (growth_etiket):** Portföy büyümesi (Portföy %) üst çeyrekteyse **"Güçlü Büyüme"**, negatifse **"Küçülen portföy"**, aksi halde **"Normal"**.
- **Low Base Kontrolü:** Fon toplam değeri (AUM) sektör/evren ortalamasının çok altındaysa (alt %20) veya Portföy (%) / Yatırımcı Sayısı (%) aşırı yüksekse **"Low Base Riski"** uyarısı ekle (low_base, low_base_aciklama).
- **Alfa (kritik):** Her fonun, **içinde bulunduğu şemsiyenin ortalamasından ne kadar saptığını** yüzde puan olarak ekle:
  - `alfa_1_ay_pct` = (Fon 1 ay getirisi − Şemsiye ort. 1 ay getirisi) × 100  
  - Aynı mantıkla `alfa_3_ay_pct`, `alfa_6_ay_pct`, `alfa_1_yil_pct`.  
  - **Amaç:** Strateji motoru, fonun başarısının sadece piyasadan mı yoksa yöneticinin piyasayı gerçekten geride bırakıp bırakmadığını (Alfa) görebilsin.

---

## 4. Çıktı Formatı (GPT'ye Gelecek Metin)

Sonuçları şu bölümlere ayırarak **`gpt_icin_tum_veriler.txt`** (ve ilgili Excel/Word çıktıları) olarak hazırla:

1. **Haftalık Öneri (İlk 10):** Sadece 1 aylık getiriye göre sıralanmış en iyi 10 fonun künyesi; **Alfa 1ay (şemsiye ort. sapma)** dahil.
2. **Zombi Fon Uyarısı:** Yıllık getiri çok yüksek ama yatırımcı sayısı düşmüş fonlar listesi (varsa).
3. **Şemsiye Özeti:** Her fon türünün (Hisse, Değişken, Altın vb.) ortalama aylık getirisi ve ortalama FlowRatio; en güçlü şemsiye işaretli.
4. **Karar Motoru Datası:** GPT'nin (Strateji Motoru) okuyabileceği liste:
   - Fon kodu, tüm periyot getirileri (1/3/6/12 ay),
   - **Alfa (alfa_1_ay_pct, alfa_3_ay_pct, alfa_6_ay_pct, alfa_1_yil_pct)**,
   - zombi_fon, cashflow_etiket, growth_etiket, low_base, smart_money_type,
   - Haftalık delta (geçen haftaya göre sıra değişimi, net giriş değişimi).

---

## 5. Usta İşi – Karakter, Zombi, Beta, Sharpe

**5.0 Sharpe Oranı (Birim Risk Başına Getiri)**

- **Hesaplama:** Getiri / Standart Sapma. Birim risk başına alınan getiriyi ölçer.
- **Neden:** Sadece getiriye değil, riske göre ayarlanmış performansa bakmak için.
- **Veri:** Günlük getiri serisi geldiğinde `sharpe_orani` hesaplanacak; şimdilik sütun placeholder (NaN).

**5.1 Karakter Analizi (Fonun DNA'sı) – Maximum Drawdown**

- Sadece getiriye bakma; **1 ay içindeki en kötü günü (Maximum Drawdown)** rapora ekle.
- **Neden:** Bir fon %29 getirmiş olabilir ama süreçte bir günde %10 düşüp yatırımcıyı korkutmuş mu? Volatilite / psikolojik dayanıklılık ölçülür.
- **Veri:** Günlük getiri serisi geldiğinde `max_drawdown_1ay_pct` hesaplanacak; şimdilik sütun placeholder (NaN).

**5.2 Zombi Fon Uyarısı**

- **Kural:** Yıllık getirisi çok yüksek (örn. %100 üzeri) **ama** son dönemde yatırımcı sayısı %5'ten fazla düşmüş fonları **"Zombi Fon"** olarak işaretle ve uyar.
- **Neden:** Büyük kurumsal yatırımcı çıkınca fonun getirisi yüksek görünse de likiditesi ve heyecanı bitmiş olabilir; "yaşayan" fonlardan emin olalım.
- **Uygulama:** `1_yil > 100%` ve `Yatırımcı Sayısı (%) < -5` → zombi_fon=True, zombi_fon_aciklama doldurulur. GPT çıktısında "ZOMBİ FON UYARISI" listesi yer alır.

**5.3 Beta Kontrolü (Piyasa Duyarlılığı)**

- Fonun **BIST100 endeksine duyarlılığını (Beta)** ekle. Piyasa yükselirken daha fazla yükselen gerçek momentum fonlarını ayrıştırmak için kullanılır.
- Endeks %2 çıkarken fon %0.5 çıkıyorsa, fonun momentumu piyasadan bağımsızdır; endeks düşerken dik durabiliyorsa (Düşük Beta, Yüksek Alfa) "strateji dehası" adayıdır.
- **Veri:** Fon getiri serisi + BIST100 getiri serisi (aynı frekans) geldiğinde `beta_bist100` hesaplanacak; şimdilik sütun placeholder (NaN).

---

## 6. Cursor'a Neden Bunları Söylüyoruz? (Geliştirme Notu)

- **Smart Money (Büyük Para / Küçük Yatırımcı)** ve **Low Base Riski** çıktıları bu mantıkla üretiliyor.
- **Alfa** eklenmesinin nedeni: Karar verici, bir fonun (örn. PHE) başarısının sadece piyasadan mı yoksa yöneticinin piyasayı gerçekten geride bırakıp bırakmadığını net görebilsin.
- **Zombi Fon:** "Kim hızlı koşuyor"a ek olarak "hangi fon hâlâ yaşıyor" sorusu; yüksek getiri + yatırımcı düşüşü = kurumsal çıkış riski.
- **Sharpe:** Getiri/Standart Sapma (birim risk başına getiri). **Drawdown / Beta:** "Kim daha az yoruluyor" (drawdown), "kim daha akıllı" (beta; piyasa yükselirken daha fazla yükselen gerçek momentum ayrıştırmak için). Günlük/seri veri geldiğinde doldurulacak.
- Cursor bu dosyayı (gpt_icin_tum_veriler.txt + Excel'ler) hazırladıktan sonra, strateji motoru doğrudan **"Risk/Getiri Simülasyonu"** aşamasına geçebilir.

---

## Kısa Komut Seti (Cursor'a Kopyala-Yapıştır)

Aşağıdaki metni Cursor'a göndererek işleme başlatabilirsin:

```
Ekteki 3 dosyayı (Yield, Cashflow, Growth) Kod sütunu üzerinden birleştir. Sadece TEFAS = True olan fonları dikkate al.

Sırasıyla şu filtreleri uygula ve elenenleri raporla:
- Cashflow: Net Giriş/Çıkış negatif veya Yatırımcı Sayısı azalan → ele.
- Benchmark: Hisse fonları BIST endeksiyle, Altın/Gümüş ilgili benchmark ile; herhangi bir periyotta altında kalanı ele.
- Tutarlılık: 1 ay–3 ay getirileri tutarsızsa satırı sil.

Filtreden geçenlere ekle: FlowRatio ve "Aşırı Giriş" etiketi; GrowthTag (Güçlü Büyüme/Normal/Küçülen); Low Base uyarısı; Alfa (şemsiye ort. sapma); Zombi Fon (1_yil > %100 ve Yatırımcı Sayısı % < -5). Placeholder: max_drawdown_1ay_pct, beta_bist100.

Çıktı: (1) Haftalık Öneri İlk 10, (2) Zombi Fon Uyarısı (varsa), (3) Şemsiye Özeti, (4) Karar Motoru Datası — gpt_icin_tum_veriler.txt ve ilgili Excel/Word.
```

---

*Bu talimatlar `run_fintables.py`, `fon_filtre.py`, `rapor_doc.py` ve ilgili modüllerde uygulanır. Güncellemek için bu MD dosyasını ve kodu birlikte revize edin.*
