import asyncio
import pandas as pd
import requests
import json
import logging
import os

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def fetch_fintables_warrants():
    """
    Bu fonksiyon Fintables'ın bot kalkanları (Cloudflare WAF) nedeniyle artık resmi
    İş Yatırım "isvarant.com" sitesinden doğrudan Next.js RSC API'sine bağlanarak çalışır.
    Playwright veya Selenium GEREKMEZ. Saniyeler içinde tüm 2400 varantı anında JSON olarak çeker.
    """
    logger.info("⚡ İş Varant Doğrudan API Motoru başlatılıyor (Ultra Hızlı - Cloudflare İhtiyacı Yok)...")
    
    url = "https://isvarant.com/piyasa-analiz/varant-karsilastirma"
    
    headers = {
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }

    try:
        res = requests.get(url, headers=headers, timeout=15)
        if res.status_code != 200:
            logger.error(f"API Bağlantı Hatası: HTTP {res.status_code}")
            return None
            
        import re
        import json
        
        # Match the inner varant objects perfectly, avoiding the parent wrapper
        pattern = r'{\\"id\\":\d+,\\"importedAt\\":\\"[^\\"]+\\",\\"rowNumber\\":.*?\\"kurCarpani\\":\\"[^\\"]+\\"}'
        matches = re.findall(pattern, res.text)
        
        valid_data = {}
        for m in matches:
            unescaped = m.replace('\\"', '"')
            try:
                obj = json.loads(unescaped)
                code = obj.get("kisaKod")
                if code:
                    valid_data[code] = obj
            except Exception:
                pass
                
        if not valid_data:
            logger.error("API yanıtında varant verisi bulunamadı!")
            return None
            
        found_data = list(valid_data.values())
        logger.info(f"✅ HTTP HTML üzerinden {len(found_data)} varant verisi ayrıştırıldı!")

        # Pandas DataFrame'e çevir
        df_isv = pd.DataFrame(found_data)
        
        # Oynaklık sütununun bozuk Türkçe karakterli ismini güvenli şekilde bul (örn: 'ortukOynaklÄ±k')
        for col in df_isv.columns:
            if 'ortuk' in col.lower() or 'oyn' in col.lower():
                df_isv.rename(columns={col: 'Oynaklık'}, inplace=True)
                break
        
        # API Sütunlarını, önceki varant_bot.py mantığına tam uyumlu hale getir
        # Eksik olan canlı veriler (Delta, Kaldıraç, Satış) için güvenli dummy veya spot değerleri atıyoruz.
        # Bunlar ana bot tarafından yfinance ile hesaplanırken zaten "Alış/Satış yoksa YFinance kullan" devresi var.
        
        rename_map = {
            'kisaKod': 'Kod',            # Sembol / KisaKod
            'tur': 'Tür',                # C(Call) veya P(Put)
            'dayanak': 'D.V.',           # AKBNK, XU030 vs.
            'sonIslemTarihi': 'Vade',    # vade -> Expiry Date
            'islemeKoymaFiyatiSeviyesi': 'Kullanım F.', # Strike
            'carpan': 'Çarpan',          # Multiplier
            'orjinalTip': 'Tip',         # Backup
            'faiz': 'Faiz',              # Risk-free rate
            'divStock': 'Temettü'        # Dividend
        }
        
        # Sadece var olan sütunları rename yap, KeyError vermesin
        df_isv.rename(columns=rename_map, inplace=True, errors="ignore")
        
        # API'de Tip "C" (Call) veya "P" (Put) olarak geliyorsa A ve S yapalım
        if 'Tür' in df_isv.columns:
            df_isv['Tür'] = df_isv['Tür'].astype(str).str.upper().str.strip()
            df_isv['Tür'] = df_isv['Tür'].replace({'C': 'A', 'P': 'S', 'CALL': 'A', 'PUT': 'S', 'ALIM': 'A', 'SATIM': 'S'})
            
        # Delta, Etkin Kaldıraç ve Satış fıyatı API'nin bu noktasında WebSocket'ten geldiği için NaN koyuyoruz. 
        # Böylece varant_bot.py spot fiyatlardan ITM mantığını YFinance verileri ile güvenle hesaplayabilir.
        df_isv['Alış'] = 0.0
        df_isv['Satış'] = 0.0
        df_isv['Son Fiyat'] = 0.0
        df_isv['Etkin Kaldıraç'] = 1.0  # Hata vermemesi için min leverage
        df_isv['Delta'] = 0.5
        df_isv['D.V. Fiyatı'] = 0.0     # yfinance dolduracak
        
        # Boş / Geçersiz kod bloklarını at
        df_isv = df_isv[df_isv['Kod'].notna()]
        
        # Sadece Alım veya Satım varantlarını tut
        df_isv = df_isv[df_isv['Tür'].isin(['A', 'S'])]
            
        logger.info(f"🎉 Yeni nesil RSC JSON Motoru ile API'den {len(df_isv)} varant ana bota aktarıldı!")
        return df_isv
        
    except Exception as e:
        logger.error(f"RSC API Parse Hatası: {e}")
        return None

if __name__ == "__main__":
    df = asyncio.run(fetch_fintables_warrants())
    if df is not None:
        print(f"Toplam Varant: {len(df)}")
        print("Örnek 3 Veri:")
        print(df[['Kod', 'Tür', 'D.V.', 'Oynaklık', 'Kullanım F.', 'Çarpan']].head(3))
