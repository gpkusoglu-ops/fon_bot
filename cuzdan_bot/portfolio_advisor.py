import os
import json
import glob
import pandas as pd
import requests
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FON_ROOT = os.path.dirname(SCRIPT_DIR)
MACRO_FILE = os.path.join(FON_ROOT, "macro_state.json")
ALLOCATION_FILE = os.path.join(SCRIPT_DIR, "allocation.json")

def load_json(path):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def r_val(df, kod, col, default=0.0):
    try:
        val = str(df[df['Kod'] == kod].iloc[0].get(col, default)).replace(',', '.')
        return float(val)
    except:
        return float(default)

def r_bool(df, kod, col):
    try:
        val = df[df['Kod'] == kod].iloc[0].get(col, False)
        return bool(val)
    except:
        return False

def calculate_kelly_weight(df, kod, vix_val=15.0, ha_multiplier=1.0):
    """Bist Fon Analiz Botu'nun kullandığı Kelly Kriteri Matematiği (Dinamik Ağırlık)"""
    if df is None or df.empty or kod not in df['Kod'].values:
        return 0.1 # Minimum fallback
        
    acc_score = r_val(df, kod, "momentum_acceleration_score", 0.0)
    p_base = 0.5 + (0.1 * acc_score)
    
    fear_mult = 1.0
    if vix_val < 15: fear_mult = 1.05
    elif vix_val > 35: fear_mult = 0.8
    elif vix_val > 25: fear_mult = 0.9
    
    p = p_base * fear_mult
    b = r_val(df, kod, "sharpe_orani", 0.5)
    if b <= 0.1: b = 0.1
    
    w_kelly = ((p * (b + 1) - 1) / b) * ha_multiplier
    
    # Penalties
    if r_bool(df, kod, "likidite_dusuk"):
        w_kelly *= 0.5
        if w_kelly > 0.15: w_kelly = 0.15
        
    z_val = r_val(df, kod, "zskor_1ay", 0.0)
    if z_val > 3.0: w_kelly *= 0.5
    elif z_val > 2.5: w_kelly *= 0.8
    
    if w_kelly < 0.1: w_kelly = 0.1
    return w_kelly

def generate_dynamic_allocation():
    macro = load_json(MACRO_FILE)
    alloc = load_json(ALLOCATION_FILE)
    
    excel_files = glob.glob(os.path.join(FON_ROOT, "Fintables_*.xlsx"))
    excel_file = sorted(excel_files)[-1] if excel_files else None
    
    df = None
    if excel_file:
        df = pd.read_excel(excel_file)
        df.columns = df.columns.str.strip()
        
    bist_signal = macro.get("XU100.IS", {}).get("sinyal", "SAT").upper()
    oil_signal = macro.get("BZ=F", {}).get("sinyal", "SAT").upper()
    gold_signal = macro.get("GC=F", {}).get("sinyal", "SAT").upper()
    
    # 1. Aday Fonları Belirle (Varlık Sınıfları + Bağımsız Fırsat Fonu)
    aday_fonlar = []
    
    # BİST Temsilcisi (PHE veya en iyi HISSE fonu)
    if "AL" in bist_signal or "NÖTR" in bist_signal or "BEKLE" in bist_signal:
        mult = 2.5 if "AL" in bist_signal else 1.0
        desc_suffix = " (2.5x Çarpan)" if "AL" in bist_signal else ""
        aday_fonlar.append({"kod": "PHE", "type": "Hisse", "desc": f"BİST Makro ({bist_signal}){desc_suffix}", "ha_mult": mult})
    else:
        # BIST SAT ise global risk iştahına (Nasdaq) yönel
        aday_fonlar.append({"kod": "PBR", "type": "Yabancı Hisse", "desc": "BİST SAT -> Nasdaq Momentum Göstergesi", "ha_mult": 1.0})
        
        # [YENİ]: BIST SAT olsa bile Endeksten Pozitif Ayrışan (Dirençli) Yerli Fon Var Mı?
        ayrisan_kodu = None
        if df is not None:
            try:
                # Sadece Yerli Hisse Şemsiyesi
                df_ayr = df[df["Şemsiye"].str.contains(r"Hisse", na=False, case=False, regex=True)]
                df_ayr = df_ayr[~df_ayr["Şemsiye"].str.contains(r"Yabancı", na=False, case=False, regex=True)]
                df_ayr = df_ayr[pd.to_numeric(df_ayr["zskor_1ay"], errors='coerce') < 2.5] # Aşırı şişkin olmasın
                
                # İvmesi (rank_score) pozitif (sıfırdan büyük) ve Sharpe'ı 1.0'dan büyük olanları bul (Gerçekten kazandıranlar)
                df_ayr["rank_score_w1_m1"] = pd.to_numeric(df_ayr["rank_score_w1_m1"], errors='coerce')
                valid_ayr = df_ayr[df_ayr["rank_score_w1_m1"] > 0].sort_values("rank_score_w1_m1")
                
                if not valid_ayr.empty:
                    en_iyi = valid_ayr.iloc[0]
                    sharpe = pd.to_numeric(en_iyi.get("sharpe_orani", 0), errors='coerce')
                    if sharpe > 1.0: # Endeks çökerken bile risk/getiri oranı mükemmel
                        ayrisan_kodu = en_iyi["Kod"]
            except: pass
            
        if ayrisan_kodu:
            aday_fonlar.append({"kod": ayrisan_kodu, "type": "Ayrışan Yerli", "desc": "BİST Çökerken Pozitif Ayrışan Zırhlı Fon", "ha_mult": 1.0})
        
    # Petrol Temsilcisi
    if "AL" in oil_signal:
        aday_fonlar.append({"kod": "AES", "type": "Emtia", "desc": f"Petrol Rallisi ({oil_signal}) (10.0x Çarpan)", "ha_mult": 10.0})
        
    # Altın Temsilcisi (Daha Volatil)
    if "AL" in gold_signal:
        aday_fonlar.append({"kod": "KAS", "type": "K.Maden", "desc": f"Altın Trendi ({gold_signal}) (10.0x Çarpan)", "ha_mult": 10.0})
        
    # Fırsat Fonu (Minimum Savunma - Maksimum Getiri Odaklı Agresif Fon)
    # df_all içerisindeki BIST Hisse / Değişken olup momentumu en tavan yapan fon (Örn: TLY)
    firsat_kodu = "TLY" # Temsili Momentum
    if df is not None:
        try:
            # Puanı en iyi olan ama defansif olmayan fırsat fonu
            df_f = df[df["Şemsiye"].str.contains(r"Hisse|Değişken|Serbest", na=False, case=False, regex=True)]
            df_f = df_f[pd.to_numeric(df_f["zskor_1ay"], errors='coerce') < 3.0]
            if not df_f.empty:
                df_f["rank_score_w1_m1"] = pd.to_numeric(df_f["rank_score_w1_m1"], errors='coerce')
                valid_f = df_f[df_f["rank_score_w1_m1"] > 0].sort_values("rank_score_w1_m1")
                for _, row in valid_f.iterrows():
                     k = row["Kod"]
                     if k != "PBR" and k != "PHE" and (ayrisan_kodu is None or k != ayrisan_kodu):
                         firsat_kodu = k
                         break
        except: pass
        
    if firsat_kodu:
        aday_fonlar.append({"kod": firsat_kodu, "type": "Maksimum Fırsat", "desc": "Agresif Momentum Lideri", "ha_mult": 1.0})
    
    # 2. Kelly Ağırlıklarını Hesapla (Tek Havuz - 2.0x Çarpanlı)
    raw_weights = {}
    for fon in aday_fonlar:
        w = calculate_kelly_weight(df, fon["kod"], ha_multiplier=fon.get("ha_mult", 1.0))
        raw_weights[fon["kod"]] = {"w": w, "data": fon}
        
    # 3. Yüzdelikleri Normalize Et (100%'e Tamamla)
    total_kelly = sum(f["w"] for f in raw_weights.values())
    
    final_allocation = {}
    for kod, v in raw_weights.items():
        pct = (v["w"] / total_kelly) * 100.0 if total_kelly > 0 else 0
        final_allocation[kod] = {"pct": pct, "data": v["data"], "kelly": v["w"]}
        
    # (Nakit Tamponu Mantığı Komple İptal Edildi - Kullanıcı Yalnızca Maksimum Getiri İstiyor)
    
    # Text Generate
    msg = f"💼 *OTONOM PORTFÖY DANIŞMANI (Heikin Ashi Sentez Çarpanı)* 🧮\n"
    msg += f"🗓️ {datetime.now().strftime('%d.%m.%Y')} Piyasalar Baz Alınarak Dağıtıldı.\n\n"
    
    msg += "📊 **Yapay Zeka Mantık Özeti (Agresif Sentez):**\n"
    msg += f"• **Piyasa Trendi:** BİST {bist_signal}, Petrol {oil_signal}, Altın {gold_signal}.\n"
    msg += f"• **Heikin Ashi Güven Çarpanı (Model 1):** Sistem tek bir dinamik Kelly havuzunda çalıştırıldı. Ancak öncü Heikin Ashi botumuzun 'AL' verdiği varlıklar (Sinyal Gücü) matematikte **2.5x Getiri Çarpanı** ile ödüllendirilerek Excel fonlarına karşı büyük bir avantaj sağladı.\n"
    msg += f"• **Zeki Ayrışma Algoritması:** BİST makro bazda SAT veriyor olsa bile endekse boyun eğmeyen dirençli fonlar korunarak momentum sepetine eklendi. (Nakit kullanılmadı).\n\n"
    
    msg += f"🎯 *GÜNCEL MODEL PORTFÖY DAĞILIMI:*\n"
    
    # Sort by PCT descending
    sorted_alloc = sorted(final_allocation.items(), key=lambda x: x[1]["pct"], reverse=True)
    
    for kod, dt in sorted_alloc:
        pct = dt["pct"]
        if pct < 1.0: continue
        desc = dt["data"]["desc"]
        z_val = r_val(df, kod, "zskor_1ay", 0.0) if kod != "BGP" else 0.0
        z_txt = f" (Z:{z_val:.1f})" if z_val > 0 else ""
        msg += f"▪️ **{kod}** | %{pct:.1f} | 📎 {desc}{z_txt}\n"

    # Send
    token = alloc.get("bot_token", "YENI_BOT_TOKEN_BURAYA")
    chat_id = alloc.get("chat_id", "")
    
    if token == "YENI_BOT_TOKEN_BURAYA" or not chat_id:
        print("----- TELEGRAM MESAJ ÖNİZLEME (Token Yok) -----")
        print(msg)
    else:
        req = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat_id, "text": msg, "parse_mode": "Markdown"})
        print("Telegram Modülü:", req.status_code)

if __name__ == "__main__":
    generate_dynamic_allocation()
