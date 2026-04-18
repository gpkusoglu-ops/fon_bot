import os
import logging
import requests
from flask import Flask, request, jsonify

app = Flask(__name__)

# Standart Telegram ayarlarınız (Mevcut telegram_bot'unuzdaki ID ve Token)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8245584928:AAHqnVZ0xqOqgiZcIJz5M2Sx_v-8Rcya6XE") 
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "-5238968230")

# Loglama ayarları
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
log = logging.getLogger(__name__)

def send_telegram_message(text):
    """Gelen sinyali Telegram grubunuza gönderir."""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML"
    }
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()
        log.info("Telegram mesajı başarıyla gönderildi.")
    except Exception as e:
        log.error(f"Telegram mesajı gönderilirken hata: {e}")

# Takip listendeki varlıkların hangi fonlara denk geldiğini belirten MAPPING sözlüğü
SYMBOL_MAP = {
    "XU100": {"name": "BIST 100", "funds": "Yerli Hisse Senedi Fonları (Örn: TCD, MAC, NNF)", "emoji": "🇹🇷"},
    "XU030": {"name": "BIST 30", "funds": "Yerli Hisse Senedi Fonları (Örn: TCD, MAC)", "emoji": "🇹🇷"},
    "XUTUM": {"name": "BIST TÜM", "funds": "Yerli Hisse Senedi Fonları (Küçük Şirketler/İkinci Ulusal)", "emoji": "🇹🇷"},
    "NDX": {"name": "Nasdaq 100", "funds": "Yabancı Teknoloji ve Hisse Fonları (Örn: AFA, YAY)", "emoji": "🇺🇸"},
    "SPX": {"name": "S&P 500", "funds": "Yabancı Çok Uluslu Şirket Fonları (Örn: AFS)", "emoji": "🇺🇸"},
    "XAUUSD": {"name": "Ons Altın", "funds": "Altın Fonları (Örn: KZL, TJA)", "emoji": "🥇"},
    "GOLD": {"name": "Ons Altın", "funds": "Altın Fonları", "emoji": "🥇"},
    "XAGUSD": {"name": "Ons Gümüş", "funds": "Gümüş Fonları (Örn: MJG, GTG)", "emoji": "🥈"},
    "SILVER": {"name": "Ons Gümüş", "funds": "Gümüş Fonları", "emoji": "🥈"},
    "UKOIL": {"name": "Brent Petrol", "funds": "Petrol ve Hammadde Fonları (Örn: AES, TGE)", "emoji": "🛢️"},
    "CRB": {"name": "Emtia Endeksi", "funds": "Geniş Emtia Sepeti Fonları", "emoji": "🌾"},
    "DXY": {"name": "Dolar Endeksi", "funds": "Yabancı Para Birimi ve Eurobond Fonları", "emoji": "💵"},
    "TURKEY5Y": {"name": "Türkiye 5Y CDS", "funds": "Eurobond Fonları (Risk düştüğünde cazip)", "emoji": "📉"}
}

@app.route('/webhook', methods=['POST'])
def tradingview_webhook():
    try:
        data = request.json
        if not data:
            return jsonify({"status": "error", "message": "JSON verisi bulunamadı"}), 400

        # Gelen veriyi ayrıştır. Önekleri (TVC:, BIST: vb.) temizle.
        raw_symbol = data.get("symbol", "BİLİNMİYOR")
        symbol = raw_symbol.split(":")[-1] if ":" in raw_symbol else raw_symbol
        
        # Eğer TradingView'den XU100.USD veya XU100USD gelirse bunu XU100 olarak normalize et
        clean_symbol = symbol.upper().replace(".USD", "").replace("USD", "")
        if clean_symbol in ["XU100", "XU030", "XUTUM"]:
            symbol = clean_symbol
            
        signal = data.get("signal", "BİLİNMİYOR").upper()
        timeframe = data.get("timeframe", "Bilinmiyor")
        
        # Fon eşleştirmesini bul
        asset_info = SYMBOL_MAP.get(symbol.upper(), {"name": symbol, "funds": "Özel Bir Fon Grubu Eşleşmedi. Para Piyasası Düşünülebilir.", "emoji": "📊"})
        
        signal_color = "🟢" if signal in ["AL", "LONG", "BUY"] else "🔴" if signal in ["SAT", "SHORT", "SELL"] else "⚪"
        action_text = "Ağırlık Artırılabilir (Trend Pozitif)" if signal in ["AL", "LONG", "BUY"] else "Risk Azaltılmalı / Bu Fonlardan Çıkıp Nakite (PPF) Geçilmeli"
        
        # Telegram Mesajını Oluştur
        msg = f"🚨 <b>MAKRO TREND SİNYALİ</b> 🚨\n\n"
        msg += f"{asset_info['emoji']} <b>Varlık:</b> {asset_info['name']} ({symbol})\n"
        msg += f"⏱ <b>Periyot:</b> {timeframe}\n"
        msg += f"🛡 <b>Sinyal:</b> {signal} {signal_color}\n\n"
        msg += f"🎯 <b>Tercih Edilmesi Gereken Fon Tipi:</b>\n<i>{asset_info['funds']}</i>\n\n"
        msg += f"💡 <b>Stratejik Aksiyon:</b> {action_text}"

        log.info(f"Sinyal Geldi: {symbol} -> {signal}")
        send_telegram_message(msg)
        
        # Sinyali macro_state.json dosyasına yaz (telegram_bot.py buradan okuyacak)
        try:
            import json
            from datetime import datetime
            state_file = os.path.join(os.path.dirname(__file__), "macro_state.json")
            state = {}
            if os.path.exists(state_file):
                with open(state_file, 'r', encoding='utf-8') as f:
                    try:
                        state = json.load(f)
                    except json.JSONDecodeError:
                        state = {}
            
            state[symbol] = {
                "signal": signal,
                "timeframe": timeframe,
                "timestamp": datetime.now().isoformat()
            }
            
            with open(state_file, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=4, ensure_ascii=False)
        except Exception as state_err:
            log.error(f"macro_state.json güncellenirken hata: {state_err}")
        
        return jsonify({"status": "success", "message": "İşlendi"}), 200
    except Exception as e:
        log.error(f"Webhook işlenirken hata oluştu: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

VARANT_BOT_TOKEN = os.getenv("VARANT_BOT_TOKEN", "8387064649:AAHXEUGXar_UiOQTBpt4HNc69RpsQutdE7w")
VARANT_CHAT_ID = os.getenv("VARANT_CHAT_ID", "-5046934200")

def send_viop_telegram_message(text):
    """Gelen VIOP sinyalini Varant/Hisse Telegram grubuna gönderir."""
    url = f"https://api.telegram.org/bot{VARANT_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": VARANT_CHAT_ID,
        "text": text,
        "parse_mode": "HTML"
    }
    try:
        requests.post(url, json=payload).raise_for_status()
        log.info("VIOP Telegram mesajı başarıyla gönderildi.")
    except Exception as e:
        log.error(f"VIOP Telegram mesajı gönderilirken hata: {e}")

@app.route('/viop_webhook', methods=['POST'])
def viop_tradingview_webhook():
    try:
        data = request.json
        if not data:
            return jsonify({"status": "error", "message": "JSON bulunamadı"}), 400

        symbol = data.get("symbol", "BIST:XU0301!")
        signal = data.get("signal", "BILINMIYOR").upper()
        timeframe = data.get("timeframe", "15m")
        price = data.get("price", "Bilinmiyor")
        
        signal_icon = "🟢" if "BUY" in signal or "AL" in signal else "🔴" if "SELL" in signal or "SAT" in signal else "⚪"
        action_text = "YUKARI (LONG) İvme" if "BUY" in signal or "AL" in signal else "AŞAĞI (SHORT) Baskı"
        
        from datetime import datetime
        now_str = datetime.now().strftime("%d.%m.%Y - %H:%M:%S")

        msg = (
            "🚨 <b>VIOP ÖNCÜ RADAR (KURUMSAL AKIŞ)</b>\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🇹🇷 <b>Kontrat:</b> {symbol} (Yakın Vade)\n"
            f"⏱ <b>Periyot / Zaman:</b> {timeframe} | {now_str}\n"
            f"💲 <b>Mevcut Fiyat:</b> {price}\n\n"
            f"🛡 <b>Algılanan Sinyal:</b> {signal} {signal_icon}\n"
            f"🎯 <b>Spot Açılış Öncesi Beklenti:</b> {action_text}\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "<i>Not: Bu sinyal Night/Morning seanslarındaki hacimli ivmeyi tespit ederek spot BIST30 açılışı öncesi erken uyarı üretir.</i>"
        )

        log.info(f"VIOP Sinyali Geldi: {symbol} -> {signal} at {price}")
        send_viop_telegram_message(msg)
        return jsonify({"status": "success", "message": "VIOP islendi"}), 200
        
    except Exception as e:
        log.error(f"VIOP Webhook hatası: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    log.info("Makro Webhook (Alarm) Dinleyicisi 5001 portunda başlatılıyor...")
    # Sadece TradingView alarmlarını bekleyecek şekilde çalışmaya başlar
    app.run(host='0.0.0.0', port=5001)
