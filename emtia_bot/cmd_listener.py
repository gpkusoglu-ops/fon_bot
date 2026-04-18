import os
import time
import requests
import threading
import datetime
from commodity_trader import run_bot, load_config
from alarm_tracker import send_durum_report

# Global ayar (bellek içi)
global_auto_alarm_enabled = True
global_optimization_active = False

def minute_15_scheduler(config):
    global global_auto_alarm_enabled
    print("⏰ 15 Dakikalık otomatik tarayıcı (Hunter) aktif.")
    while True:
        now = datetime.datetime.now()
        
        minutes = now.minute
        # 0, 15, 30, 45 dakikalara yuvarla
        next_minute = ((minutes // 15) + 1) * 15
        
        if next_minute >= 60:
            next_timer = (now + datetime.timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        else:
            next_timer = now.replace(minute=next_minute, second=0, microsecond=0)
            
        sleep_seconds = (next_timer - now).total_seconds()
        
        time.sleep(sleep_seconds)
        
        is_daily_candle_close = (next_timer.hour == 8) and (next_timer.minute == 0)
        
        if is_daily_candle_close:
            print(f"🔬 Günlük Mum Kapanışı ({next_timer.strftime('%H:%M')})! Otomatik GÜNLÜK DERİN ANALİZ başlatılıyor...")
            token = config.get('telegram_token')
            chat_id = config.get('telegram_chat_id')
            
            try:
                import requests
                msg = "🛑 *Günlük Mum Kapandı.*\n🔬 *Otomatik Günlük Derin Optimizasyon Başlatılıyor...*\n\nSistem tüm olasılıkları yeniden test ediyor. Lütfen bekleyin... ⏳"
                msg_id = None
                if token and chat_id:
                    res_msg = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
                        "chat_id": chat_id, "text": msg, "parse_mode": "Markdown"
                    }, timeout=5).json()
                    msg_id = res_msg.get("result", {}).get("message_id")
                
                # Sesi açık şekilde tam Derin Analiz çalıştır
                run_bot(target_chat_id=str(chat_id) if chat_id else None, edit_msg_id=msg_id, force_optimize=True, silent_mode=False)
                
                # Progress bar'ı sil
                if token and chat_id and msg_id:
                    requests.post(f"https://api.telegram.org/bot{token}/deleteMessage", json={"chat_id": chat_id, "message_id": msg_id})
                    
            except Exception as e:
                print(f"4H Derin Analiz tetiklemede hata: {e}")
        else:
            # SADECE 4 SAATLIK DERİN ANALİZİ YAPSIN, 15DK SIK TARAMA ALARM_TRACKER.PY'A DEVREDILDI
            pass

def main():
    try:
        config = load_config()
    except Exception as e:
        print(f"Konfigürasyon okunamadı: {e}")
        return
        
    token = config.get('telegram_token')
    if not token or token == "YOUR_TELEGRAM_BOT_TOKEN":
        print("Geçerli bir Telegram Token bulunamadı. Lütfen emtia_config.json dosyasını kontrol edin.")
        return
        
    print("📡 Emtia Dinleyicisi (Listener) başlatıldı. Telegram'dan komut bekleniyor...")
    
    # Arka planda 15 dakikada bir çalışacak sessiz avcıyı başlat
    t = threading.Thread(target=minute_15_scheduler, args=(config,), daemon=True)
    t.start()
    
    offset = 0
    while True:
        try:
            # Long polling (Telegram sunucusu yeni mesaj gelene kadar 30 saniye bekler)
            url = f"https://api.telegram.org/bot{token}/getUpdates?timeout=30&offset={offset}"
            res = requests.get(url, timeout=35).json()
            
            if res.get('ok') and 'result' in res:
                for update in res['result']:
                    offset = update['update_id'] + 1
                    
                    if 'message' in update and 'text' in update['message']:
                        text = update['message']['text'].lower().strip()
                        chat_id = update['message']['chat']['id']
                        
                        print(f"📥 [DEBUG] Telegram'dan Gelen Ham Mesaj: '{text}' | Chat: {chat_id}")
                        
                        global global_auto_alarm_enabled
                        
                        if text == "🔔 15dk alarmı aç":
                            global_auto_alarm_enabled = True
                            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
                                "chat_id": chat_id, "text": "✅ Sessiz 15 Dakikalık Otomatik Alarm AÇILDI. Sadece yeni fırsat olursa yazacağım."
                            })
                            continue
                            
                        elif text == "🔕 15dk alarmı kapat":
                            global_auto_alarm_enabled = False
                            requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
                                "chat_id": chat_id, "text": "❌ Sessiz 15 Dakikalık Otomatik Alarm KAPATILDI. Arka planda tarama durduruldu."
                            })
                            continue
                            
                        elif text == "⚡ hızlı rapor":
                            msg = "⚡ *Anlık Veriler Çekiliyor...*\n\nSistem önbellekteki şampiyon parametreleri piyasaya uyguluyor. Lütfen bekleyin... ⏳"
                            res_msg = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
                                "chat_id": chat_id, "text": msg, "parse_mode": "Markdown"
                            }).json()
                            msg_id = res_msg.get("result", {}).get("message_id")
                            run_bot(target_chat_id=str(chat_id), edit_msg_id=msg_id, force_optimize=False)
                            if msg_id:
                                requests.post(f"https://api.telegram.org/bot{token}/deleteMessage", json={"chat_id": chat_id, "message_id": msg_id})
                            continue
                            
                        elif text == "📊 güncel pozisyonlar" or text == "/durum":
                            threading.Thread(target=send_durum_report, args=(chat_id,)).start()
                            continue
                            

                        elif text.startswith('/rapor') or text.startswith('/analiz') or text.startswith('/start') or text == "menü" or "derin" in text or "optimizasyon" in text:
                            print(f"Gelen komut: {text} | Chat ID: {chat_id}")
                            
                            is_deep = ("derin" in text or "optimizasyon" in text)
                            
                            keyboard = {
                                "keyboard": [
                                    [{"text": "⚡ Hızlı Rapor"}, {"text": "🔬 Derin Optimizasyon"}],
                                    [{"text": "📊 Güncel Pozisyonlar"}],
                                    [{"text": "🔔 15Dk Alarmı Aç"}, {"text": "🔕 15Dk Alarmı Kapat"}]
                                ],
                                "resize_keyboard": True,
                                "persistent": True
                            }
                            
                            if is_deep:
                                msg = "🔬 *Derin Optimizasyon Yapılıyor...*\n\n7 Emtia 2 Farklı Zaman Diliminde (1H, 4H) analiz ediliyor. Her mumda **9 Teknik Osilatör Çoğunluğu** eşleşmesi **3.110.400 Ayrı Parametre Kombinasyonuyla** taranıyor. Vektörel sistemin bu devasa Matrisi çözmesi ortalama 15-20 dakika sürebilir. Lütfen bekleyin... ⏳"
                                # Butonları ayrı yolla ki mesaj editlenebilsin
                                requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
                                    "chat_id": chat_id,
                                    "text": "🎛 **Kontrol Paneli Aktif**",
                                    "reply_markup": keyboard,
                                    "parse_mode": "Markdown"
                                })
                                res_msg = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
                                    "chat_id": chat_id,
                                    "text": msg,
                                    "parse_mode": "Markdown"
                                }).json()
                            else:
                                msg = "🎛 **Kontrol Paneli Aktif**\n\n🔄 *Rapor Yenileniyor...*\n\n7 Emtia 2 Farklı Zaman Diliminde (1H, 4H) analiz ediliyor. Lütfen bekleyin... ⏳"
                                res_msg = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
                                    "chat_id": chat_id,
                                    "text": msg,
                                    "reply_markup": keyboard if text.startswith('/start') else None,
                                    "parse_mode": "Markdown"
                                }).json()
                            
                            msg_id = res_msg.get("result", {}).get("message_id")
                            
                            # Raporu çalıştır ve sadece talep eden Chat ID'ye at
                            def analyze_and_clean(cid, mid, is_d):
                                global global_optimization_active
                                if is_d:
                                    if global_optimization_active:
                                        requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": cid, "text": "⚠️ Şu an arka planda zaten devam eden devasa bir analiz var. Lütfen %100 olana kadar bekleyin."})
                                        if mid:
                                            requests.post(f"https://api.telegram.org/bot{token}/deleteMessage", json={"chat_id": cid, "message_id": mid})
                                        return
                                    global_optimization_active = True
                                
                                try:
                                    run_bot(target_chat_id=str(cid), edit_msg_id=mid, force_optimize=is_d)
                                finally:
                                    if is_d:
                                        global_optimization_active = False
                                    if mid:
                                        requests.post(f"https://api.telegram.org/bot{token}/deleteMessage", json={"chat_id": cid, "message_id": mid})
                                    
                            threading.Thread(target=analyze_and_clean, args=(chat_id, msg_id, is_deep)).start()
                            
                    elif 'callback_query' in update:
                        callback_data = update['callback_query']['data']
                        chat_id = update['callback_query']['message']['chat']['id']
                        callback_id = update['callback_query']['id']
                        
                        if callback_data == "refresh_rapid":
                            print(f"Butona tıklandı (Hızlı) | Chat ID: {chat_id}")
                            requests.post(f"https://api.telegram.org/bot{token}/answerCallbackQuery", json={"callback_query_id": callback_id})
                            msg = "⚡ *Anlık Veriler Çekiliyor...*\n\nSistem önbellekteki şampiyon parametreleri piyasaya uyguluyor. Lütfen bekleyin... ⏳"
                            res_msg = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
                                "chat_id": chat_id,
                                "text": msg,
                                "parse_mode": "Markdown"
                            }).json()
                            msg_id = res_msg.get("result", {}).get("message_id")
                            
                            run_bot(target_chat_id=str(chat_id), edit_msg_id=msg_id, force_optimize=False)
                            
                            if msg_id:
                                requests.post(f"https://api.telegram.org/bot{token}/deleteMessage", json={"chat_id": chat_id, "message_id": msg_id})
                                
                        elif callback_data == "refresh_deep":
                            print(f"Butona tıklandı (Derin Analiz) | Chat ID: {chat_id}")
                            requests.post(f"https://api.telegram.org/bot{token}/answerCallbackQuery", json={"callback_query_id": callback_id, "text": "Derin Analiz Başladı, bu 5-7 dk sürebilir."})
                            msg = "🔬 *Derin Optimizasyon Yapılıyor...*\n\n7 Emtia 2 Farklı Zaman Diliminde (1H, 4H) analiz ediliyor. Her mumda **9 Teknik Osilatör Çoğunluğu** eşleşmesi **3.110.400 Ayrı Parametre Kombinasyonuyla** taranıyor. Vektörel sistemin bu devasa Matrisi çözmesi ortalama 15-20 dakika sürebilir. Lütfen bekleyin... ⏳"
                            res_msg = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json={
                                "chat_id": chat_id,
                                "text": msg,
                                "parse_mode": "Markdown"
                            }).json()
                            msg_id = res_msg.get("result", {}).get("message_id")
                            
                            run_bot(target_chat_id=str(chat_id), edit_msg_id=msg_id, force_optimize=True)
                            
                            if msg_id:
                                requests.post(f"https://api.telegram.org/bot{token}/deleteMessage", json={"chat_id": chat_id, "message_id": msg_id})
                            
        except requests.exceptions.ReadTimeout:
            # Zaman aşımı normaldir (Long Polling)
            continue
        except Exception as e:
            print(f"Dinleme hatası: {e}")
            time.sleep(5)
            
if __name__ == "__main__":
    main()
