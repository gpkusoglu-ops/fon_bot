import os
import glob
import json
import pandas as pd
import requests
from datetime import datetime

# Dosya Yolları
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FON_ROOT = os.path.dirname(SCRIPT_DIR) # /Users/alimacpc/fon
CONFIG_FILE = os.path.join(SCRIPT_DIR, "portfolio.json")

def load_config():
    if not os.path.exists(CONFIG_FILE):
        print("HATA: portfolio.json bulunamadı.")
        return None
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def get_latest_fintables_excel():
    pattern = os.path.join(FON_ROOT, "Fintables_Analiz_Raporu_*.xlsx")
    files = glob.glob(pattern)
    if not files: return None
    # Ada göre sırala (Tarihe göre) ve en yeniyi al
    return sorted(files)[-1]

def send_telegram(token, chat_id, message):
    if token == "YENI_BOT_TOKEN_BURAYA" or not chat_id:
        print("Telegram gönderilmedi: Bot Token veya Chat ID eksik.")
        print("MESAJ ÖNİZLEME:\n", message)
        return
    
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "Markdown"
    }
    requests.post(url, json=payload)

def analyze_portfolio():
    config = load_config()
    if not config: return
    
    excel_file = get_latest_fintables_excel()
    if not excel_file:
        print("Excel dosyası bulunamadı.")
        return
        
    date_str = os.path.basename(excel_file).replace("Fintables_Analiz_Raporu_", "").replace(".xlsx", "")
    
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Cüzdan Analizi Başlatıldı...")
    print(f"Veri Kaynağı: {os.path.basename(excel_file)}")
    
    df = pd.read_excel(excel_file)
    df.columns = df.columns.str.strip()
    
    msg = f"🔐 *KİŞİSEL CÜZDAN & STOP-LOSS EKRANI*\n"
    msg += f"🗓️ Veri Tarihi: {date_str}\n\n"
    
    toplam_maliyet_tl = 0
    toplam_guncel_tl = 0
    
    for item in config.get("portfolio", []):
        kod = item.get("kod")
        maliyet = float(item.get("maliyet", 0))
        lot = float(item.get("lot", 0))
        
        # Excel'den o fonu bul
        fund_row = df[df['Kod'] == kod]
        if fund_row.empty:
            msg += f"▪️ {kod}: (Sistemde Bulunamadı)\n"
            continue
            
        r = fund_row.iloc[0]
        # Fintables fiyati
        fiyat_str = str(r.get("fiyat", "0")).replace(',', '.')
        try:
            guncel_fiyat = float(fiyat_str)
        except:
            guncel_fiyat = 0.0
            
        if guncel_fiyat == 0.0 or maliyet == 0.0:
            msg += f"▪️ {kod}: Fiyat verisi eksik.\n"
            continue
            
        getiri_yuzde = ((guncel_fiyat - maliyet) / maliyet) * 100
        
        # PnL İkonları
        if getiri_yuzde > 15: p_icon = "🔥 (Harika)"
        elif getiri_yuzde > 5: p_icon = "🟢 (Kârda)"
        elif getiri_yuzde >= 0: p_icon = "🟡 (Başabaş)"
        elif getiri_yuzde > -5: p_icon = "🟠 (Zararda)"
        else: p_icon = "🔴 (Tehlike)"
        
        # Günlük getiri
        try:
            gunluk_getiri = float(r.get("getiri", 0)) * 100
        except:
            gunluk_getiri = 0.0
            
        msg += f"▪️ *{kod}* | Maliyet: {maliyet:.4f}₺ ➔ Güncel: {guncel_fiyat:.4f}₺\n"
        msg += f"   • Sonuç: %{getiri_yuzde:+.2f} {p_icon} | Günlük: %{gunluk_getiri:+.1f}\n"
        
        # Portföy TL Katsayısı
        if lot > 0:
            toplam_maliyet_tl += (maliyet * lot)
            toplam_guncel_tl += (guncel_fiyat * lot)
            tl_kaza_zarar = (guncel_fiyat - maliyet) * lot
            msg += f"   • Cüzdan: {tl_kaza_zarar:+.0f} TL\n"
            
        # Trailing Stop Veya Uyarı (Basit Versiyon)
        stop_siniri = config.get("stop_loss_pct", -5.0)
        if getiri_yuzde < stop_siniri:
            msg += f"   🚨 UYARI: Stop-Loss ({stop_siniri}%) sınırı ihlal edildi! Aksiyon düşünün.\n"
            
        msg += "\n"
        
    if toplam_maliyet_tl > 0:
        total_pnl = ((toplam_guncel_tl - toplam_maliyet_tl) / toplam_maliyet_tl) * 100
        total_tl = toplam_guncel_tl - toplam_maliyet_tl
        t_icon = "🟢" if total_pnl >= 0 else "🔴"
        msg += f"💼 *TOPLAM CÜZDAN DURUMU*\n"
        msg += f"Net Bakiye: {toplam_guncel_tl:,.0f} TL | Kâr/Zarar: %{total_pnl:+.1f} ({total_tl:+,.0f} TL) {t_icon}\n"

    send_telegram(config.get("bot_token"), config.get("chat_id"), msg)
    print("Analiz Tamamlandı.")

if __name__ == "__main__":
    analyze_portfolio()
