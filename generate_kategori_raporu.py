import json
import csv
import os

db_path = "/Users/alimacpc/fon/mega_etf_database.json"
out_path = "/Users/alimacpc/fon/tum_fon_kategorileri.csv"

def classify_etf(name):
    if not isinstance(name, str):
        return 'Tematik ABD Endeksi'
        
    ad_lower = name.lower()
    if 'oil' in ad_lower or 'crude' in ad_lower: return 'Ham Petrol (WTI/Brent)'
    elif 'energy' in ad_lower or 'gas' in ad_lower: return 'Ağır Enerji / Doğalgaz'
    elif 'gold' in ad_lower: return 'Fiziki Altın / Madencilik'
    elif 'silver' in ad_lower: return 'Fiziki Gümüş / Madencilik'
    elif 'tech' in ad_lower or 'software' in ad_lower: return 'Yüksek Teknoloji (IT)'
    elif 'semi' in ad_lower or 'chip' in ad_lower: return 'Yarı İletken Sektörü'
    elif 'bio' in ad_lower or 'genomic' in ad_lower: return 'Biyoteknoloji Endüstrisi'
    elif 'health' in ad_lower or 'medical' in ad_lower: return 'Sağlık Sektörü (Geniş)'
    elif 'fin' in ad_lower or 'bank' in ad_lower: return 'Banka ve Finans'
    elif 'real estate' in ad_lower or 'reit' in ad_lower: return 'Gayrimenkul (GYO)'
    elif 'agri' in ad_lower or 'food' in ad_lower: return 'Tarım ve Gıda'
    elif 'commodity' in ad_lower or 'metals' in ad_lower: return 'Emtia Sepeti / Maden'
    elif 'shipping' in ad_lower or 'tanker' in ad_lower: return 'Deniz Nakliyat / Lojistik'
    elif 'dividend' in ad_lower or 'yield' in ad_lower: return 'Yüksek Temettü Endeksi'
    else: return 'Tematik ABD Endeksi'

if not os.path.exists(db_path):
    print("Veritabanı bulunamadı!")
    exit(1)

try:
    with open(db_path, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
        data = raw_data.get("mega_universe", [])
        
    print(f"Toplam okunan fon sayısı: {len(data)}")
    
    kategorize_liste = []
    
    for item in data:
        kod = item.get("Kod", "N/A")
        ad = item.get("Ad", "N/A")
        
        # Puan ve Getiri de ekleyelim ki daha değerli bir dosya olsun
        rank = item.get("mtf_alpha_score", 0.0)
        ret1m = item.get("1_ay", 0.0)
        max_dd = item.get("max_dd_1m", 0.0)
        
        kategori = classify_etf(ad)
        kategorize_liste.append({
            "Kategori (Sektör)": kategori,
            "Ticker (Sembol)": kod,
            "Fon Adı (Name)": ad,
            "1 Aylık Getiri": f"%{ret1m:.2f}",
            "Max Düşüş": f"%{max_dd:.2f}",
            "Momentum (Alpha Score)": f"{rank:.2f}"
        })
        
    # Kategorilere göre ve sonra Ticker'a göre sırala
    kategorize_liste.sort(key=lambda x: (x["Kategori (Sektör)"], x["Ticker (Sembol)"]))
    
    # CSV'ye yaz
    fieldnames = ["Kategori (Sektör)", "Ticker (Sembol)", "Fon Adı (Name)", "1 Aylık Getiri", "Max Düşüş", "Momentum (Alpha Score)"]
    with open(out_path, mode="w", newline="", encoding="utf-8-sig") as csv_f:
        writer = csv.DictWriter(csv_f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(kategorize_liste)
        
    print(f"✅ Başarıyla dışa aktarıldı: {out_path}")
    
except Exception as e:
    print(f"Hata oluştu: {e}")
