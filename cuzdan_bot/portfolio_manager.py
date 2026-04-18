import os
import glob
import json
import pandas as pd
import requests
from datetime import datetime

# Yollar
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FON_ROOT = os.path.dirname(SCRIPT_DIR) # /Users/alimacpc/fon
CONFIG_FILE = os.path.join(SCRIPT_DIR, "allocation.json")
MACRO_FILE = os.path.join(FON_ROOT, "macro_state.json")

# Strateji
TARGET_ALLOCATION = {
    "PHE": {"macro": "XU100.IS", "max_w": 0.40, "name": "BİST30 (PHE)"},
    "AES": {"macro": "BZ=F", "max_w": 0.30, "name": "Petrol (AES)"},
    "KAS": {"macro": "GC=F", "max_w": 0.30, "name": "Altın (KAS)"}
}
CASH_FUND = "BGP" # Risksiz Para Piyasası

def get_latest_excel():
    files = glob.glob(os.path.join(FON_ROOT, "Fintables_*.xlsx"))
    return sorted(files)[-1] if files else None

def send_telegram(token, chat_id, message):
    if token == "YENI_BOT_TOKEN_BURAYA" or not chat_id:
        print("Telegram gönderilmedi: Bot Token veya Chat ID eksik.")
        print(message)
        return
    requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"})

def load_json(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def r_fiyat(df, kod):
    try:
        fiyat_str = str(df[df['Kod'] == kod].iloc[0].get("fiyat", "0")).replace(',', '.')
        return float(fiyat_str)
    except:
        return 0.0

def r_zskor(df, kod):
    try:
        return float(str(df[df['Kod'] == kod].iloc[0].get("zskor_1ay", "0")).replace(',', '.'))
    except:
        return 0.0

def run_manager():
    config = load_json(CONFIG_FILE)
    macro_state = load_json(MACRO_FILE)
    if not config or not macro_state: return

    excel_file = get_latest_excel()
    if not excel_file: return
    df = pd.read_excel(excel_file)
    df.columns = df.columns.str.strip()

    print(f"[{datetime.now()}] Model Portföy Yöneticisi Başlıyor...")

    # Güncel fiyatları al
    prices = {kod: r_fiyat(df, kod) for kod in TARGET_ALLOCATION.keys()}
    prices[CASH_FUND] = r_fiyat(df, CASH_FUND)
    if prices[CASH_FUND] == 0: prices[CASH_FUND] = 1.0 # Fallback for cash

    # 1. Mevcut Kasayı (Mark-to-Market) Hesapla
    mevcut_kasa_tl = 0
    yatirimlar = config.get("yatirimlar", {})
    
    for kod, veriler in yatirimlar.items():
        lot = veriler.get("lot", 0)
        fiyat = prices.get(kod, veriler.get("son_fiyat", 0))
        mevcut_kasa_tl += (lot * fiyat)

    msg = f"💼 *OTONOM MODEL PORTFÖY YÖNETİCİSİ*\n"
    msg += f"🗓️ Tarih: {datetime.now().strftime('%Y-%m-%d')} | Bakiye: {mevcut_kasa_tl:,.0f} TL\n\n"

    # 2. Makro Verileri ve Ham Dataları Topla (Sentez)
    raw_metrics_msg = "Aday Fonlar:\n"
    
    # Canlı VIX
    vix_val = 15.0
    try:
        import yfinance as yf
        vix_ticker = yf.Ticker("^VIX")
        live_vix = vix_ticker.history(period="1d")["Close"].iloc[-1]
        if pd.notna(live_vix): 
            vix_val = float(live_vix)
            print(f"🌍 Canlı VIX Korku Endeksi Çekildi: {vix_val:.2f}")
    except Exception as e:
        print(f"⚠️ Canlı VIX çekilemedi, varsayılan (15) kullanılıyor: {e}")

    for kod, strateji in TARGET_ALLOCATION.items():
        m_sinyal = macro_state.get(strateji["macro"], {}).get("sinyal", "SAT").upper()
        z_skor = r_zskor(df, kod)
        
        df_b = df[df['Kod'] == kod]
        if df_b.empty:
            raw_metrics_msg += f"- {kod}: Veri yok (Fintables boş).\n"
        else:
            row = df_b.iloc[0]
            acc_str = str(row.get("momentum_acceleration_score", "0")).replace(',', '.')
            sharpe_str = str(row.get("sharpe_orani", "0.5")).replace(',', '.')
            raw_metrics_msg += f"- {kod} ({strateji['name']}): Z-Skor={z_skor:.2f}, Momentum Puanı={acc_str}, Sharpe={sharpe_str}, Makro Durum={m_sinyal}\n"

    raw_metrics_msg += f"- BGP (Nakit): Risksiz para piyasası fonu (Kasa).\n"
            
    # 3. LLM'e Karar Mektubu Gönder (Gemini Decision Engine)
    api_key = config.get("GEMINI_API_KEY", "")
    if not api_key or api_key == "YENI_API_KEY_BURAYA":
        print("Gemini API Anahtarı eksik. İşlem iptal ediliyor. Lütfen allocation.json içine anahtarı girin.")
        return

    import google.generativeai as genai
    import re
    
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.5-flash") # Lightning-fast decision engine
        
        prompt = f"""
Sen Wall Street seviyesinde Baş Yatırım Sorumlusuna (CIO) eşdeğer, üst düzey bir Yapay Zeka Portföy Yöneticisisin. 
Görevin sadece veri okumak değil, risk-getiri optimizasyonunu merkeze alarak **BİZZAT KARAR VERMEK** ve aksiyon almaktır.

Sana saniyeler önce "Fintables" ve "Heikin Ashi Motoru" tarafından piyasadan canlı olarak çekilen güncel makro rüzgarları ve aday fonların (PHE, AES, KAS, BGP) kantitatif metriklerini sunuyorum. Bu verilere dayanarak, mevcut paramızı bu 4 fon arasında hangi yüzdelik ağırlıklarla (0.0 ile 1.0 arası) dağıtacağımızı optimize edeceksin. Toplam ağırlık tam 1.0 (%100) olmak zorundadır.

**CANLI PİYASA METRİKLERİ:**
🌍 **Global Risk (VIX Korku Endeksi):** {vix_val:.1f}
 *(Rehber: 15 altı = Risk İştahı Yüksek, 20-25 = Belirsizlik Artıyor, 30 üstü = Piyasa Paniği/Nakit Kraldır)*

📊 **Fon Z-Skor ve Makro Trend Durumları:**
{raw_metrics_msg}

**Otoriter Otonom Karar Kuralların:**
1. **Sermaye Koruma (VIX & Makro SAT):** VIX 25'in üzerindeyse VEYA BİST/Petrol gibi riskli fonların Heikin Ashi trendi 'SAT' veya 'ZAYIF' konumundaysa acımasız ol. Bu fonların ağırlığını direkt SIFIRLA (0.0) veya devasa oranda düşür. Boşa çıkan parayı anında BGP (Para Piyasası - Risksiz Liman) fonuna park et.
2. **Kâr Realizasyonu (Z-Skor Şişkinliği):** Bir fonun Z-Skoru +2.5'in üzerindeyse, fon ralli yapmış ve "Aşırı Isınmış" demektir. Z-Skoru şişmiş fonlarda kârı realize et, ağırlığı tırpanla. 
3. **Agresif Fırsat (Makro AL + Ucuzluk):** Makro konjonktürü 'AL' veren ve Fintables momentum puanı yüksek (ancak Z-Skoru henüz 2.0'ı aşmamış) fonlara ağırlık ver. Ancak çeşitlendirme kuralı gereği, aşırı fırsat görsen bile tek bir riskli fona tüm kasanın %60'ından fazlasını bağlama.

**ÇIKTI FORMATIN (Çok Önemli):**
Yanıtın kesinlikle İKİ kısımdan oluşmalıdır:
1. **CIO Yönetici Özeti (Telegram için):** Yatırımcıya hitaben yazılmış, piyasa verilerini nasıl sentezlediğini ve ağırlıkları neye göre değiştirdiğini (veya neden sabit tuttuğunu) açıklayan *çok klas, özgüvenli ve kısa* bir asansör konuşması. (Örn: "VIX 28 seviyesinde panik sinyali verdiği için hisse ağırlıklarımızı sıfırlayarak güvenli liman BGP'ye geçiş yaptık.") Tablo veya gereksiz liste kullanma, düz ve akıcı paragraflar kullan.
2. **Sistem JSON Bloğu:** Raporun EN SONUNDA, bilgisayarın okuması için aşağıdaki formatta SADECE BİR JSON BLOĞU ekle. JSON bloğu dışında hiçbir sembol veya kod bloğu kullanma:
```json
{{
    "PHE": 0.0,
    "AES": 0.40,
    "KAS": 0.20,
    "BGP": 0.40
}}
```
"""
        response = model.generate_content(prompt)
        ai_response_text = response.text
        
        # Parse JSON
        json_match = re.search(r"```json\s*(.*?)\s*```", ai_response_text, re.DOTALL)
        if not json_match:
            print("LLM geçerli bir JSON formatı döndürmedi. Güvenlik sebebiyle işlem iptal edildi.")
            print(ai_response_text)
            return
            
        target_weights = json.loads(json_match.group(1))
        
        # Temiz Rapor Metni
        final_msg = ai_response_text.replace(json_match.group(0), "").strip()
        final_msg = f"{msg}\n" + final_msg + "\n\n_(Tam Otonom Yapay Zeka Kararı)_"
        
    except Exception as e:
        print(f"LLM Karar Motoru Hatası: {e}")
        return

    # 4. Alış-Satış Emirlerini Hesapla (Rebalance)
    new_yatirimlar = {}
    islemler_msg = ""
    
    # Gelen ağırlıkları güvene al
    for kod in ["PHE", "AES", "KAS", "BGP"]:
        if kod not in target_weights: target_weights[kod] = 0.0
    
    for kod, h_w in target_weights.items():
        hedef_tl = mevcut_kasa_tl * h_w
        guncel_fियत = prices.get(kod, 0)
        if guncel_fियत == 0: continue
            
        hedef_lot = hedef_tl / guncel_fियत
        mevcut_lot = yatirimlar.get(kod, {}).get("lot", 0)
        maliyet = yatirimlar.get(kod, {}).get("ortalama_maliyet", guncel_fियत)
        
        lot_farki = hedef_lot - mevcut_lot
        tl_farki = lot_farki * guncel_fियत

        if abs(tl_farki) > 500: # 500 TL altı değişimleri yoksay
            islem_tipi = "📥 ALIM" if lot_farki > 0 else "📤 SATIŞ"
            islemler_msg += f"   • {kod}: {abs(tl_farki):,.0f} TL {islem_tipi} | Hedef Dağılım: %{h_w*100:.0f}\n"
            
            # Maliyet hesapla
            if lot_farki > 0:
                yeni_maliyet = ((mevcut_lot * maliyet) + (lot_farki * guncel_fियत)) / hedef_lot
            else:
                yeni_maliyet = maliyet # Satışta maliyet değişmez
        else:
            yeni_maliyet = maliyet
            hedef_lot = mevcut_lot # ufak küsuratları elleme
            
        if hedef_lot > 0.01:
            new_yatirimlar[kod] = {"lot": hedef_lot, "ortalama_maliyet": yeni_maliyet, "son_fiyat": guncel_fियत}

    # (Kullanıcı Talebi: Sadece CIO Özeti, işlemler kısmı mesajdan çıkarıldı)
    # if islemler_msg:
    #     final_msg += f"\n\n**🤖 TAVSİYE EDİLEN İŞLEMLER (PYTHON İCRASI):**\n{islemler_msg}"

            
    # Bakiye kaydet
    config["yatirimlar"] = new_yatirimlar
    config["mevcut_kasa_tl"] = mevcut_kasa_tl
    config.setdefault("bakiye_gecmisi", []).append({
        "tarih": datetime.now().strftime('%Y-%m-%d'),
        "toplam_kasa": mevcut_kasa_tl
    })

    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4, ensure_ascii=False)

    print("\n\n" + "="*50)
    print("🤖 LLM YÖNETİCİSİ ÇIKTISI:")
    print("="*50)
    print(final_msg)
    print("="*50 + "\n\n")

    send_telegram(config.get("bot_token"), config.get("chat_id"), final_msg)
    print("Otonom Yönetici (LLM Modeli) Başarıyla Çalıştı.")

if __name__ == "__main__":
    run_manager()
