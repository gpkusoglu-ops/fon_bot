import urllib.request
import re
import yfinance as yf
import pandas as pd
from datetime import datetime
import dateutil.relativedelta
import json
import warnings
warnings.filterwarnings('ignore')

def get_all_us_etfs():
    print("📡 Nasdaq HTTPS Sunucusundan tüm ETF listesi çekiliyor...")
    import urllib.request
    import json
    import re
    
    toxic_keywords = ['short', 'inverse', 'bear', '2x', '3x', '-1x', '-2x', '-3x', 'ultra', 'vix', 'volatility', 'direxion daily', 'etn', 'options', 'yieldmax', 'enhance', 'enhanced', 'income strategy', 'covered call', 'synthetic']
    etf_tickers = {}
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    }
    
    try:
        url = "https://nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt"
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read().decode('utf-8').split('\n')
            
        for line in data[1:]: # Skip header
            cols = line.split('|')
            if len(cols) > 7 and cols[5] == 'Y' and cols[7] == 'N': # ETF = Y, Test = N
                sym = cols[1].strip()
                sec_name = cols[2].strip().lower()
                is_toxic = any(word in sec_name for word in toxic_keywords)
                if re.match(r'^[A-Z]+$', sym):
                    etf_tickers[sym] = {"name": sec_name, "is_toxic": is_toxic}
                    
        if etf_tickers:
            with open("nasdaq_tickers_cache.json", "w") as f:
                json.dump(etf_tickers, f)
            return etf_tickers
    except Exception as e:
        print("HTTPS Hatası:", e)
        
    import os
    if os.path.exists("nasdaq_tickers_cache.json"):
        print("Uyarı: Bağlantı kurulamadı, offline önbellekten son bilinen 5000+ liste yükleniyor...")
        with open("nasdaq_tickers_cache.json", "r") as f:
            return json.load(f)
    else:
        from etf_universe import ETF_UNIVERSE
        print("Uyarı: Önbellek de yok, lokal 200 TICKERS listesi fallback olarak kullanılıyor...")
        return {k: {"name": v, "is_toxic": False} for k, v in ETF_UNIVERSE.items()}

def update_mega_universe():
    tickers_dict = get_all_us_etfs()
    if not tickers_dict:
        print("ETF listesi boş. Çıkılıyor.")
        return
        
    tickers = list(tickers_dict.keys())
    print(f"📊 Toplam {len(tickers)} adet ETF bulundu. yfinance veri indirmesi başlatılıyor (Bu işlem 3-5 dakika sürebilir)...")
    
    end_date = datetime.now()
    start_date = end_date - dateutil.relativedelta.relativedelta(months=13)
    
    import time
    import requests
    import os
    
    BOT_TOKEN = "8776753090:AAEBPjh-fmJjoPBgErlo6LUb5utoXtzDsaw"
    CHAT_ID = "953899902"
    
    def send_telegram(text, msg_id=None):
        try:
            if msg_id:
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/editMessageText"
                requests.post(url, json={"chat_id": CHAT_ID, "message_id": msg_id, "text": text, "parse_mode": "HTML"}, timeout=5)
                return msg_id
            else:
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
                resp = requests.post(url, json={"chat_id": CHAT_ID, "text": text, "parse_mode": "HTML"}, timeout=5).json()
                return resp.get("result", {}).get("message_id")
        except:
            return None

    tg_msg_id = send_telegram(f"⏳ <b>Mega ETF Veritabanı Güncelleniyor...</b>\n\n🎯 Hedef: Bütün Amerika Borsası (Yaklaşık {len(tickers)} ETF)\nİşlem 13 aylık momentum verisini yfinance üzerinden çekiyor.")

    # 5000 ETF icin yfinance download, güvenli chunk mantığı
    print("Chunks halinde veri indiriliyor (Bu işlem yaklaşık 5-10 dakika sürebilir)...")
    df_list = []
    df_vol_list = []
    chunk_size = 200
    
    for i in range(0, len(tickers), chunk_size):
        chunk = tickers[i:i+chunk_size]
        print(f"[{i}-{i+len(chunk)}] indiriliyor...")
        
        # Sadece her 400 fon veya döngü başında update at (spam limitine takılmamak için)
        if i % 400 == 0 or i == 0:
            send_telegram(f"⏳ <b>Mega ETF Güncelleme İlerlemesi:</b>\n\n📥 İndirilen: <b>{i} / {len(tickers)}</b> ETF\n\n<i>Lütfen işlemin bitmesini bekleyin... (Veriler 13 aylık derinlikte çekildiği için vakit almaktadır)</i>", tg_msg_id)
            
        try:
            df_raw = yf.download(chunk, start=start_date, end=end_date, progress=False, threads=False, auto_adjust=False)
            if hasattr(df_raw.columns, 'levels'):
                temp_df = df_raw['Adj Close'] if 'Adj Close' in df_raw.columns else df_raw.xs('Adj Close', level=0, axis=1)
                temp_vol = df_raw['Volume'] if 'Volume' in df_raw.columns else df_raw.xs('Volume', level=0, axis=1)
            else:
                temp_df = pd.DataFrame({chunk[0]: df_raw['Adj Close']}) if 'Adj Close' in df_raw.columns else df_raw
                temp_vol = pd.DataFrame({chunk[0]: df_raw['Volume']}) if 'Volume' in df_raw.columns else pd.DataFrame()
            df_list.append(temp_df)
            df_vol_list.append(temp_vol)
        except Exception as e:
            print("Chunk hatasi:", e)
        time.sleep(1) # Rate limit korumasi
        
    if not df_list:
        print("Hic veri indirilemedi.")
        return
        
    df = pd.concat(df_list, axis=1)
    df_vol = pd.concat(df_vol_list, axis=1) if df_vol_list else pd.DataFrame()
        
    data = []
    
    print(f"⚙️ Tüm ABD Borsası ({len(tickers)} ETF) için Kantitatif Analiz Metrikleri Hesaplanıyor (1A, 3A, 6A, 1Y, Z-Skor, MaxDD, Sharpe, Beta)...")
    
    spy_series = df['SPY'].dropna().astype(float) if 'SPY' in df.columns else pd.Series(dtype=float)
    spy_returns = spy_series.pct_change().dropna() if not spy_series.empty else pd.Series(dtype=float)
    spy_var = spy_returns.var() if len(spy_returns) > 2 else None
    
    # 13 Aylık Kümülatif Her Ay Pozitif Kontrolü
    df_monthly = df.resample('M').last()
    df_monthly_ret = df_monthly.pct_change()

    valid_count = 0
    for t in tickers:
        try:
            if t not in df.columns: continue
            series = df[t].dropna()
            if len(series) < 60: continue # En az 2 aylık geçmişi olsun
            
            series = series.astype(float)
            p_now = float(series.iloc[-1])
            if p_now < 1.0: continue # Kuruşluk junk fonları at
            
            def get_ret(days_back):
                target_date = pd.to_datetime(end_date) - pd.Timedelta(days=days_back)
                past_prices = series[series.index <= target_date]
                if past_prices.empty: past_prices = series
                p_past = float(past_prices.iloc[-1])
                return ((p_now / p_past) - 1) * 100.0 if p_past > 0 else 0.0
                
            ret_1d = ((p_now / float(series.iloc[-2])) - 1.0) * 100.0 if len(series) >= 2 else 0.0
            ret_5d = ((p_now / float(series.iloc[-6])) - 1.0) * 100.0 if len(series) >= 6 else 0.0
            ret_1h = get_ret(7)
            ret_2h = get_ret(14)
            ret_3h = get_ret(21)
            ret_1m = get_ret(30)
            
            if len(series) >= 6:
                daily_returns = series.iloc[-6:].pct_change().dropna() * 100.0
                mtf_alpha_score = float(daily_returns.ewm(span=5, adjust=True).mean().iloc[-1])
            else:
                mtf_alpha_score = 0.0
            
            # Risk Metrikleri (Z-Skor ve Max Drawdown 1A)
            target_date_1m = pd.to_datetime(end_date) - pd.Timedelta(days=30)
            past_1m_prices = series[series.index >= target_date_1m]
            if len(past_1m_prices) > 2:
                roll_max = past_1m_prices.cummax()
                drawdown = (past_1m_prices / roll_max) - 1.0
                max_dd_1m = float(drawdown.min() * 100.0)
                
                mean_1m = float(past_1m_prices.mean())
                std_1m = float(past_1m_prices.std())
                z_score_1m = (p_now - mean_1m) / std_1m if std_1m > 0 else 0.0
            else:
                max_dd_1m = 0.0
                z_score_1m = 0.0
                
            # Risk Metrikleri (Z-Skor ve Max Drawdown 1Haftalık / Kısa Vade)
            target_date_1w = pd.to_datetime(end_date) - pd.Timedelta(days=7)
            past_1w_prices = series[series.index >= target_date_1w]
            if len(past_1w_prices) >= 2:
                roll_max_1w = past_1w_prices.cummax()
                drawdown_1w = (past_1w_prices / roll_max_1w) - 1.0
                max_dd_1w = float(drawdown_1w.min() * 100.0)
                
                mean_1w = float(past_1w_prices.mean())
                std_1w = float(past_1w_prices.std())
                z_score_1w = (p_now - mean_1w) / std_1w if std_1w > 0 else 0.0
            else:
                max_dd_1w = 0.0
                z_score_1w = 0.0
                
            # Sharpe & Beta
            ticker_returns = series.pct_change().dropna()
            sharpe = 0.0
            beta = 1.0
            if not ticker_returns.empty:
                mean_ret = float(ticker_returns.mean())
                std_ret = float(ticker_returns.std())
                if std_ret > 0:
                    sharpe = ((mean_ret * 252) - 0.04) / (std_ret * (252 ** 0.5))
                if spy_var is not None and not spy_returns.empty:
                    aligned = pd.concat([ticker_returns, spy_returns], axis=1).dropna()
                    if not aligned.empty and len(aligned) > 2:
                        cov = aligned.iloc[:, 0].cov(aligned.iloc[:, 1])
                        beta = float(cov / spy_var) if spy_var > 0 else 1.0
            
            # Extract Metadata Handle
            t_info = tickers_dict.get(t, {})
            # Backward compatibility guard in case legacy caches were loaded
            if isinstance(t_info, dict):
                is_toxic = t_info.get("is_toxic", False)
                sec_name = t_info.get("name", t)
            else:
                is_toxic = bool(t_info)
                sec_name = t

            # Her Ay Pozitif Kontrolü
            monthly_ret_series = df_monthly_ret[t].dropna() if t in df_monthly_ret.columns else None
            is_mutlak_13A = bool((monthly_ret_series >= 0.0).all()) if monthly_ret_series is not None and not monthly_ret_series.empty else False
                
            # Son 5 gün getirilerini liste olarak çıkar (eksikse 0 ile padding yap)
            d_rets = list(series.pct_change().dropna().tail(5) * 100.0)
            while len(d_rets) < 5: d_rets.insert(0, 0.0)
            
            # Volume Proxy
            vol_ratio = 1.0
            if t in df_vol.columns:
                vol_series = df_vol[t].dropna()
                if len(vol_series) >= 25:
                    avg_vol = float(vol_series.iloc[-25:-5].mean())
                    last_vol = float(vol_series.iloc[-5:].mean())
                    if avg_vol > 0: vol_ratio = float(last_vol / avg_vol)
                
            data.append({
                "Kod": t,
                "Ad": sec_name,
                "Fiyat": p_now,
                "1_gun": ret_1d,
                "5_gun": ret_5d,
                "1_hafta": ret_1h,
                "2_hafta": ret_2h,
                "3_hafta": ret_3h,
                "1_ay": ret_1m,
                "daily_returns_5d": d_rets,
                "z_score_1m": z_score_1m,
                "max_dd_1m": max_dd_1m,
                "z_score_1w": z_score_1w,
                "max_dd_1w": max_dd_1w,
                "mtf_alpha_score": mtf_alpha_score,
                "sharpe": sharpe,
                "beta": beta,
                "is_toxic": is_toxic,
                "is_mutlak_13A": is_mutlak_13A,
                "vol_ratio": vol_ratio
            })
            valid_count += 1
        except Exception as e:
            pass
            
    if data:
        # Puanlama / Sıralama işini burada yapmayacağız, telegram bot yapacak.
        out_data = data
    else:
        out_data = []
        
    out_payload = {
        "son_guncelleme": datetime.now().strftime('%Y-%m-%d %H:%M'),
        "taranan_etf_sayisi": len(tickers),
        "gecerli_etf_sayisi": valid_count,
        "mega_universe": out_data
    }
    
    with open("mega_etf_database.json", "w", encoding="utf-8") as f:
        json.dump(out_payload, f, ensure_ascii=False, indent=4)
        
    print(f"✅ Başarılı! Toplam {valid_count} ETF işlendi ve 'mega_etf_database.json' dosyasına kaydedildi.")
    send_telegram(f"✅ <b>Mega ETF Veritabanı Başarıyla Güncellendi!</b>\n\nBütün Amerika Borsasındaki toplam <b>{valid_count}</b> fonun 13 Aylık Momentum, Z-Skor ve MaxDD metrikleri hesaplanıp sisteme aktarıldı. Radarınız ateşlemeye hazır! 🚀", tg_msg_id)

if __name__ == "__main__":
    update_mega_universe()
