import json
import time
import pandas as pd
import requests
import os

from strategy_engine import optimize_and_analyze

def load_config():
    config_path = os.path.join(os.path.dirname(__file__), 'emtia_config.json')
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Konfigürasyon dosyası bulunamadı: {config_path}")
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def fetch_okx_data(symbol, interval, days):
    import time
    bar_map = {"15m": "15m", "1h": "1H"}
    bar = bar_map.get(interval, "1H")
    limit = days * 24 * (4 if interval == "15m" else 1)
    all_candles = []
    after = ""
    while len(all_candles) < limit:
        url = f"https://www.okx.com/api/v5/market/history-candles?instId={symbol}&bar={bar}&limit=100"
        if after: url += f"&after={after}"
        try:
            res = requests.get(url, timeout=5).json()
            if res.get('code') != '0' or not res.get('data'): break
            data = res['data']
            all_candles.extend(data)
            after = data[-1][0]
            time.sleep(0.05)
        except:
            break
    if not all_candles: return pd.DataFrame()
    df = pd.DataFrame(all_candles, columns=['ts', 'Open', 'High', 'Low', 'Close', 'Volume', 'volCcy', 'volCcyQuote', 'confirm'])
    df = df[df['confirm'] == '1'].copy()
    df['ts'] = pd.to_datetime(df['ts'].astype(float), unit='ms')
    df.set_index('ts', inplace=True)
    df.sort_index(inplace=True)
    for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
        df[col] = df[col].astype(float)
    return df

def send_telegram_message(message, token, chat_id):
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    
    max_len = 3900
    msg_chunks = []
    current_chunk = ""
    for line in message.split('\n'):
        if len(current_chunk) + len(line) + 1 > max_len:
            msg_chunks.append(current_chunk)
            current_chunk = line + "\n"
        else:
            current_chunk += line + "\n"
    if current_chunk.strip():
        msg_chunks.append(current_chunk)
    
    for i, chunk in enumerate(msg_chunks):
        payload = {
            "chat_id": chat_id,
            "text": chunk,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        # Removed inline keyboard generation as it is now handled by cmd_listener's ReplyKeyboardMarkup.
        try:
            response = requests.post(url, json=payload, timeout=10)
            if response.status_code != 200:
                print(f"Telegram Hatası: {response.text}")
        except Exception as e:
            print(f"Telegram Bağlantı Hatası: {e}")

def run_bot(target_chat_id=None, edit_msg_id=None, force_optimize=False, silent_mode=False):
    config = load_config()
    
    symbols_map = config.get('symbols', {})
    timeframes = ['15m', '1h', '4h']
    
    token = config.get('telegram_token')
    chat_id = target_chat_id if target_chat_id else config.get('telegram_chat_id')
    
    print(f"🌍 Yahoo Finance'a bağlanılıyor (Orijinal Dayanak Varlıklar)...")
        
    import datetime
    import os
    
    header_tag = "(🔬 Derin Analiz)" if force_optimize else "(⚡ Hızlı Rapor / Önbellek)"
    report = f"📊 <b>Gerçek Emtia Radar Raporu {header_tag}</b>\n"
    report += f"<i>Tarih: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}</i>\n"
    
    if not force_optimize and os.path.exists('best_params_cache.json'):
        mtime = os.path.getmtime('best_params_cache.json')
        dt_m = datetime.datetime.fromtimestamp(mtime)
        report += f"<i>💾 Son Önbellek Güncellemesi: {dt_m.strftime('%Y-%m-%d %H:%M')}</i>\n\n"
    else:
        report += "\n"
    
    has_action = False
    
    processed_count = 0
    total_count = len(symbols_map) * len(timeframes)
    
    for symbol, name in symbols_map.items():
        try:
            target_symbol = symbol
            print(f"Veri çekiliyor: {target_symbol} ({name})...")
            symbol_header = f"🔸 <b>{name} ({target_symbol})</b>\n"
            symbol_report_text = ""
            
            # OKX Native REST Crawler
            data_1h = fetch_okx_data(target_symbol, "1h", 60)
            data_15m = fetch_okx_data(target_symbol, "15m", 60)
            
            if data_1h.empty:
                print(f"{target_symbol} için piyasa verisi alınamadı.")
                symbol_report_text += "  ⚠️ Veri Bulunamadı\n"
                processed_count += len(timeframes)
                continue
            
            for tf in timeframes:
                processed_count += 1
                def update_progress(current_var, total_var):
                    if edit_msg_id and token and chat_id and not silent_mode:
                        try:
                            progress_msg = f"🔬 *Derin Optimizasyon Yapılıyor...*\n\n7 Emtia 3 Farklı Zaman Diliminde (15m, 1H, 4H) analiz ediliyor. Her mumda **9 Teknik Osilatör Çoğunluğu** eşleşmesi **{total_var:,} Ayrı Parametre Kombinasyonuyla** taranıyor.\n\n⏳ İlerleme: {processed_count}/{total_count} Aşamada\n🔍 Şu an inceleniyor: *{name} - [{tf.upper()}]*\n⚙️ Varyasyon: *[ {current_var:,} / {total_var:,} ]* Denendi! 🚀"
                            res_tg = requests.post(f"https://api.telegram.org/bot{token}/editMessageText", json={
                                "chat_id": chat_id,
                                "message_id": edit_msg_id,
                                "text": progress_msg,
                                "parse_mode": "Markdown"
                            }, timeout=15)
                            if res_tg.status_code != 200:
                                print(f"Telegram EDIT Hatası: {res_tg.text}")
                        except Exception as e:
                            print(f"Telegram IST Hatası: {e}")

                if edit_msg_id and token and chat_id and not silent_mode:
                    try:
                        if force_optimize:
                            update_progress(0, 3110400)
                        else:
                            progress_msg = f"⚡ *Anlık Veriler Çekiliyor...*\n\nKayıtlı **Şampiyon Parametreler** ile piyasa saniyelik taranıyor.\n\n⏳ İlerleme: {processed_count}/{total_count} Aşamada\n🔍 Şu an inceleniyor: *{name} - [{tf.upper()}]*"
                            
                            requests.post(f"https://api.telegram.org/bot{token}/editMessageText", json={
                                "chat_id": chat_id,
                                "message_id": edit_msg_id,
                                "text": progress_msg,
                                "parse_mode": "Markdown"
                            }, timeout=15)
                    except: pass
                
                df = None
                if tf == '1h':
                    df = data_1h.copy()
                elif tf == '15m':
                    if data_15m.empty:
                        continue
                    df = data_15m.copy()
                elif tf == '30m':
                    if data_15m.empty:
                        continue
                    df = data_15m.resample('30min', label='right', closed='right').agg({
                        'Open': 'first',
                        'High': 'max',
                        'Low': 'min',
                        'Close': 'last',
                        'Volume': 'sum'
                    }).dropna()
                elif tf == '4h':
                    # 1 Saatlik veriyi 4 Saatliğe çevir (Resample)
                    df = data_1h.resample('4h', label='right', closed='right').agg({
                        'Open': 'first',
                        'High': 'max',
                        'Low': 'min',
                        'Close': 'last',
                        'Volume': 'sum'
                    }).dropna()
                elif tf == '45m':
                    if data_15m.empty:
                        continue
                    df = data_15m.resample('45min', label='right', closed='right').agg({
                        'Open': 'first',
                        'High': 'max',
                        'Low': 'min',
                        'Close': 'last',
                        'Volume': 'sum'
                    }).dropna()
                    
                # Kullanıcı İsteği: Güncel piyasa ritmine hiper-adaptasyon için zaman dilimine (15m=3, 1h=7, 4h=21) göre dinamik kırpma.
                cutoff_days = 3 if tf == '15m' else (7 if tf == '1h' else 21)
                cutoff_date = df.index[-1] - pd.Timedelta(days=cutoff_days)
                df = df[df.index >= cutoff_date]
                
                if len(df) < 50:
                    print(f"{target_symbol} ({tf}) için yeterli mum oluşmadı.")
                    continue
                
                symbol_tf = f"{target_symbol}_{tf}"
                result = optimize_and_analyze(df, symbol_tf=symbol_tf, force_optimize=force_optimize, progress_callback=update_progress if force_optimize else None)
                
                if result:
                    signal = result['signal']
                    price = result['close']
                    best_sens = result['best_sensitivity']
                    best_atr = result['best_atr_period']
                    ret_est = result['cumulative_return_est'] * 100
                    has_recent_trade = result.get('has_recent_trade', True)
                    open_info = result.get('open_trade_info', None)
                    pf = result.get('pf', 0.0)
                    mdd = result.get('max_dd_200', 0.0)
                    total_trades = result.get('total_trades', 0)
                    pivots = result.get('pivots', {})
                    
                    if "CLOSE" in signal:
                        status_icon = "🛑"
                    elif "LONG" in signal or signal=="BUY":
                        status_icon = "🟢"
                    elif "SHORT" in signal or signal=="SELL":
                        status_icon = "🔴"
                    else:
                        status_icon = "⚪"
                        
                    prefix = "🔥 İşlem Fırsatı: " if signal in ["BUY", "SELL"] else ""
                    wr = result.get("win_rate", 0.0)
                    
                    tf_report = ""
                    
                    act_streak = result["active_streak_est"]
                    s_days = result.get("streak_days", 0)
                    
                    safe_lev = 1
                    if mdd < 0:
                        calc_lev = int(100 / (abs(mdd) * 1.5))
                        safe_lev = min(max(calc_lev, 1), 10)
                    else:
                        safe_lev = 10
                        
                    tv_rating = result.get('tv_rating', 'NEUTRAL')
                    bp = result.get('best_params', None)
                    if bp:
                        l1 = f"Uzunluk(Len): RSI:{bp['rsi_len']} | MACD:{bp['macd_fast']},{bp['macd_slow']},{bp['macd_sig']} | AO:{bp['ao_short']},{bp['ao_long']} | CCI:{bp['cci_len']} | Stoch:{bp.get('stoch_len', 14)},{bp.get('stoch_d_len', 3)} | Mom:{bp.get('mom_len', 10)} | WR:{bp.get('wr_len', 14)}"
                        l2 = f"Sınırlar(Lmt): RSI:({bp['rsi_os']}-{bp['rsi_ob']}) | CCI:({bp.get('cci_os', -100)}-{bp.get('cci_ob', 100)}) | Stch:({bp.get('stoch_os', 20)}-{bp.get('stoch_ob', 80)})"
                        l3 = f"Ekstra(Xtr): ADX Lvl:{bp.get('adx_lvl', 25)} (Len:14) | WR Lmt:({bp.get('wr_os', -80)}-{bp.get('wr_ob', -20)})"
                        opt_str = f"{l1}\n       🎚️ {l2}\n       🎛️ {l3}"
                    else:
                        opt_str = "-Varsayılan-"
                        
                    pf_val = result.get('pf', 0)
                    
                    tf_report += f"  [{tf.upper()}] {status_icon} <b>{signal}</b>\n"
                    tf_report += f"       ⚙️ {opt_str}\n"
                    tf_report += f"       📊 Net Kâr: %{ret_est:.1f} (PF: {pf_val:.2f} | Win: %{wr:.0f} - {total_trades} İşlem)\n"
                    tf_report += f"       🏆 Win Serisi: {result.get('win_streak', 0)} Peşpeşe | 📅 Test Bşl: {result.get('start_date', 'N/A')[0:10]}\n"
                    tf_report += f"       📉 MaxDD: %{mdd:.1f} (💡 Tavsiye: {safe_lev}x) | 🔖 Fiyat: {price:.4f}\n"
                    
                    if 'Fibonacci' in pivots and 'R1' in pivots['Fibonacci']:
                        f = pivots['Fibonacci']
                        tf_report += f"       🎯 Fibo: R1={f['R1']:.2f} | P={f['P']:.2f} | S1={f['S1']:.2f}\n"
                    
                    if open_info and signal in ["HOLD_LONG", "BUY", "HOLD_SHORT", "SELL", "CLOSE_LONG", "CLOSE_SHORT"]:
                        prof = open_info['current_profit_pct']
                        prof_icon = "🟩" if prof >= 0 else "🔻"
                        tf_report += f"       ↪️ Giriş: {open_info['entry_time']} ({open_info['entry_price']:.4f})\n"
                        
                        if "CLOSE" in signal:
                            reason = open_info.get('close_reason', 'STRATEGY')
                            if reason == "STOP_LOSS":
                                tf_report += f"       ↪️ Kapanış: {prof_icon} %{prof:.2f} (⚠️ STOP-LOSS)\n"
                            elif reason == "TRAILING_STOP":
                                tf_report += f"       ↪️ Kapanış: {prof_icon} %{prof:.2f} (⚠️ SÜREN STOP)\n"
                            else:
                                tf_report += f"       ↪️ Kapanış: {prof_icon} %{prof:.2f} (İŞLEM KAPANDI)\n"
                        else:
                            tf_report += f"       ↪️ Anlık Durum: {prof_icon} %{prof:.2f}\n"
                            
                        tf_report += f"       ↪️ İşlemdeki MaxDD: %{open_info['max_dd_pct']:.2f}\n"
                        
                    symbol_report_text += tf_report

                    
                    if signal in ["BUY", "CLOSE_LONG", "SELL", "CLOSE_SHORT"]:
                        has_action = True
                        print(f"{prefix}{name} ({tf}) için {signal} sinyali üretildi!")
                        
                time.sleep(1) # Yahoo limit koruması
                
            if symbol_report_text:
                report += f"{symbol_header}{symbol_report_text}\n"            
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"{symbol} analizi başarısız: {e}")
            report += f"▪️ <b>{name}</b>: ❌ Okuma Hatası\n\n"
            
    # Sonuçları Telegram'a ilet
    if silent_mode and not has_action:
        return
        
    if has_action or not silent_mode:
        if "🔸" not in report:
            report += "Şu an aktif bir sinyal veya açık işlem bulunmamaktadır. ⏳\n"
        # Telegram'a Gönder
        if token and chat_id:
            send_telegram_message(report, token, chat_id)
            print("\n✅ Analiz tamamlandı. Rapor Telegram'a gönderildi.")

if __name__ == "__main__":
    run_bot()
