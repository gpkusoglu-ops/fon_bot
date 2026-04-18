import re

text = """
▪️ S&P 500 (1H:%-0.2 | 1G:%+0.8) 🟩 (🟥🟥): BEKLE 🟡
▪️ Nasdaq 100 (1H:%-0.6 | 1G:%+1.2) 🟩 (🟥🟥): BEKLE 🟡
▪️ Dow Jones (1H:%+0.3 | 1G:%+0.5) 🟩 (🟥🟥): BEKLE 🟡
▪️ Russell 2000 (1H:%-0.9 | 1G:%+0.6) 🟩 (🟥🟩): BEKLE 🟡
▪️ Teknoloji (1H:%-1.4 | 1G:%+1.5) 🟩 (🟥🟥): BEKLE 🟡
▪️ Yarı İletken (1H:%-1.8 | 1G:%+2.2) 🟩 (🟥🟩): BEKLE 🟡
▪️ Biyoteknoloji (1H:%+3.7 | 1G:%+0.6) 🟩 (🟩🟩): AL 🟢
▪️ Banka/Finans (1H:%+0.2 | 1G:%+0.1) 🟩 (🟥🟩): BEKLE 🟡
▪️ Sağlık (1H:%+1.0 | 1G:%+0.8) 🟩 (🟥🟥): BEKLE 🟡
▪️ Enerji (1H:%-2.6 | 1G:%-3.7) 🟥 (🟩🟩): BEKLE 🟡
▪️ Endüstri (1H:%-0.4 | 1G:%+1.7) 🟩 (🟥🟥): BEKLE 🟡
▪️ Gayrimenkul (1H:%+1.3 | 1G:%+0.4) 🟩 (🟥🟥): BEKLE 🟡
▪️ Tüketim (1H:%-0.8 | 1G:%+0.8) 🟩 (🟥🟥): BEKLE 🟡
▪️ Emtia (Geniş) (1H:%+1.8 | 1G:%-0.9) 🟥 (🟩🟩): BEKLE 🟡
▪️ Tarım (1H:%+0.5 | 1G:%-0.8) 🟥 (🟩🟩): BEKLE 🟡
▪️ Petrol (WTI) (1H:%+9.4 | 1G:%-2.5) 🟥 (🟩🟩): BEKLE 🟡
▪️ Petrol (Brent) (1H:%+3.2 | 1G:%-3.2) 🟥 (🟩🟩): BEKLE 🟡
▪️ Altın (1H:%+5.2 | 1G:%+1.7) 🟩 (🟥🟩): BEKLE 🟡
▪️ Gümüş (1H:%+4.5 | 1G:%0.0) 🟩 (🟥🟥): BEKLE 🟡
▪️ Kripto (Bitcoin) (1H:%-3.8 | 1G:%+0.6) 🟩 (🟥🟥): BEKLE 🟡
▪️ VIX Korku (1H:%+1.1 | 1G:%-2.3) 🟥 (🟩🟩): BEKLE 🟡
"""

emojis = {}
for line in text.strip().split('\n'):
    if ')' in line:
        parts = line.split(')')
        name_part = parts[0].split('(')[0].replace('▪️ ', '').strip()
        emoji_part = ')'.join(parts[1:]).strip()
        emojis[name_part] = emoji_part

cat_to_macro = {
    'Ham Petrol (WTI/Brent)': 'Petrol (WTI)',
    'Ağır Enerji / Doğalgaz': 'Enerji',
    'Fiziki Altın / Madencilik': 'Altın',
    'Fiziki Gümüş / Madencilik': 'Gümüş',
    'Kripto / Dijital Varlıklar': 'Kripto (Bitcoin)',
    'Yüksek Teknoloji (IT)': 'Teknoloji',
    'Yarı İletken Sektörü': 'Yarı İletken',
    'Biyoteknoloji Endüstrisi': 'Biyoteknoloji',
    'Sağlık Sektörü (Geniş)': 'Sağlık',
    'Banka ve Finans': 'Banka/Finans',
    'Gayrimenkul (GYO)': 'Gayrimenkul',
    'Tarım ve Gıda': 'Tarım',
    'Emtia Sepeti / Maden': 'Emtia (Geniş)',
    'Deniz Nakliyat / Lojistik': 'Endüstri',
    'Yüksek Temettü Endeksi': 'Dow Jones',
    'Tematik ABD Endeksi': 'S&P 500'
}

filepath = '/Users/alimacpc/fon/tum_fon_turleri.txt'
with open(filepath, 'r', encoding='utf-8') as f:
    lines = f.readlines()

out_lines = []
for line in lines:
    if line.startswith('=== '):
        cat_name = line.split('===')[1].split('(')[0].strip()
        macro_n = cat_to_macro.get(cat_name, 'S&P 500')
        emoji_str = emojis.get(macro_n, '')
        
        # Rewrite line with emoji at the front
        clean_title = line.replace('=== ', '').replace(' ===', '').strip()
        if emoji_str not in line:
            new_line = f"=== {emoji_str} | {clean_title} ===\n"
            out_lines.append(new_line)
        else:
            out_lines.append(line)
    else:
        out_lines.append(line)

with open(filepath, 'w', encoding='utf-8') as f:
    f.writelines(out_lines)
print("Emojiler başarıyla satır başlarına eklendi!")
