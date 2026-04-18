import json
import os

db_path = "/Users/alimacpc/fon/mega_etf_database.json"
out_path = "/Users/alimacpc/fon/tum_fon_turleri.txt"

def get_category_and_benchmark(name):
    if not isinstance(name, str):
        return 'S&P 500 Broad Market', 'SPY (S&P 500)'
        
    ad_lower = name.lower()
    if 'goldman sachs' in ad_lower and not ('gold miners' in ad_lower):
        ad_lower = ad_lower.replace('goldman sachs', '')
        
    if 'oil' in ad_lower or 'crude' in ad_lower or 'wti' in ad_lower: return 'Ham Petrol (WTI/Brent)', 'USO (WTI Fonu)'
    elif 'brent' in ad_lower: return 'Brent Petrol', 'BNO (Brent Fonu)'
    elif 'energy' in ad_lower or 'gas' in ad_lower: return 'Ağır Enerji / Doğalgaz', 'XLE (Enerji Vektörü)'
    elif 'gold' in ad_lower: return 'Fiziki Altın / Madencilik', 'GLD (Altın Hisseleri)'
    elif 'silver' in ad_lower: return 'Fiziki Gümüş / Madencilik', 'SLV (Gümüş Hisseleri)'
    elif 'crypto' in ad_lower or 'bitcoin' in ad_lower or 'blockchain' in ad_lower: return 'Kripto / Dijital Varlıklar', 'IBIT (Bitcoin Kurumsal)'
    elif 'tech' in ad_lower or 'software' in ad_lower or 'cyber' in ad_lower: return 'Yüksek Teknoloji (IT)', 'XLK (Teknoloji)'
    elif 'semi' in ad_lower or 'chip' in ad_lower: return 'Yarı İletken Sektörü', 'SMH (Çip Sektörü)'
    elif 'bio' in ad_lower or 'genom' in ad_lower: return 'Biyoteknoloji Endüstrisi', 'XBI (Biyoteknoloji)'
    elif 'health' in ad_lower or 'med' in ad_lower: return 'Sağlık Sektörü (Geniş)', 'XLV (Sağlık)'
    elif 'finan' in ad_lower or 'bank' in ad_lower: return 'Banka ve Finans', 'XLF (Banka/Finans)'
    elif 'estate' in ad_lower or 'reit' in ad_lower: return 'Gayrimenkul (GYO)', 'VNQ (Gayrimenkul / REIT)'
    elif 'agri' in ad_lower or 'food' in ad_lower: return 'Tarım ve Gıda', 'DBA (Tarım Sepeti)'
    elif 'commodit' in ad_lower or 'metals' in ad_lower or 'miner' in ad_lower: return 'Emtia Sepeti / Maden', 'DBC (Geniş Emtia)'
    elif 'transport' in ad_lower or 'industr' in ad_lower or 'aero' in ad_lower or 'shipping' in ad_lower: return 'Endüstri ve Taşımacılık', 'XLI (Endüstri & Yük)'
    elif 'consum' in ad_lower or 'retail' in ad_lower or 'auto' in ad_lower: return 'Tüketim Ürünleri', 'XLY (Tüketim)'
    elif 'dividend' in ad_lower or 'income' in ad_lower or 'yield' in ad_lower or 'value' in ad_lower: return 'Yüksek Temettü / Sabit Getiri', 'SCHD (Temettü Liderleri)'
    elif 'bond' in ad_lower or 'treasury' in ad_lower or 'fixed income' in ad_lower or 't-bill' in ad_lower or 'mbs' in ad_lower or 'fixed rate' in ad_lower: return 'Hazine / Tahvil', 'TLT (20 Yıllık Tahvil)'
    elif 'emerging' in ad_lower or 'china' in ad_lower or 'india' in ad_lower or 'brazil' in ad_lower or 'taiwan' in ad_lower or 'korea' in ad_lower or 'mexico' in ad_lower: return 'Gelişen Piyasalar (Emerging)', 'VWO (Gelişen Piyasalar)'
    elif 'europe' in ad_lower or 'japan' in ad_lower or 'australia' in ad_lower or 'germany' in ad_lower or 'france' in ad_lower or 'international' in ad_lower or 'msci' in ad_lower or 'global x' in ad_lower or 'developed' in ad_lower or 'ex-us' in ad_lower: return 'Gelişmiş Dış Piyasalar', 'VEA (Gelişmiş Dış Piyasalar)'
    elif 'dow jones' in ad_lower or 'dow' in ad_lower: return 'Dow Jones Sanayi', 'DIA (Dow Jones)'
    elif 'nasdaq' in ad_lower or 'ndx' in ad_lower: return 'Nasdaq 100', 'QQQ (Nasdaq 100)'
    elif 'russell' in ad_lower or 'small cap' in ad_lower: return 'Russell 2000 (Küçük Ölçekli)', 'IWM (Russell 2000)'
    else: return 'S&P 500 Broad Market', 'SPY (S&P 500 Genel Borsa)'

try:
    with open(db_path, "r", encoding="utf-8") as f:
        data = json.load(f).get("mega_universe", [])

    results = {}
    for item in data:
        kod = item.get("Kod", "N/A")
        ad = item.get("Ad", "N/A")
        cat, bench = get_category_and_benchmark(ad)
        
        if cat not in results:
            results[cat] = {"bench": bench, "funds": []}
        results[cat]["funds"].append((kod, ad))

    out_lines = []
    
    for cat in sorted(results.keys()):
        bench = results[cat]["bench"]
        funds = sorted(results[cat]["funds"], key=lambda x: x[0])
        
        out_lines.append(f"=== {cat} ({len(funds)} ETF) ===")
        out_lines.append(f"🎯 Kıyaslanacağı (Onu Geçmek Zorunda Olduğu) Ana Endeks: {bench}")
        out_lines.append("─────────────────────────────────────────────────────────")
        for kod, ad in funds:
            out_lines.append(f"▪️ {kod.ljust(5)} | {ad}")
        out_lines.append("\n")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines))
        
    print(f"Tracking Benchmarks successfully mapped to {out_path}")
    
except Exception as e:
    print(f"Hata: {e}")
