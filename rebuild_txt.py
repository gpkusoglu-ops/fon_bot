import json
import os
import sys

# Kategori bulma motorunu etf_scanner_bot'taki güncel listeye göre ayarlayalım
def classify_etf(name):
    if not isinstance(name, str):
        return 'S&P 500 Broad Market', 'SPY (S&P 500)'
    ad_lower = str(name).lower()
    
    if 'oil' in ad_lower or 'crude' in ad_lower or 'wti' in ad_lower: b = 'USO'; c = 'Ham Petrol (WTI/Brent)'
    elif 'brent' in ad_lower: b = 'BNO'; c = 'Brent Petrol'
    elif 'energy' in ad_lower or 'gas' in ad_lower: b = 'XLE'; c = 'Ağır Enerji / Doğalgaz'
    elif 'gold' in ad_lower: b = 'GLD'; c = 'Fiziki Altın / Madencilik'
    elif 'silver' in ad_lower: b = 'SLV'; c = 'Fiziki Gümüş / Madencilik'
    elif 'crypto' in ad_lower or 'bitcoin' in ad_lower or 'blockchain' in ad_lower: b = 'IBIT'; c = 'Kripto / Dijital Varlıklar'
    elif 'tech' in ad_lower or 'software' in ad_lower or 'cyber' in ad_lower: b = 'XLK'; c = 'Yüksek Teknoloji (IT)'
    elif 'semi' in ad_lower or 'chip' in ad_lower: b = 'SMH'; c = 'Yarı İletken Sektörü'
    elif 'bio' in ad_lower or 'genom' in ad_lower: b = 'XBI'; c = 'Biyoteknoloji Endüstrisi'
    elif 'health' in ad_lower or 'med' in ad_lower: b = 'XLV'; c = 'Sağlık Sektörü (Geniş)'
    elif 'finan' in ad_lower or 'bank' in ad_lower: b = 'XLF'; c = 'Banka ve Finans'
    elif 'estate' in ad_lower or 'reit' in ad_lower: b = 'VNQ'; c = 'Gayrimenkul (GYO)'
    elif 'agri' in ad_lower or 'food' in ad_lower: b = 'DBA'; c = 'Tarım ve Gıda'
    elif 'commodit' in ad_lower or 'metals' in ad_lower or 'miner' in ad_lower: b = 'DBC'; c = 'Emtia Sepeti / Maden'
    elif 'transport' in ad_lower or 'industr' in ad_lower or 'aero' in ad_lower or 'shipping' in ad_lower: b = 'XLI'; c = 'Endüstri ve Taşımacılık'
    elif 'consum' in ad_lower or 'retail' in ad_lower or 'auto' in ad_lower: b = 'XLY'; c = 'Tüketim Ürünleri'
    elif 'dividend' in ad_lower or 'income' in ad_lower or 'yield' in ad_lower or 'value' in ad_lower: b = 'SCHD'; c = 'Yüksek Temettü / Sabit Getiri'
    elif 'bond' in ad_lower or 'treasury' in ad_lower or 'fixed income' in ad_lower or 't-bill' in ad_lower: b = 'TLT'; c = 'Hazine / Tahvil'
    elif 'emerging' in ad_lower or 'china' in ad_lower or 'india' in ad_lower or 'brazil' in ad_lower or 'taiwan' in ad_lower or 'korea' in ad_lower or 'mexico' in ad_lower: b = 'VWO'; c = 'Gelişen Piyasalar (Emerging)'
    elif 'europe' in ad_lower or 'japan' in ad_lower or 'australia' in ad_lower or 'germany' in ad_lower or 'france' in ad_lower or 'international' in ad_lower or 'msci' in ad_lower or 'global x' in ad_lower or 'developed' in ad_lower or 'ex-us' in ad_lower: b = 'VEA'; c = 'Gelişmiş Dış Piyasalar'
    elif 'dow jones' in ad_lower or 'dow' in ad_lower: b = 'DIA'; c = 'Dow Jones Sanayi'
    elif 'nasdaq' in ad_lower or 'ndx' in ad_lower: b = 'QQQ'; c = 'Nasdaq 100'
    elif 'russell' in ad_lower or 'small cap' in ad_lower: b = 'IWM'; c = 'Russell 2000 (Küçük Ölçekli)'
    else: b = 'SPY'; c = 'S&P 500 Broad Market'
    return c, b

cat_to_macro = {
    'Ham Petrol (WTI/Brent)': 'USO',
    'Brent Petrol': 'BNO',
    'Ağır Enerji / Doğalgaz': 'XLE',
    'Fiziki Altın / Madencilik': 'GLD',
    'Fiziki Gümüş / Madencilik': 'SLV',
    'Kripto / Dijital Varlıklar': 'IBIT',
    'Yüksek Teknoloji (IT)': 'XLK',
    'Yarı İletken Sektörü': 'SMH',
    'Biyoteknoloji Endüstrisi': 'XBI',
    'Sağlık Sektörü (Geniş)': 'XLV',
    'Banka ve Finans': 'XLF',
    'Gayrimenkul (GYO)': 'VNQ',
    'Tarım ve Gıda': 'DBA',
    'Emtia Sepeti / Maden': 'DBC',
    'Endüstri ve Taşımacılık': 'XLI',
    'Tüketim Ürünleri': 'XLY',
    'Yüksek Temettü / Sabit Getiri': 'SCHD',
    'Hazine / Tahvil': 'TLT',
    'Gelişen Piyasalar (Emerging)': 'VWO',
    'Gelişmiş Dış Piyasalar': 'VEA',
    'Dow Jones Sanayi': 'DIA',
    'Nasdaq 100': 'QQQ',
    'Russell 2000 (Küçük Ölçekli)': 'IWM',
    'S&P 500 Broad Market': 'SPY'
}

txt_path = '/Users/alimacpc/fon/tum_fon_turleri.txt'
with open(txt_path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

macro_board = []
for line in lines:
    if line.startswith('==='):
        break
    macro_board.append(line)

# Emojileri macro mapping'den çıkaralım
emojis = {}
for line in macro_board:
    if '▪️' in line and '|' in line:
        # ▪️ 🟩 (🟥🟥): BEKLE 🟡 | S&P 500 (1H:%-0.2 | 1G:%+0.8)
        left_part = line.split('|')[0].replace('▪️ ', '').strip() # 🟩 (🟥🟥): BEKLE 🟡
        right_part = line.split('|')[1].split('(')[0].strip() # S&P 500
        emojis[right_part] = left_part
        
# 4 yeni endeks makro boardda henüz yok. Onlar için default emoji atıyoruz
emojis['Temettü/Değer'] = '▪️ ➖ (Yeni)'
emojis['Hazine/Tahvil'] = '▪️ ➖ (Yeni)'
emojis['Gelişen Piyasalar'] = '▪️ ➖ (Yeni)'
emojis['Dış Piyasalar'] = '▪️ ➖ (Yeni)'

db_path = "/Users/alimacpc/fon/mega_etf_database.json"
with open(db_path, "r", encoding="utf-8") as f:
    data = json.load(f).get("mega_universe", [])

results = {}
for item in data:
    kod = item.get("Kod", "N/A")
    ad = item.get("Ad", "N/A")
    cat, bench = classify_etf(ad)
    if cat not in results:
        results[cat] = {"bench": bench, "funds": []}
    results[cat]["funds"].append((kod, ad))

out_lines = macro_board
out_lines.append("======================================================================\n\n")

for cat in sorted(results.keys()):
    bench = results[cat]["bench"]
    funds = sorted(results[cat]["funds"], key=lambda x: x[0])
    
    macro_n = cat_to_macro.get(cat, 'S&P 500')
    emoji_str = emojis.get(macro_n, '▪️ ➖')
    
    out_lines.append(f"=== {emoji_str} | {cat} ({len(funds)} ETF) ===\n")
    out_lines.append(f"🎯 Kıyaslanacağı (Onu Geçmek Zorunda Olduğu) Ana Endeks: {bench}\n")
    out_lines.append("─────────────────────────────────────────────────────────\n")
    for kod, ad in funds:
        out_lines.append(f"▪️ {kod.ljust(5)} | {ad}\n")
    out_lines.append("\n")

with open(txt_path, "w", encoding="utf-8") as f:
    f.writelines(out_lines)

print("Archive rebuilt successfully with 24 categories!")
