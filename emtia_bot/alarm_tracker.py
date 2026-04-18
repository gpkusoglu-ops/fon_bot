import time
import json
import os
import datetime
import pandas as pd
import requests
import sys
import threading

# Proje dizinini ekle ki strategy_engine'i bulabilsin
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from strategy_engine import optimize_and_analyze

def load_config():
    config_path = os.path.join(os.path.dirname(__file__), 'emtia_config.json')
    with open(config_path, 'r', encoding='utf-8') as f:
        return json.load(f)
# 🚨 YENİ ALARM BOT TOKEN VE GRUP CHAT ID
def fetch_okx_data(symbol, interval, days):
    bar_map = {"15m": "15m", "1h": "1H", "4h": "4H"}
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

ALARM_TOKEN = "8625079266:AAEM5Htz3CMfvY50A674bzOm7RvPMPTd1RE"
ALARM_CHAT_ID = "-5148877881"

def send_alarm(message, chat_id=ALARM_CHAT_ID, reply_markup=None):
    url = f"https://api.telegram.org/bot{ALARM_TOKEN}/sendMessage"
    payload = {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        res = requests.post(url, json=payload, timeout=5).json()
        if res.get("ok"):
            return res["result"]["message_id"]
        else:
            print(f"❌ SEND_ALARM SEND ERROR: {res}")
    except Exception as e:
        print(f"❌ SEND_ALARM EXCEPTION: {e}")
    return None

def edit_message(message, chat_id, message_id, reply_markup=None):
    url = f"https://api.telegram.org/bot{ALARM_TOKEN}/editMessageText"
    payload = {"chat_id": chat_id, "message_id": message_id, "text": message, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        res = requests.post(url, json=payload, timeout=5)
        if not res.ok:
            print(f"Edit msg error: {res.text}")
    except Exception as e:
        print(f"Edit msg exception: {e}")

def send_durum_report(chat_id):
    msg_id = send_alarm("⏳ <b>Aktif pozisyonların anlık durumları taranıyor...</b>", chat_id)
    if not msg_id: return
    
    state_file = os.path.join(os.path.dirname(__file__), 'alarm_state.json')
    try:
        with open(state_file, 'r') as f:
            trade_states = json.load(f)
    except:
        trade_states = {}
        
    config = load_config()
    symbols_map = config.get('symbols', {})
    
    active_sym_tfs = [k for k, v in trade_states.items() if v.get("last_signal") in ["BUY", "SELL", "HOLD_LONG", "HOLD_SHORT"]]
    
    keyboard = {
        "keyboard": [
            [{"text": "⚡ Hızlı Rapor"}, {"text": "🔬 Derin Optimizasyon"}],
            [{"text": "📊 Güncel Pozisyonlar"}],
            [{"text": "🔔 15Dk Alarmı Aç"}, {"text": "🔕 15Dk Alarmı Kapat"}]
        ],
        "resize_keyboard": True,
        "persistent": True
    }
    
    if not active_sym_tfs:
        edit_message("ℹ️ Şu an sistemin içeride olduğu aktif bir pozisyon bulunmuyor. Piyasa yatayda (Nakitte bekliyoruz).", chat_id, msg_id)
        return
        
    report = "🎯 <b>GÜNCEL AKTİF POZİSYONLAR HARİTASI</b>\n\n"
    total_floating_pnl = 0.0
    
    active_symbols = list(set([k.split('_')[0] for k in active_sym_tfs]))
    timeframes = ['1h', '4h']
    
    total_sym = len(active_symbols)
    processed = 0
    
    for symbol in active_symbols:
        name = symbols_map.get(symbol, symbol)
        processed += 1
        
        loading_bar = "▓" * processed + "░" * (total_sym - processed)
        pct = int((processed / total_sym) * 100) if total_sym > 0 else 100
        edit_message(f"⏳ <b>Aktif pozisyonlar taranıyor...</b>\n\nAnaliz: <b>{name}</b>\nİlerleme: <b>[{loading_bar}]</b> %{pct}", chat_id, msg_id)
        
        try:
            data_1h = fetch_okx_data(symbol, "1h", 60)
            data_15m = fetch_okx_data(symbol, "15m", 60)
            data_4h = fetch_okx_data(symbol, "4h", 60)
            
            if data_1h.empty: continue
            
            emj = {'GOLD':'🥇','SILVER':'🥈','COPPER':'🧱','PLATINUM':'🤍','USOIL':'🛢️','NATGAS':'🔥'}.get(name, '🔸')
            symbol_report = f"──────────────\n{emj} <b><u>{name}</u></b>\n"
            
            for tf in timeframes:
                sym_tf = f"{symbol}_{tf}"
                if sym_tf not in active_sym_tfs:
                    continue
                    
                df = None
                if tf == '15m': df = data_15m.copy() if not data_15m.empty else None
                elif tf == '1h': df = data_1h.copy()
                elif tf == '4h': df = data_4h.copy() if not data_4h.empty else None
                
                if df is None or len(df) < 50: continue
                
                result = optimize_and_analyze(df, symbol_tf=sym_tf, force_optimize=False)
                if not result: continue
                
                signal = result['signal']
                if signal not in ["BUY", "SELL", "HOLD_LONG", "HOLD_SHORT"]:
                    continue # Kapanmış
                    
                mdd = result.get('max_dd_200', 0.0)
                safe_lev = 1
                if mdd < 0:
                    calc_lev = int(100 / (abs(mdd) * 1.5))
                    safe_lev = min(max(calc_lev, 1), 10)
                else:
                    safe_lev = 10
                    
                open_info = result.get('open_trade_info')
                if not open_info:
                    if signal in ["BUY", "SELL"]:
                        state = trade_states.get(sym_tf, {})
                        entry_p = state.get("entry_price", result['close'])
                        price = result['close']
                        is_long = (signal == "BUY")
                        prof = ((price - entry_p) / entry_p * 100.0) if is_long else ((entry_p - price) / entry_p * 100.0)
                        
                        open_info = {
                            'entry_price': entry_p,
                            'current_profit_pct': prof,
                            'max_dd_pct': min(0.0, prof),
                            'max_profit_pct': max(0.0, prof)
                        }
                    else:
                        continue
                
                prof = open_info['current_profit_pct']
                trade_mdd = open_info.get('max_dd_pct', 0.0)
                max_reach = open_info.get('max_profit_pct', 0.0)
                
                commission_rate = 0.0010 # Piyasa Emri (Taker)
                net_prof = prof - (commission_rate * 100)
                net_mdd = trade_mdd - (commission_rate * 100)
                net_max = max_reach - (commission_rate * 100)
                
                margin_used = trade_states.get(sym_tf, {}).get("margin_used", 1000.0)
                if margin_used <= 0.0 and signal in ["HOLD_LONG", "HOLD_SHORT", "BUY", "SELL"]:
                    margin_used = 1000.0
                    trade_states[sym_tf]["margin_used"] = margin_used
                total_floating_pnl += (margin_used * (prof / 100.0)) - (margin_used * commission_rate)
                
                icon = "🟩" if net_prof >= 0 else "🔻"
                dir_icon = "🟢 LONG" if signal in ["BUY", "HOLD_LONG"] else "🔴 SHRT"
                
                symbol_has_trade = True
                usd_curr = (margin_used * (net_prof / 100.0))
                usd_max  = (margin_used * (net_max / 100.0))
                usd_mdd  = (margin_used * (net_mdd / 100.0))
                
                sign_curr = "+" if usd_curr >= 0 else ""
                sign_max = "+" if usd_max >= 0 else ""
                
                symbol_report += f"  <b>[{tf.upper()}]</b> {dir_icon} (💡 Tavsiye: {safe_lev}x)\n"
                symbol_report += f"   🔖 Giriş: {open_info['entry_price']:.4f}\n"
                symbol_report += f"   💵 Anlık Kâr: {icon} %{prof:.2f} (Net: <b>%{net_prof:.2f}</b>) ➔ <b>{sign_curr}${usd_curr:.2f}</b>\n"
                symbol_report += f"   🏔️ Zirve Kâr: 📈 %{max_reach:.2f} (Net: <b>%{net_max:.2f}</b>) ➔ <b>{sign_max}${usd_max:.2f}</b>\n"
                win_streak = result.get('win_streak', 0)
                lose_streak_backtest = result.get('lose_streak_backtest', 0)
                win_rate = result.get('win_rate', 0.0)
                
                if win_streak > 0:
                    streak_str = f"{win_streak} W (Kazanç Serisi)"
                elif lose_streak_backtest > 0:
                    streak_str = f"{lose_streak_backtest} L (Kayıp Serisi)"
                else:
                    streak_str = "0 (Nötr)"
                    
                param_age = "Bilinmiyor"
                try:
                    mt = os.path.getmtime(os.path.join(os.path.dirname(__file__), 'best_params_cache.json'))
                    param_age = datetime.datetime.fromtimestamp(mt).strftime('%d.%m %H:%M')
                except:
                    pass
                    
                symbol_report += f"   🔥 Aktif Seri (Backtest): <b>%{win_rate:.1f} Başarı | {streak_str}</b> <i>(🕒 Üretim: {param_age})</i>\n\n"
                
            if symbol_has_trade:
                report += symbol_report + "\n"
        except Exception as e:
            print(f"Durum raporu üretilirken hata ({symbol}): {e}")
            
    port = trade_states.get("portfolio", {"balance": 20000.0, "active_margin": 0.0})
    bal = port["balance"]
    am = port["active_margin"]
    today_str = datetime.datetime.now().date().isoformat()
    daily_pnl = port.get("daily_pnl", {}).get(today_str, 0.0)
    total_pnl = port.get("total_pnl", 0.0)
    
    f_icon = "🟩" if total_floating_pnl >= 0 else "🔻"
    f_sign = "+" if total_floating_pnl >= 0 else ""
    d_icon = "🟩" if daily_pnl >= 0 else "🔻"
    t_icon = "🟩" if total_pnl >= 0 else "🔻"
    
    report += f"💰 <b>PORTFÖY DURUMU</b>\n"
    report += f"  ├ 🏦 Kasa (Nakit): <b>${bal:,.2f}</b>\n"
    report += f"  ├ 🔒 İşlemdeki Teminat: <b>${am:,.2f}</b>\n"
    report += f"  ├ 🔄 Aktif (Yüzen) Kâr: {f_icon} <b>{f_sign}${total_floating_pnl:,.2f}</b>\n"
    report += f"  ├ 📆 Bugünkü PnL: {d_icon} <b>${daily_pnl:,.2f}</b>\n"
    
    today_history = port.get("history", {}).get(today_str, [])
    today_comm = 0.0
    for t in today_history:
        h_icon = "🟩" if t['pnl'] >= 0 else "🔻"
        rsn_tr = {"STOP_LOSS": "Stop-Loss", "TRAILING_STOP": "Süren Stop", "STRATEGY": "Motor Çıkışı"}.get(t['reason'], t['reason'])
        
        c_val = t.get('commission', 0.0)
        today_comm += c_val
        c_str = f" | Kms: -${c_val:.2f}" if c_val > 0 else ""
        
        report += f"  │   └ {t['symbol']} ➔ {h_icon} ${t['pnl']:,.2f} ({rsn_tr}){c_str}\n"
        
    if today_comm > 0:
        report += f"  ├ 📉 Günlük Toplam Komisyon: <b>-${today_comm:,.2f}</b>\n"
        
    report += f"  ├ 📊 Toplam PnL:  {t_icon} <b>${total_pnl:,.2f}</b>\n"
    report += f"  └ 📈 Toplam Özkaynak: <b>${(bal+am+total_floating_pnl):,.2f}</b>\n"
            
    MAX_LEN = 4000
    if len(report) <= MAX_LEN:
        edit_message(report, chat_id, msg_id)
    else:
        chunks = []
        while len(report) > MAX_LEN:
            split_idx = report.rfind('\n\n', 0, MAX_LEN)
            if split_idx == -1:
                split_idx = report.rfind('\n', 0, MAX_LEN)
                if split_idx == -1: split_idx = MAX_LEN
            chunks.append(report[:split_idx])
            report = report[split_idx:].lstrip()
        if report:
            chunks.append(report)
        
        edit_message(chunks[0], chat_id, msg_id)
        time.sleep(1)
        for chunk in chunks[1:]:
            send_alarm(chunk, chat_id)
            time.sleep(1)

def run_alarm_scan():
    print(f"\n[{datetime.datetime.now().strftime('%H:%M:%S')}] 🔍 Anlık Pozisyon Tarama Dongusu...")
    config = load_config()
    symbols_map = config.get('symbols', {})
    timeframes = ['1h', '4h']
    
    state_file = os.path.join(os.path.dirname(__file__), 'alarm_state.json')
    if os.path.exists(state_file):
        try:
            with open(state_file, 'r') as f:
                trade_states = json.load(f)
        except: trade_states = {}
    else:
        trade_states = {}

    keyboard = {
        "keyboard": [
            [{"text": "⚡ Hızlı Rapor"}, {"text": "🔬 Derin Optimizasyon"}],
            [{"text": "📊 Güncel Pozisyonlar"}],
            [{"text": "🔔 15Dk Alarmı Aç"}, {"text": "🔕 15Dk Alarmı Kapat"}]
        ],
        "resize_keyboard": True,
        "persistent": True
    }

    for symbol, name in symbols_map.items():
        try:
            data_1h = fetch_okx_data(symbol, "1h", 60)
            data_15m = fetch_okx_data(symbol, "15m", 60)
            data_4h = fetch_okx_data(symbol, "4h", 60)
            
            if data_1h.empty: continue
            
            for tf in timeframes:
                df = None
                if tf == '15m': df = data_15m.copy() if not data_15m.empty else None
                elif tf == '1h': df = data_1h.copy()
                elif tf == '4h': df = data_4h.copy() if not data_4h.empty else None
                
                if df is None or len(df) < 50: continue
                
                # UYUŞMAZLIK DÜZELTMESİ: Botun canlı taramasında "Gerçek dışı" düşük geçmiş getiri göstermemesi için, 
                # opt. motoruyla birebir aynı "Dinamik Hyper-Local Kırpma"ya sadık kalıyoruz.
                cutoff_days = 3 if tf == '15m' else (7 if tf == '1h' else 21)
                cutoff_date = df.index[-1] - pd.Timedelta(days=cutoff_days)
                df = df[df.index >= cutoff_date]
                
                if len(df) < 50: continue
                
                sym_tf = f"{symbol}_{tf}"
                result = optimize_and_analyze(df, symbol_tf=sym_tf, force_optimize=False)
                if not result: continue
                
                state = trade_states.setdefault(sym_tf, {"last_signal": "WAIT", "margin_used": 0.0, "losing_streak": 0, "highest_profit": 0.0, "is_stopped_out": False})
                
                signal = result['signal']
                current_min = datetime.datetime.now().minute
                
                # Ara dakikalarda yeni işlem AÇMAK YASAKTIR. Sadece STOP/KAPANIŞ yapılabilir.
                if current_min % 15 != 0:
                    if signal in ["BUY", "SELL"]:
                        if state.get("margin_used", 0.0) > 0.0:
                            if signal == "BUY" and state["last_signal"] in ["SELL", "HOLD_SHORT"]:
                                signal = "CLOSE_SHORT"
                            elif signal == "SELL" and state["last_signal"] in ["BUY", "HOLD_LONG"]:
                                signal = "CLOSE_LONG"
                            else:
                                signal = "WAIT"
                        else:
                            signal = "WAIT"
                
                price = result['close']
                open_info = result.get('open_trade_info', None)
                # 1. YENİ BİR SİNYAL DURUMU (BUY/SELL/CLOSE)
                if signal != state["last_signal"]:
                    
                    if signal in ["BUY", "SELL", "CLOSE_LONG", "CLOSE_SHORT"]:
                        port = trade_states.setdefault("portfolio", {"balance": 20000.0, "active_margin": 0.0})
                        mdd = result.get('max_dd_200', 0.0)
                        safe_lev = min(max(int(100 / (abs(mdd) * 1.5)), 1), 10) if mdd < 0 else 10
                        
                        is_reversal = False
                        if state.get("margin_used", 0.0) > 0.0 and signal in ["BUY", "SELL"]:
                            if (signal == "BUY" and state["last_signal"] in ["SELL", "HOLD_SHORT"]) or \
                               (signal == "SELL" and state["last_signal"] in ["BUY", "HOLD_LONG"]):
                                is_reversal = True
                        
                        if "CLOSE" in signal or is_reversal:
                            margin = state.get("margin_used", 0.0)
                            if margin > 0.0:
                                lev = 1 # Zorunlu kaldıraçsız spot işlem
                                
                                entry_p = state.get("entry_price")
                                if entry_p and entry_p > 0:
                                    # Fix: rely on state last_signal since position variable might not exist locally
                                    is_long = (state["last_signal"] in ["BUY", "HOLD_LONG"])
                                    prof = ((price - entry_p) / entry_p * 100.0) if is_long else ((entry_p - price) / entry_p * 100.0)
                                else:
                                    prof = open_info['current_profit_pct'] if open_info else 0.0
                                
                                commission_rate = 0.0010 # Piyasa Emri
                                commission_usd = margin * commission_rate
                                pnl_usd = (margin * (prof / 100.0)) - commission_usd
                                net_prof = prof - (commission_rate * 100)
                                
                                port["active_margin"] = max(0.0, port["active_margin"] - margin)
                                port["balance"] += (margin + pnl_usd)
                                
                                today_str = datetime.datetime.now().date().isoformat()
                                dp = port.setdefault("daily_pnl", {})
                                dp[today_str] = dp.get(today_str, 0.0) + pnl_usd
                                port["total_pnl"] = port.setdefault("total_pnl", 0.0) + pnl_usd
                                
                                reason = open_info.get('close_reason', 'STRATEGY') if open_info else 'STRATEGY'
                                if is_reversal:
                                    reason = "REVERSAL"
                                thist = port.setdefault("history", {}).setdefault(today_str, [])
                                dr_str = "(LONG)" if is_long else "(SHORT)"
                                thist.append({"symbol": f"{name} [{tf.upper()}] {dr_str}", "pnl": pnl_usd, "reason": reason, "commission": commission_usd})
                                
                                state["margin_used"] = 0.0
                                
                                streak = state.get("losing_streak", 0)
                                if pnl_usd < 0:
                                    streak += 1
                                else:
                                    streak = 0
                                state["losing_streak"] = streak
                                
                                param_age = "Bilinmiyor"
                                params_str = ""
                                try:
                                    mt = os.path.getmtime(os.path.join(os.path.dirname(__file__), 'best_params_cache.json'))
                                    param_age = datetime.datetime.fromtimestamp(mt).strftime('%d.%m.%Y %H:%M')
                                    
                                    win_streak = result.get('win_streak', 0)
                                    lose_streak_bt = result.get('lose_streak_backtest', 0)
                                    if win_streak > 0: streak_str = f"{win_streak} W (Kazanç Serisi)"
                                    elif lose_streak_bt > 0: streak_str = f"{lose_streak_bt} L (Kayıp Serisi)"
                                    else: streak_str = "0 (Nötr)"
                                    
                                    win_rate = result.get('win_rate', 0.0)
                                    total_tr = result.get('total_trades', 0)
                                    live_lose = state.get("losing_streak", 0)
                                    
                                    params_str = f"🏆 Geçmiş Başarı: <b>%{win_rate:.1f}</b> ({total_tr} İşlem)\n🔥 Aktif Seri (Backtest): <b>{streak_str}</b>\n🧨 Canlı Kayıp Sayacı: <b>{live_lose} / 2</b> (Reset Sınırı)\n"
                                except: pass
                                
                                icon = "🟩" if prof >= 0 else "🔻"
                                sign = "+" if pnl_usd >= 0 else ""
                                
                                rec_lev = state.get("leverage_used", safe_lev)
                                if reason == "STOP_LOSS":
                                    trade_type = "LONG 🟢" if is_long else "SHORT 🔴"
                                    msg = f"──────────────\n⚠️ <b>STOP-LOSS TETİKLENDİ!</b>\n\n🔸 <b>{name} [{tf.upper()}] | {trade_type} (💡 Tavsiye: {rec_lev}x)</b>\n🔖 Giriş: {entry_p:.4f} | Çıkış: {price:.4f}\n📊 Net Zarar: {icon} %{net_prof:.2f}\n📉 Piyasa Komisyonu: <b>-${commission_usd:.2f}</b>\n💸 Net Kasa Etkisi: <b>{sign}${pnl_usd:.2f}</b>\n{params_str}⚙️ <i>Parametre Üretim: {param_age}</i>"
                                elif reason == "TRAILING_STOP":
                                    max_reached = open_info.get('max_profit_pct', 0.0) if open_info else 0.0
                                    net_max = max_reached - (commission_rate * 100)
                                    trade_type = "LONG 🟢" if is_long else "SHORT 🔴"
                                    msg = f"──────────────\n⚠️ <b>SÜREN STOP (TRAILING) İLE KAPANDI!</b>\n\n🔸 <b>{name} [{tf.upper()}] | {trade_type} (💡 Tavsiye: {rec_lev}x)</b>\n📈 Zirve: %{max_reached:.2f} (Net: {net_max:.2f})\n🔖 Giriş: {entry_p:.4f} | Çıkış: {price:.4f}\n📊 Kapanış: {icon} %{net_prof:.2f}\n📉 Piyasa Komisyonu: <b>-${commission_usd:.2f}</b>\n💸 Kasaya Eklenen Net PnL: <b>{sign}${pnl_usd:.2f}</b>\n{params_str}⚙️ <i>Parametre Üretim: {param_age}</i>"
                                else:
                                    reason_str = reason.replace("STRATEGY", "Motor Çıkışı").replace("REVERSAL", "Yön Değişimi").strip(" ()")
                                    desc = f" ({reason_str})" if reason_str else ""
                                    trade_type = "LONG 🟢" if is_long else "SHORT 🔴"
                                    msg = f"──────────────\n🛑 <b>İŞLEM KAPANDI{desc}!</b>\n\n🔸 <b>{name} [{tf.upper()}] | {trade_type} (💡 Tavsiye: {rec_lev}x)</b>\n🔖 Giriş: {entry_p:.4f} | Çıkış: {price:.4f}\n📊 Kapanış: {icon} %{net_prof:.2f}\n📉 Piyasa Komisyonu: <b>-${commission_usd:.2f}</b>\n💸 Kasa Etkisi: <b>{sign}${pnl_usd:.2f}</b>\n{params_str}⚙️ <i>Parametre Üretim: {param_age}</i>"
                                
                                state["is_stopped_out"] = False
                                send_alarm(msg, reply_markup=keyboard)
                                
                                if streak >= 2:
                                    state["losing_streak"] = 0
                                    ac_msg_id = send_alarm(f"──────────────\n⚠️ <b>ACİL DURUM: {name} [{tf.upper()}] 2 KEZ ÜST ÜSTE ZARAR!</b>\n\nStrateji piyasa ritmini kaybetti. <b>3.1 Milyon kombinasyon yeniden taranıyor, piyasaya uyum sağlanıyor...</b> ⏳")
                                    try:
                                        def update_progress_failsafe(current_var, total_var):
                                            if ac_msg_id:
                                                try:
                                                    prog_txt = f"──────────────\n⚠️ <b>ACİL DURUM: {name} [{tf.upper()}]</b>\n\n🔬 <b>Derin Optimizasyon Yapılıyor...</b>\n\nHer mumda <b>9 Teknik Osilatör Çoğunluğu</b> ile <b>{total_var:,} Kombinasyon</b> taranıyor.\n\n⏳ İlerleme: <b>[ {current_var:,} / {total_var:,} ]</b> Denendi! 🚀"
                                                    edit_message(prog_txt, ALARM_CHAT_ID, ac_msg_id)
                                                except: pass

                                        res = optimize_and_analyze(df, symbol_tf=sym_tf, force_optimize=True, progress_callback=update_progress_failsafe)
                                        pf_new = res.get('pf', 0.0)
                                        wr_new = res.get('win_rate', 0.0)
                                        act_streak = res.get('active_streak_est', 0)
                                        s_days = res.get('streak_days', 0)
                                        tv_rating = res.get('tv_rating', 'NEUTRAL')
                                        if res.get('best_params') is None:
                                            send_alarm(f"──────────────\n⚠️ <b>PİYASAYA UYUM SAĞLANAMADI! ({name} [{tf.upper()}])</b>\n\n3.1 Milyon kombinasyon tarandı ancak piyasanın mevcut kaosu komisyonları (%0.10) kurtaracak güvenli bir matematiksel ritim sunmuyor.\n🚫 <b>İşlemler Askıya Alındı (Bekleniyor).</b>")
                                        else:
                                            bp = res.get('best_params', {})
                                            p_lines = [
                                                f"RSI: {bp.get('rsi_len', '-')} (OB:{bp.get('rsi_ob', '-')} OS:{bp.get('rsi_os', '-')})",
                                                f"MACD: {bp.get('macd_fast', '-')}/{bp.get('macd_slow', '-')}/{bp.get('macd_sig', '-')}",
                                                f"Stoch: {bp.get('stoch_len', '-')} (OB:{bp.get('stoch_ob', '-')} OS:{bp.get('stoch_os', '-')})",
                                                f"CCI: {bp.get('cci_len', '-')} (OB:{bp.get('cci_ob', '-')} OS:{bp.get('cci_os', '-')})",
                                                f"AO: {bp.get('ao_short', '-')}/{bp.get('ao_long', '-')}",
                                                f"MOM: {bp.get('mom_len', '-')}",
                                                f"WillR: {bp.get('wr_len', '-')} (OB:{bp.get('wr_ob', '-')} OS:{bp.get('wr_os', '-')})"
                                            ]
                                            params_str = "\n  ├ " + "\n  ├ ".join(p_lines)
                                            send_alarm(f"──────────────\n✅ <b>PİYASAYA UYUM SAĞLANDI! ({name} [{tf.upper()}])</b>\n\nMotor yeni ritmi çözdü!\n🏆 Kazanma Oranı: <b>%{wr_new:.1f}</b>\n📊 Kâr Çarpanı (PF): <b>{pf_new:.2f}</b>\n🎯 Beklenen Seri: <b>{act_streak}</b> / {s_days} Gün\n📺 TV Eşleşmesi: <b>{tv_rating}</b>\n⚙️ <b>Yeni Parametre Haritası:</b>{params_str}\n\nArtık güncel kurallarla devam edilecek.")
                                    except Exception as e:
                                        send_alarm(f"──────────────\n❌ Re-optimizasyon hatası: {e}")
                            else:
                                if "CLOSE" in signal:
                                    state["last_signal"] = signal
                                    # If it was just a close and there was no margin, we still exit without trying to BUY.

                        if signal in ["BUY", "SELL"]:
                            lose_streak_bt = result.get('lose_streak_backtest', 0)
                            if lose_streak_bt >= 2:
                                send_alarm(f"──────────────\n🛡️ <b>PROAKTİF SAVUNMA: {name} [{tf.upper()}]</b>\n\nStratejinin güncel sanal backtest ritmi <b>{lose_streak_bt} L (Kayıp)</b> seviyesinde. Gerçek bakiye riske edilmeden önce işlem reddedildi ve parametreler güncelleniyor... ⏳")
                                ac_msg_id = send_alarm(f"🔬 <b>3.1 Milyon Parametre Taranıyor...</b>")
                                try:
                                    def update_progress_proactive(current_var, total_var):
                                        if ac_msg_id:
                                            try: edit_message(f"⏳ İlerleme: <b>[ {current_var:,} / {total_var:,} ]</b> Denendi!", ALARM_CHAT_ID, ac_msg_id)
                                            except: pass
                                    res = optimize_and_analyze(df, symbol_tf=sym_tf, force_optimize=True, progress_callback=update_progress_proactive)
                                    result = res
                                except Exception as e:
                                    send_alarm(f"❌ Re-optimizasyon hatası: {e}")
                                signal = "WAIT"
                            else:
                                margin = 1000.0
                                if port["balance"] >= margin:
                                    port["balance"] -= margin
                                port["active_margin"] += margin
                                state["margin_used"] = margin
                                state["leverage_used"] = safe_lev
                                state["entry_price"] = price
                                
                                dr = "LONG (Alış)" if signal == "BUY" else "SHORT (Satış)"
                                
                                param_age = "Bilinmiyor"
                                try:
                                    mt = os.path.getmtime(os.path.join(os.path.dirname(__file__), 'best_params_cache.json'))
                                    param_age = datetime.datetime.fromtimestamp(mt).strftime('%d.%m.%Y %H:%M')
                                except: pass
                                
                                win_streak_r = result.get('win_streak', 0)
                                lose_streak_bt_r = result.get('lose_streak_backtest', 0)
                                if win_streak_r > 0: streak_str = f"{win_streak_r} W (Kazanç Serisi)"
                                elif lose_streak_bt_r > 0: streak_str = f"{lose_streak_bt_r} L (Kayıp Serisi)"
                                else: streak_str = "0 (Nötr)"
                                
                                win_rate = result.get('win_rate', 0.0)
                                total_tr = result.get('total_trades', 0)
                                live_lose = state.get("losing_streak", 0)
                                
                                msg = f"──────────────\n🔥 <b>YENİ İŞLEM AÇILDI!</b>\n\n🔸 <b>{name} [{tf.upper()}]</b>\n🚨 Yön: <b>{dr}</b> | 💡 Tavsiye Kaldıraç: <b>{safe_lev}x</b>\n🔖 Giriş Fiyatı: {price:.4f}\n💸 Spot İşlem Boyutu: <b>$1,000</b>\n🏆 Geçmiş Başarı: <b>%{win_rate:.1f}</b> ({total_tr} İşlem)\n🔥 Aktif Seri (Backtest): <b>{streak_str}</b>\n🧨 Canlı Kayıp Sayacı: <b>{live_lose} / 2</b> (Reset Sınırı)\n⚙️ <i>Parametre Üretim: {param_age}</i>"
                                state["highest_profit"] = 0.0
                                state["is_stopped_out"] = False
                                send_alarm(msg, reply_markup=keyboard)
                            
                        # End of signal block
                    elif signal == "WAIT" and state["last_signal"] in ["HOLD_LONG", "HOLD_SHORT"]:
                        # Offline Gap Safety Net: Close the trade at CURRENT LIVE PRICE
                        port = trade_states.setdefault("portfolio", {"balance": 20000.0, "active_margin": 0.0})
                        margin = state.get("margin_used", 0.0)
                        entry_p = state.get("entry_price")
                        
                        if margin > 0 and entry_p:
                            is_long = (state["last_signal"] == "HOLD_LONG")
                            prof = ((price - entry_p) / entry_p * 100.0) if is_long else ((entry_p - price) / entry_p * 100.0)
                            rec_lev = state.get("leverage_used", 1)
                            
                            commission_rate = 0.0010 # Piyasa Emri
                            commission_usd = margin * commission_rate
                            
                            pnl_usd = (margin * (prof / 100.0)) - commission_usd
                            net_prof = prof - (commission_rate * 100)
                            
                            port["active_margin"] = max(0.0, port["active_margin"] - margin)
                            port["balance"] += (margin + pnl_usd)
                            
                            today_str = datetime.datetime.now().date().isoformat()
                            dp = port.setdefault("daily_pnl", {})
                            dp[today_str] = dp.get(today_str, 0.0) + pnl_usd
                            port["total_pnl"] = port.setdefault("total_pnl", 0.0) + pnl_usd
                                
                            thist = port.setdefault("history", {}).setdefault(today_str, [])
                            dr_str = "(LONG)" if is_long else "(SHORT)"
                            thist.append({"symbol": f"{name} [{tf.upper()}] {dr_str}", "pnl": pnl_usd, "reason": "Gecikme (Offline)", "commission": commission_usd})
                               
                            state["margin_used"] = 0.0
                            
                            icon = "🟩" if net_prof >= 0 else "🔻"
                            sign = "+" if pnl_usd >= 0 else ""
                            
                            msg = f"──────────────\n🔌 <b>GECİKMELİ KAPANAN İŞLEM!</b>\n\n🔸 <b>{name} [{tf.upper()}] (💡 Tavsiye: {rec_lev}x)</b>\nℹ️ Uyarı: İnternet/PC kapalıyken asıl çıkış emri kaçtığı için, işlem <b>şu anki anlık fiyattan</b> realize edildi.\n🔖 Anlık Çıkış Fiyatı: {price:.4f}\n📊 Net PnL: {icon} %{net_prof:.2f}\n📉 Piyasa Komisyonu: <b>-${commission_usd:.2f}</b>\n💸 Kasa Etkisi: <b>{sign}${pnl_usd:.2f}</b>"
                            send_alarm(msg, reply_markup=keyboard)
                            
                        elif margin > 0:
                            port["active_margin"] = max(0.0, port["active_margin"] - margin)
                            port["balance"] += margin # Refunding base margin if entry price missing (Legacy open trades)
                            state["margin_used"] = 0.0
                            
                    state["last_signal"] = signal
                    
                # 2. ANLIK STATE GÜNCELLEME (HOLD)
                if signal in ["HOLD_LONG", "HOLD_SHORT"]:
                    if state.get("margin_used", 0.0) > 0.0:
                        state["last_signal"] = signal

        except Exception as e:
            print(f"Hata ({symbol}): {e}")
            
        time.sleep(1) # Yahoo Limit
        
    # SELF-HEALING: Hayalet (sızıntı) teminatı gerçek zamanlı tespit edip Nakit'e (Balance) iade et
    if "portfolio" in trade_states:
        actual_margin = sum(v.get("margin_used", 0.0) for k, v in trade_states.items() if k != "portfolio" and isinstance(v, dict))
        current_margin = trade_states["portfolio"].get("active_margin", 0.0)
        margin_diff = current_margin - actual_margin
        
        # Eğer hayalet teminat varsa, margin_diff pozitiftir. Nakite geri ekle.
        if margin_diff != 0:
            trade_states["portfolio"]["balance"] += margin_diff
            trade_states["portfolio"]["active_margin"] = actual_margin
            
    # State'i diske kaydet
    class NpEncoder(json.JSONEncoder):
        def default(self, obj):
            import numpy as np
            if isinstance(obj, np.integer): return int(obj)
            if isinstance(obj, np.floating): return float(obj)
            if isinstance(obj, np.ndarray): return obj.tolist()
            return super(NpEncoder, self).default(obj)
            
    try:
        with open(state_file, 'w') as f:
            json.dump(trade_states, f, indent=4, cls=NpEncoder)
    except Exception as e:
        print("State kaydedilemedi:", e)


def main():
    print("🤖 VIP Alarm ve Tracker Botu Başlatıldı!")
    
    import cmd_listener
    listener_thread = threading.Thread(target=cmd_listener.main, daemon=True)
    listener_thread.start()
    print("📡 Telegram komut dinleyicisi (Örn: Butonlar, /durum) arka planda entegre edildi.")
    
    last_update_id = None
    last_scan_time = 0
    
    # Başlangıçta Butonu Gruba Bırakalım
    keyboard = {
        "keyboard": [
            [{"text": "⚡ Hızlı Rapor"}, {"text": "🔬 Derin Optimizasyon"}],
            [{"text": "📊 Güncel Pozisyonlar"}],
            [{"text": "🔔 15Dk Alarmı Aç"}, {"text": "🔕 15Dk Alarmı Kapat"}]
        ],
        "resize_keyboard": True,
        "persistent": True
    }
    send_alarm("🚨 <b>VIP Alarm Sistemi Aktif!</b>\n\n🎯 <b>Yeni Pozisyon Girişleri:</b> Sadece 15-Dakikalık tam mum kapanışlarında (00, 15, 30, 45).\n🛡️ <b>Risk Yönetimi (Stop/Kâr Al):</b> Açık pozisyonlar için <b>her 1 dakikada bir!</b>\n\nAşağıdaki butonla anlık durumu sorgulayabilirsiniz.", reply_markup=keyboard)
    
    last_run_min = -1
    
    while True:
        try:
            time.sleep(1) # CPU tasarrufu
            current_min = datetime.datetime.now().minute
            
            # Her 1 dakikada bir tarar (15m katlarında İşlem AÇAR, ara dakikalarda SADECE KAPATIR)
            if current_min != last_run_min:
                run_alarm_scan()
                last_run_min = current_min
                
        except json.JSONDecodeError:
            pass
        except Exception as e:
            print(f"Polling Hatası: {e}")
            time.sleep(2)

if __name__ == "__main__":
    main()
