import os
import json
import yfinance as yf
import pandas as pd
from datetime import datetime
import dateutil.relativedelta
import requests
import warnings
warnings.filterwarnings('ignore')

from etf_universe import ETF_UNIVERSE as TICKERS

import re
known_underlyings = {"NVDA", "AMD", "TSLA", "AAPL", "MSFT", "META", "GOOGL", "GOOG", "AMZN", "MSTR", "COIN", "NFLX", "PLTR", "INTC", "SMCI", "ARM", "IBIT", "MARA", "NBIS", "NEBIUS", "MRVL", "WULF"}
def extract_dayanak(ad):
    if not ad: return "Belirsiz"
    ad_upper = str(ad).upper()
    
    # 1. Regex ile Şablon (Vendor) Avı:
    m = re.search(r'YIELDMAX\s+([A-Z]{2,6})\s+OPTION', ad_upper)
    if m: return m.group(1)
    m = re.search(r'DIREXION\s+DAILY\s+([A-Z\s]{2,15})\s+(?:BULL|BEAR)', ad_upper)
    if m: return m.group(1).strip()
    m = re.search(r'GRANITESHARES\s+(?:.*?LONG\s+|YIELDBOOST\s+)?([A-Z]{2,6})(?:\s+DAILY|\s+ETF)', ad_upper)
    if m: return m.group(1)
    m = re.search(r'LEVERAGE\s+SHARES\s+(?:.*?(?:LONG|SHORT)\s+)?([A-Z]{2,6})\s+DAILY', ad_upper)
    if m: return m.group(1)
    m = re.search(r'T-REX\s+(?:.*?(?:LONG|SHORT)\s+)?([A-Z]{2,8})\s+DAILY', ad_upper)
    if m: 
        val = m.group(1)
        if val == "APPLE": return "AAPL"
        elif val == "TESLA": return "TSLA"
        elif val == "MICROSOFT": return "MSFT"
        elif val == "NVIDIA": return "NVDA"
        elif val == "ALPHABET": return "GOOGL"
        return val
    m = re.search(r'KURV\s+.*?\(([A-Z]{2,6})\)', ad_upper)
    if m: return m.group(1)
    m = re.search(r'ROUNDHILL\s+([A-Z]{2,6})\s+WEEKLY', ad_upper)
    if m: return m.group(1)
    m = re.search(r'DEFIANCE\s+DAILY\s+.*?LONG\s+([A-Z]{2,6})\s+ETF', ad_upper)
    if m: return m.group(1)
    m = re.search(r'TRADR\s+(?:.*?LONG\s+)?([A-Z]{2,6})\s+DAILY', ad_upper)
    if m: return m.group(1)
    
    # 2. Hardcoded / Bilindik Devler
    for t in known_underlyings:
        if re.search(rf"\b{t}\b", ad_upper):
            return t
            
    # 3. Kategori / İsim Fallback'leri (Smarter Themes)
    if "BANK" in ad_upper or "KRE" in ad_upper or "DPST" in ad_upper or "FINANCIAL" in ad_upper: return "Endeks|Banka"
    if "SEMICONDUCTOR" in ad_upper or "CHIP" in ad_upper: return "Endeks|Çip"
    if "BIOTECH" in ad_upper or "GENOMIC" in ad_upper or "HEALTH" in ad_upper: return "Endeks|Sağlık/Biyotek"
    if "CHINA" in ad_upper or "YINN" in ad_upper or "YANG" in ad_upper: return "Endeks|Çin"
    if "EMERGING" in ad_upper or "EMOP" in ad_upper: return "Gelişen Piyasalar"
    if "GOLD" in ad_upper or "MINER" in ad_upper or "SILVER" in ad_upper: return "Endeks|Değerli Maden"
    if "BITCOIN" in ad_upper or "CRYPTO" in ad_upper or "BLOCKCHAIN" in ad_upper: return "Endeks|Kripto"
    if "DIVIDEND" in ad_upper or "YIELD" in ad_upper: return "Endeks|Yüksek Temettü"
    if "ELECTRIFICATION" in ad_upper or "ENERGY" in ad_upper or "INFRA" in ad_upper or "OIL" in ad_upper: return "Enerji/Altyapı"
    if "TECH" in ad_upper or "SOFTWARE" in ad_upper or "AI" in ad_upper: return "Yapay Zeka / Teknoloji"
    if "REAL ESTATE" in ad_upper or "REIT" in ad_upper: return "Gayrimenkul (GYO)"
    if "AGRI" in ad_upper or "FOOD" in ad_upper: return "Tarım ve Gıda"
    
    return "Endeks/Karma"

_tefas_bench_cache = {}
_tefas_bench_1w_cache = {}
_tefas_last_fetch = 0

def get_dynamic_tefas_benchmarks_1w():
    import re, os
    report_path = '/Users/alimacpc/fon/reports/latest_report.txt'
    if os.path.exists(report_path):
        try:
            with open(report_path, 'r', encoding='utf-8') as f:
                text = f.read()
            
            if "MODEL PORTFÖY (3'LÜ SEPET)" in text:
                block = text.split("MODEL PORTFÖY (3'LÜ SEPET)")[1]
                funds = []
                current_sym = None
                for line in block.split('\n'):
                    m1 = re.search(r'Seçim:</b>\s*([A-Z0-9]{3})', line)
                    if m1: current_sym = m1.group(1)
                    
                    if current_sym:
                        m2 = re.search(r'1H:\s*%([\-\+]?[\d\.]+)', line)
                        if m2:
                            funds.append((current_sym, float(m2.group(1))))
                            current_sym = None
                            
                if funds:
                    best_fund = max(funds, key=lambda x: x[1])
                    return {best_fund[0]: best_fund[1]}
        except Exception:
            pass
    return {"TLY": 4.0}

def get_dynamic_tefas_benchmarks():
    import re, os
    report_path = '/Users/alimacpc/fon/reports/latest_report.txt'
    if os.path.exists(report_path):
        try:
            with open(report_path, 'r', encoding='utf-8') as f:
                text = f.read()
            
            if "MODEL PORTFÖY (3'LÜ SEPET)" in text:
                block = text.split("MODEL PORTFÖY (3'LÜ SEPET)")[1]
                funds = []
                current_sym = None
                for line in block.split('\n'):
                    m1 = re.search(r'Seçim:</b>\s*([A-Z0-9]{3})', line)
                    if m1: current_sym = m1.group(1)
                    
                    if current_sym:
                        m2 = re.search(r'1A:\s*%([\-\+]?[\d\.]+)', line)
                        if m2:
                            funds.append((current_sym, float(m2.group(1))))
                            current_sym = None
                            
                if funds:
                    funds.sort(key=lambda x: x[1], reverse=True)
                    return {sym: val for sym, val in funds}
        except Exception:
            pass
    return {"TLY": 13.0}

def get_risk_block(r):
    try:
        sharpe = float(r.get('sharpe', 0.0))
        beta = float(r.get('beta', 1.0))
        sharpe_1w = float(r.get('sharpe_1w', 0.0))
        beta_1w = float(r.get('beta_1w', 1.0))
        mdd_1m = float(r.get('max_dd_1m', 0.0))
        z_1m = float(r.get('z_score_1m', 0.0))
        mdd_1w = float(r.get('max_dd_1w', 0.0))
        z_1w = float(r.get('z_score_1w', 0.0))
    except (ValueError, TypeError):
        sharpe, beta, sharpe_1w, beta_1w, mdd_1m, z_1m, mdd_1w, z_1w = 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0

    if sharpe_1w >= 1.5: s_c = "🌟 Harika"
    elif sharpe_1w >= 1.0: s_c = "🟢 Cazipli"
    elif sharpe_1w > 0: s_c = "🟡 Ortalama"
    else: s_c = "🔴 Zayıf Getiri"

    if beta_1w >= 2.5: b_c = "⚠️ Volatil"
    elif beta_1w >= 1.5: b_c = "⚡ Y.Risk"
    elif beta_1w >= 0.8: b_c = "🟢 Uyumlu"
    else: b_c = "🛡️ Defansif"

    def get_dd_color(mdd):
        if mdd <= -15.0: return "🩸 Riskli"
        elif mdd <= -8.0: return "⚠️ Orta"
        elif mdd <= -4.0: return "🟡 Normal"
        else: return "🛡️ Stabil"

    def get_z_color(z):
        if z >= 2.0: return "🚀 Şişkin"
        elif z >= 1.0: return "🟢 İvmeli"
        elif z >= -1.0: return "🟡 Stabil"
        elif z >= -2.0: return "💧 DipAdayı"
        else: return "🩸 Çöküş"

    mdd_1m_str = f"%{mdd_1m:.1f}" if mdd_1m <= 0 else f"%+{mdd_1m:.1f}"
    mdd_1w_str = f"%{mdd_1w:.1f}" if mdd_1w <= 0 else f"%+{mdd_1w:.1f}"
    msg = f"   ㄴ ⚖️ Risk Analizi (1Hafta ve 1Ay):\n"
    msg += f"      {sharpe_1w:.2f} (1A: {sharpe:.2f}) (Sharpe) {s_c}\n"
    msg += f"      {beta_1w:.2f} (1A: {beta:.2f}) (Beta) {b_c}\n"
    msg += f"      {mdd_1w_str} (1A: {mdd_1m_str}) (Çöküş) {get_dd_color(mdd_1w)}\n"
    msg += f"      {z_1w:.2f} (1A: {z_1m:.2f}) (Z-Skor) {get_z_color(z_1w)}\n"
    
    return msg

def fetch_and_score_etfs():
    import json
    import os
    import re
    data = []
    
    use_mega = False
    if os.path.exists("mega_etf_database.json"):
        try:
            with open("mega_etf_database.json", "r", encoding="utf-8") as f:
                mega_json = json.load(f)
            mega_data = mega_json.get("mega_universe", [])
            if len(mega_data) > 100:
                print(f"🚀 MEGA UNIVERSE {len(mega_data)} ETF lokal JSON önbelleğinden hızlıca yükleniyor...")
                for row in mega_data:
                    ret_1h = float(row.get("1_hafta", 0.0))
                    ret_2h = float(row.get("2_hafta", 0.0))
                    ret_3h = float(row.get("3_hafta", 0.0))
                    ret_1m = float(row.get("1_ay", 0.0))
                    row["1_gun"] = float(row.get("1_gun", 0.0))
                    row["5_gun"] = float(row.get("5_gun", 0.0))
                    row["mtf_alpha_score"] = float(row.get("mtf_alpha_score", 0.0))
                    row["sharpe"] = float(row.get("sharpe", 0.0))
                    row["beta"] = float(row.get("beta", 1.0))
                    row["sharpe_1w"] = float(row.get("sharpe_1w", 0.0))
                    row["beta_1w"] = float(row.get("beta_1w", 1.0))
                    row["is_toxic"] = row.get("is_toxic", False)
                    row["is_mutlak_13A"] = row.get("is_mutlak_13A", False)
                    row["is_mutlak"] = (row["is_mutlak_13A"] or row["is_toxic"]) and (ret_1h >= 0.0) and (ret_2h >= 0.0) and (ret_3h >= 0.0) and (ret_1m >= 0.0)
                    if "Ad" not in row or not row["Ad"]:
                        row["Ad"] = TICKERS.get(row.get("Kod", ""), row.get("Kod", "Bilinmiyor"))
                
                df_res = pd.DataFrame(mega_data)
                # ABSURD REVERSE SPLIT KORUMASI: Bir fonun günlük gerçek değişimi kolay kolay %300'ü aşamaz.
                df_res = df_res[(df_res['1_gun'] <= 300) & (df_res['1_hafta'] <= 600)].reset_index(drop=True)
                use_mega = True
        except Exception as e:

            print("Mega JSON okuma hatasi:", e)
            
    if not use_mega:
        end_date = datetime.now()
        start_date = end_date - dateutil.relativedelta.relativedelta(months=13)
        
        print(f"📡 Yahoo Finance'ten {len(TICKERS)} ABD ETF'i çekiliyor...")
        
        try:
            df_raw = yf.download(list(TICKERS.keys()), start=start_date, end=end_date, progress=False, auto_adjust=False)
            if hasattr(df_raw.columns, 'levels'):
                df = df_raw['Adj Close'] if 'Adj Close' in df_raw.columns else df_raw.xs('Adj Close', level=0, axis=1)
                df_vol = df_raw['Volume'] if 'Volume' in df_raw.columns else df_raw.xs('Volume', level=0, axis=1)
            else:
                df = pd.DataFrame({list(TICKERS.keys())[0]: df_raw['Adj Close']}) if 'Adj Close' in df_raw.columns else df_raw
                df_vol = pd.DataFrame({list(TICKERS.keys())[0]: df_raw['Volume']}) if 'Volume' in df_raw.columns else pd.DataFrame()
        except Exception as e:

            print(f"Hata: Veri çekilemedi: {e}")
            return pd.DataFrame()
        
        df = df.ffill()
        
        df_returns = df.pct_change().dropna()
        df_returns_1m = df_returns.iloc[-21:]
        df_returns_1w = df_returns.iloc[-5:]
        spy_returns = df_returns['SPY'] if 'SPY' in df_returns.columns else None
        spy_returns_1m = df_returns_1m['SPY'] if 'SPY' in df_returns_1m.columns else None
        spy_returns_1w = df_returns_1w['SPY'] if 'SPY' in df_returns_1w.columns else None
        spy_var = spy_returns.var() if spy_returns is not None else None
        spy_var_1m = spy_returns_1m.var() if spy_returns_1m is not None else None
        spy_var_1w = spy_returns_1w.var() if spy_returns_1w is not None else None
        
        df_monthly = df.resample('M').last()
        df_monthly_ret = df_monthly.pct_change()
        
        for ticker in df.columns:
            try:
                series = df[ticker].dropna()
                if len(series) < 60: continue
                
                p_now = float(series.iloc[-1])
                if p_now < 5.0: continue
                
                # ABSURD REVERSE SPLIT KORUMASI: Bir borsa fonunun günlük gerçek değişimi kolay kolay %300'ü aşamaz.
                # Ayrıca 1 haftalık %600 üzeri değişimler de veri hatasıdır.
                def get_ret(tdays_back):
                    # İşlem günü (Trading Day) endeksli getiri hesaplama (1 Hafta = 5 İşlem Günü)
                    idx = -(tdays_back + 1)
                    if len(series) < abs(idx):
                        p_past = float(series.iloc[0])
                    else:
                        p_past = float(series.iloc[idx])
                    return ((p_now / p_past) - 1) * 100.0 if p_past > 0 else 0.0
                    
                ret_1d = get_ret(1)    # Son 1 İşlem Günü
                ret_5d = get_ret(5)    # Son 5 İşlem Günü
                ret_1h = get_ret(5)    # 1 Hafta = Son 5 İşlem Günü
                ret_2h = get_ret(10)   # 2 Hafta = Son 10 İşlem Günü
                ret_3h = get_ret(15)   # 3 Hafta = Son 15 İşlem Günü
                ret_1m = get_ret(21)   # 1 Ay = Son 21 İşlem Günü
                
                if len(series) >= 6:
                    daily_returns = series.iloc[-6:].pct_change().dropna() * 100.0
                    mtf_alpha_score = float(daily_returns.ewm(span=5, adjust=True).mean().iloc[-1])
                else:
                    mtf_alpha_score = 0.0
                
                # Risk Metrikleri (Z-Skor ve Max Drawdown 1A) - Son 21 İşlem Gününe göre revize edildi
                past_1m_prices = series.iloc[-22:] if len(series) >= 22 else series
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
                
                ticker_returns_1m = df_returns_1m[ticker] if ticker in df_returns_1m.columns else None
                sharpe = 0.0
                beta = 1.0
                if ticker_returns_1m is not None and not ticker_returns_1m.empty:
                    mean_ret = float(ticker_returns_1m.mean())
                    std_ret = float(ticker_returns_1m.std())
                    if std_ret > 0:
                        sharpe = ((mean_ret * 252) - 0.04) / (std_ret * (252 ** 0.5))
                    if spy_returns_1m is not None and spy_var_1m is not None and spy_var_1m > 0:
                        cov = ticker_returns_1m.cov(spy_returns_1m)
                        beta = float(cov / spy_var_1m)

                ticker_returns_1w = df_returns_1w[ticker] if ticker in df_returns_1w.columns else None
                sharpe_1w = 0.0
                beta_1w = 1.0
                if ticker_returns_1w is not None and not ticker_returns_1w.empty:
                    mean_ret_1w = float(ticker_returns_1w.mean())
                    std_ret_1w = float(ticker_returns_1w.std())
                    if std_ret_1w > 0:
                        sharpe_1w = ((mean_ret_1w * 252) - 0.04) / (std_ret_1w * (252 ** 0.5))
                    if spy_returns_1w is not None and spy_var_1w is not None and spy_var_1w > 0:
                        cov_1w = ticker_returns_1w.cov(spy_returns_1w)
                        beta_1w = float(cov_1w / spy_var_1w)
                
                toxic_keywords = ['short', 'inverse', 'bear', '2x', '3x', '-1x', '-2x', '-3x', 'ultra', 'vix', 'volatility', 'direxion daily']
                sec_name = TICKERS.get(ticker, "").lower()
                is_toxic = any(word in sec_name for word in toxic_keywords)
                
                emtia_keywords = ['oil', 'crude', 'gas', 'gold', 'silver', 'agri', 'commodity', 'metals', 'copper', 'uranium', 'miner', 'energy']
                is_emtia = any(word in sec_name for word in emtia_keywords)
                
                monthly_ret_series = df_monthly_ret[ticker].dropna() if ticker in df_monthly_ret.columns else None
                is_mutlak_13A = bool((monthly_ret_series >= 0.0).all()) if monthly_ret_series is not None and not monthly_ret_series.empty else False
                
                # 🛑 MUTLAK GETİRİ ŞARTI: Emtia/Hammadde yasak. Risk Filtreleri uygulanır.
                is_mutlak = (is_mutlak_13A or is_toxic) and (not is_emtia) and (ret_1h >= 0.0) and (ret_2h >= 0.0) and (ret_3h >= 0.0) and (ret_1m >= 0.0)
                
                if is_mutlak:
                    # Stres Testi
                    if sharpe < 0.3 or max_dd_1m < -15.0 or z_score_1m > 2.5 or beta > 2.5:
                        is_mutlak = False
                    
                    # Son 2 gün izole ve kümülatif negatif olmama kuralı
                    if 'daily_returns' in locals() and len(daily_returns) >= 2:
                        d4 = float(daily_returns.iloc[-2])
                        d5 = float(daily_returns.iloc[-1])
                        if d4 < 0.0 or d5 < 0.0:
                            is_mutlak = False
                
                vol_ratio = 1.0
                if 'df_vol' in locals() and ticker in df_vol.columns:
                    vol_series = df_vol[ticker].dropna()
                    if len(vol_series) >= 25:
                        avg_vol = float(vol_series.iloc[-25:-5].mean())
                        last_vol = float(vol_series.iloc[-5:].mean())
                        if avg_vol > 0: vol_ratio = float(last_vol / avg_vol)
                
                data.append({
                    "Kod": ticker,
                    "Ad": TICKERS.get(ticker, "Bilinmiyor"),
                    "Fiyat": p_now,
                    "is_toxic": is_toxic,
                    "1_hafta": ret_1h,
                    "2_hafta": ret_2h,
                    "3_hafta": ret_3h,
                    "1_ay": ret_1m,
                    "max_dd_1m": max_dd_1m,
                    "z_score_1m": z_score_1m,
                    "is_mutlak": is_mutlak,
                    "1_gun": ret_1d,
                    "5_gun": ret_5d,
                    "mtf_alpha_score": mtf_alpha_score,
                    "sharpe": sharpe,
                    "beta": beta,
                    "sharpe_1w": sharpe_1w,
                    "beta_1w": beta_1w,
                    "vol_ratio": vol_ratio,
                    "is_mutlak_13A": is_mutlak_13A
                })
            except Exception as e:

                pass
                
        df_res = pd.DataFrame(data)
    if df_res.empty:
        return df_res
        
    categories = []
    benchmarks = []
    for ad in df_res['Ad']:
        ad_lower = str(ad).lower()
        if 'oil' in ad_lower or 'crude' in ad_lower or 'wti' in ad_lower: b = 'USO'; c = 'Petrol (WTI)'
        elif 'brent' in ad_lower: b = 'BNO'; c = 'Petrol (Brent)'
        elif 'energy' in ad_lower or 'gas' in ad_lower: b = 'XLE'; c = 'Enerji'
        elif 'gold' in ad_lower: b = 'GLD'; c = 'Altın'
        elif 'silver' in ad_lower: b = 'SLV'; c = 'Gümüş'
        elif 'crypto' in ad_lower or 'bitcoin' in ad_lower or 'blockchain' in ad_lower: b = 'IBIT'; c = 'Kripto (Bitcoin)'
        elif 'tech' in ad_lower or 'software' in ad_lower or 'cyber' in ad_lower: b = 'XLK'; c = 'Teknoloji'
        elif 'semi' in ad_lower or 'chip' in ad_lower: b = 'SMH'; c = 'Yarı İletken'
        elif 'bio' in ad_lower or 'genom' in ad_lower: b = 'XBI'; c = 'Biyoteknoloji'
        elif 'health' in ad_lower or 'med' in ad_lower: b = 'XLV'; c = 'Sağlık'
        elif 'finan' in ad_lower or 'bank' in ad_lower: b = 'XLF'; c = 'Banka/Finans'
        elif 'estate' in ad_lower or 'reit' in ad_lower: b = 'VNQ'; c = 'Gayrimenkul'
        elif 'agri' in ad_lower or 'food' in ad_lower: b = 'DBA'; c = 'Tarım'
        elif 'commodit' in ad_lower or 'metals' in ad_lower or 'miner' in ad_lower: b = 'DBC'; c = 'Emtia (Geniş)'
        elif 'transport' in ad_lower or 'industr' in ad_lower or 'aero' in ad_lower or 'shipping' in ad_lower: b = 'XLI'; c = 'Endüstri'
        elif 'consum' in ad_lower or 'retail' in ad_lower or 'auto' in ad_lower: b = 'XLY'; c = 'Tüketim'
        elif 'dividend' in ad_lower or 'income' in ad_lower or 'yield' in ad_lower or 'value' in ad_lower: b = 'SCHD'; c = 'Temettü / Değer'
        elif 'bond' in ad_lower or 'treasury' in ad_lower or 'fixed income' in ad_lower or 't-bill' in ad_lower: b = 'TLT'; c = 'Hazine / Tahvil'
        elif 'emerging' in ad_lower or 'china' in ad_lower or 'india' in ad_lower or 'brazil' in ad_lower or 'taiwan' in ad_lower or 'korea' in ad_lower or 'mexico' in ad_lower: b = 'VWO'; c = 'Gelişen Piyasalar'
        elif 'europe' in ad_lower or 'japan' in ad_lower or 'australia' in ad_lower or 'germany' in ad_lower or 'france' in ad_lower or 'international' in ad_lower or 'msci' in ad_lower or 'global x' in ad_lower or 'developed' in ad_lower or 'ex-us' in ad_lower: b = 'VEA'; c = 'Gelişmiş Dış Piyasalar'
        elif 'dow jones' in ad_lower or 'dow' in ad_lower: b = 'DIA'; c = 'Dow Jones'
        elif 'nasdaq' in ad_lower or 'ndx' in ad_lower: b = 'QQQ'; c = 'Nasdaq 100'
        elif 'russell' in ad_lower or 'small cap' in ad_lower: b = 'IWM'; c = 'Russell 2000'
        else: b = 'SPY'; c = 'S&P 500'
        categories.append(c)
        benchmarks.append(b)
        
    df_res['Category'] = categories
    df_res['Benchmark'] = benchmarks

    def safe_get_daily(x, idx):
        if isinstance(x, list) and len(x) == 5: return float(x[idx])
        return -9999.0
        
    df_res['day1_ret'] = df_res['daily_returns_5d'].apply(lambda x: safe_get_daily(x, 0))
    df_res['day2_ret'] = df_res['daily_returns_5d'].apply(lambda x: safe_get_daily(x, 1))
    df_res['day3_ret'] = df_res['daily_returns_5d'].apply(lambda x: safe_get_daily(x, 2))
    df_res['day4_ret'] = df_res['daily_returns_5d'].apply(lambda x: safe_get_daily(x, 3))
    df_res['day5_ret'] = df_res['daily_returns_5d'].apply(lambda x: safe_get_daily(x, 4))
    
    import numpy as np
    df_res['day1_rank'] = df_res['day1_ret'].replace(-9999.0, np.nan).rank(ascending=False, method='min')
    df_res['day2_rank'] = df_res['day2_ret'].replace(-9999.0, np.nan).rank(ascending=False, method='min')
    df_res['day3_rank'] = df_res['day3_ret'].replace(-9999.0, np.nan).rank(ascending=False, method='min')
    df_res['day4_rank'] = df_res['day4_ret'].replace(-9999.0, np.nan).rank(ascending=False, method='min')
    df_res['day5_rank'] = df_res['day5_ret'].replace(-9999.0, np.nan).rank(ascending=False, method='min')

    # EMA Yerine Sıralama Puanları Toplamı (Düşük = İyi)
    df_res['mtf_alpha_score'] = df_res[['day1_rank', 'day2_rank', 'day3_rank', 'day4_rank', 'day5_rank']].sum(axis=1)

    df_res['Sira_Genel_1G'] = df_res['1_gun'].rank(ascending=False, method='min')
    df_res['Sira_KendiTuru_1G'] = df_res.groupby('Category')['1_gun'].rank(ascending=False, method='min')
    df_res['Sira_Genel_5G'] = df_res['5_gun'].rank(ascending=False, method='min')
    df_res['Sira_KendiTuru_5G'] = df_res.groupby('Category')['5_gun'].rank(ascending=False, method='min')
    df_res['Kategori_Toplam'] = df_res.groupby('Category')['Kod'].transform('count')
    df_res['Genel_Toplam'] = len(df_res)
        
    def to_iso(r_cum, r_prev):
        return (((1 + (r_cum / 100.0)) / (1 + (r_prev / 100.0))) - 1) * 100.0

    df_res['1_hafta_izo'] = df_res['1_hafta']
    df_res['2_hafta_izo'] = to_iso(df_res['2_hafta'], df_res['1_hafta'])
    df_res['3_hafta_izo'] = to_iso(df_res['3_hafta'], df_res['2_hafta'])
    df_res['4_hafta_izo'] = to_iso(df_res['1_ay'], df_res['3_hafta'])

    frames = ['1_hafta_izo', '2_hafta_izo', '3_hafta_izo', '4_hafta_izo']
    for f in frames:
        df_res[f"{f}_rank"] = df_res[f].rank(method='min', ascending=False)
    
    # Düşük Puan = Momentum Lideri
    df_res['Haftalik Puan'] = df_res[[f"{f}_rank" for f in frames]].sum(axis=1)
    
    df_res['Haftalik_Master_Sira'] = df_res['Haftalik Puan'].rank(method='min', ascending=True)
    df_res['Gunluk_Master_Sira'] = df_res['mtf_alpha_score'].rank(method='min', ascending=True)
    
    df_res['Toplam Puan'] = df_res['Haftalik_Master_Sira'] + df_res['Gunluk_Master_Sira']
    
    # Piyasa botu için eski 100 üzerinden Puanlama formatı (Geriye Dönük Uyumluluk)
    max_olasi_puan = len(df_res) * 2
    df_res['Puan Skoru'] = 100.0 - ((df_res['Toplam Puan'] - 2) / max_olasi_puan) * 100.0
    
    # Toplam Puan ne kadar küçükse O kadar İyidir (Sıra toplamı olduğu için)
    df_res = df_res.sort_values(by="Toplam Puan", ascending=True).reset_index(drop=True)
    return df_res

def format_mutlak_message(df_mutlak, df_elenen):
    import pandas as pd
    now_str = datetime.now().strftime('%Y-%m-%d')
    msg = f"📅 <b>ABD ETF Analiz Raporu - {now_str}</b>\n\n"
    msg += "🤖 <b>Yatırım Koçu:</b> Sana yüklediğim dosyaları ve piyasanın nabzını bir Kıdemli Portföy Yöneticisi gözüyle analiz ettim. Sadece rakamları değil, paranın kalitesini, riskin ısısını ve senin aksiyon planını konuşacağız.\n\n"
    
    combined_df = pd.concat([df_mutlak, df_elenen]) if not df_mutlak.empty and not df_elenen.empty else df_mutlak if not df_mutlak.empty else df_elenen
    if not combined_df.empty:
        combined_df = combined_df.sort_values(by="Toplam Puan", ascending=True).reset_index(drop=True)
    
    msg += "🏆 <b>GÜNLÜK MASTER + HAFTALIK MASTER KARMA SIRALAMASI</b>\n"
    msg += "<i>Puan = Tüm Günlüklerin Sırasi + Tüm Haftalıkların Sırasının Toplamı (Düşük = Karma Momentum Lideri)</i>\n\n"
    

    if 'mtf_alpha_score' in combined_df.columns:
        mtf_df = combined_df.sort_values(by="mtf_alpha_score", ascending=False).head(3)
        if not mtf_df.empty:
            msg += "👑 <b>MTF ALPHA & EMA MOMENTUM LİDERLERİ (1G-5G)</b>\n"
            msg += "<i>Heikin Ashi İvmesiyle Benchmarks'ı Ezenler</i>\n"
            for _, r in mtf_df.iterrows():
                icon = "🔥" if r['mtf_alpha_score'] < 1000 else "⚡"
                if isinstance(r.get('daily_returns_5d'), list):
                    d_strs = []
                    for i, dv in enumerate(r['daily_returns_5d'], 1):
                        v_s = f"%+{dv:.1f}" if dv > 0 else f"%{dv:.1f}"
                        rk = r.get(f'day{i}_rank')
                        rk_s = f" (#{int(rk)})" if pd.notna(rk) else ""
                        ic = "🟩" if dv > 0 else ("🟥" if dv < 0 else "⬛")
                        d_strs.append(f"{i}G:{v_s}{rk_s}{ic}")
                    d_final = " | ".join(d_strs)
                else:
                    m1g = "🟩" if r.get('1_gun',0) > 0 else ("🟥" if r.get('1_gun',0) < 0 else "⬛️")
                    m5g = "🟩" if r.get('5_gun',0) > 0 else ("🟥" if r.get('5_gun',0) < 0 else "⬛️")
                    d_final = f"1G: %{r.get('1_gun',0):.1f} {m1g} | 5G: %{r.get('5_gun',0):.1f} {m5g}"
                
                msg += f"▪️ <b>{r['Kod']}</b> ➡️ Puan: {int(r['mtf_alpha_score'])} {icon} | {d_final}\n"
            msg += "\n"
    
    if df_mutlak.empty:
        msg += "⚠️ <b>MAALESEF, HİÇBİR FON MUTLAK GETİRİ (KAYIPSIZLIK) ŞARTINI GEÇEMEDİ.</b>\n(Makro Trend: Nakit/Güvenli Liman pozisyonu önerilir)\n\n"
        
        df_elenen_sorted = df_elenen.sort_values(by="1_ay", ascending=False)
        if not df_elenen_sorted.empty:
            msg += "📌 <b>İZLEME LİSTESİ (Pusu / Takip):</b>\n"
            for idx, row in df_elenen_sorted.head(3).iterrows():

                sira_str = f"1.Hft:#{int(row['1_hafta_izo_rank'])}(%{row['1_hafta_izo']:.1f}), 2.Hft:#{int(row['2_hafta_izo_rank'])}(%{row['2_hafta_izo']:.1f}), 3.Hft:#{int(row['3_hafta_izo_rank'])}(%{row['3_hafta_izo']:.1f}), 4.Hft:#{int(row['4_hafta_izo_rank'])}(%{row['4_hafta_izo']:.1f})"
                h_m = int(row.get('Haftalik_Master_Sira', 0))
                g_m = int(row.get('Gunluk_Master_Sira', 0))
                msg += f"❌ 🔹 {row['Kod']} | Puan: {int(row['Toplam Puan'])} (Günlük Sıra: #{g_m} + Haftalık Sıra: #{h_m})\n   ㄴ Haftalık Rütbeleri: {sira_str}\n"
                msg += "   ㄴ ❌ Elenme: Son 1 yılda eksi (-) getiri üretti.\n"
            msg += "\n"
        final_funds = []
    else:
        top3_mutlak_kod = df_mutlak.head(3)['Kod'].tolist()
        
        top_n = min(4, len(combined_df))
        msg += f"📌 <b>GENEL MOMENTUM SIRALAMASI (İlk {top_n}):</b>\n"
        
        for idx in range(top_n):
            row = combined_df.iloc[idx]

            puan = int(row['Toplam Puan'])
            kod = row['Kod']
            ad_format = str(row['Ad'])[:20].strip()
            if ad_format.count('(') > ad_format.count(')'): ad_format += ')'
            
            h_m = int(row.get('Haftalik_Master_Sira', 0))
            g_m = int(row.get('Gunluk_Master_Sira', 0))
            sira_str = f"1.Hft:#{int(row['1_hafta_izo_rank'])}(%{row['1_hafta_izo']:.1f}), 2.Hft:#{int(row['2_hafta_izo_rank'])}(%{row['2_hafta_izo']:.1f}), 3.Hft:#{int(row['3_hafta_izo_rank'])}(%{row['3_hafta_izo']:.1f}), 4.Hft:#{int(row['4_hafta_izo_rank'])}(%{row['4_hafta_izo']:.1f})"
            msg += f"{idx+1}. 🔹 <b>{kod} ({ad_format})</b> | Puan: {puan} (Günlük Sıra: #{g_m} + Haftalık Sıra: #{h_m})\n   ㄴ Haftalık Rütbeleri: {sira_str}\n"
            
            if kod in top3_mutlak_kod:
                continue # No error message, just print fund later in details
            else:
                # Neden alinmadi?
                is_mutlak_val = bool(row['is_mutlak'])
                if not is_mutlak_val:
                    msg += "   ㄴ ❌ Elenme: Kayıpsız getiri kuralına (Son 13 aydır) veya kısa vade kriz korumasına uymadı.\n"
                else:
                    msg += "   ㄴ ❌ Elenme: Puan sıralamasında liderlerin gerisinde kaldı.\n"
        msg += "\n"
        
        # Ağırlık / Tahsisat Hesaplama (Risk Parity & Inverse Puan)
        top3_df = df_mutlak.head(3)
        if not top3_df.empty:
            weights = []
            total_inv_risk = 0.0
            for _, row in top3_df.iterrows():
                risk = abs(row['max_dd_1m'])
                if risk < 0.5: risk = 0.5
                puan_carpan = max(1, int(row['Toplam Puan']))
                inv_risk = 1.0 / (risk * puan_carpan)
                weights.append(inv_risk)
                total_inv_risk += inv_risk
                
            weight_pcts = [(w / total_inv_risk) * 100.0 for w in weights]
            
            msg += "⚖️ <b>Tahsisat Planı (Dağıtım Sonrası Net Ağırlıklar):</b>\n"
            for i, (_, row) in enumerate(top3_df.iterrows()):
                kod = row['Kod']
                ad_fmt = str(row['Ad'])[:20].strip()
                if ad_fmt.count('(') > ad_fmt.count(')'): ad_fmt += ')'
                msg += f"▪️ <b>%{weight_pcts[i]:.1f} {kod}</b> ({ad_fmt})\n"
            msg += "\n"
        
        msg += f"💼 <b>MODEL PORTFÖY ({len(top3_df)}'Lİ SEPET) DETAYLI ANALİZİ</b>\n"
        msg += "🛡 <b>MAKRO TREND FİLTRESİ:</b> Risk profilinize uygun olarak tasarlanmış defansif ağırlıklı portföy.\n\n"
        
        final_funds = [row for _, row in df_mutlak.head(3).iterrows()]
        
        for idx, row in enumerate(final_funds):
            ad = str(row.get('Ad', ''))[:20]
            m1 = f"%{row['1_hafta']:.2f}"
            m3 = f"%{row['2_hafta']:.2f}"
            m6 = f"%{row['3_hafta']:.2f}"
            y1 = f"%{row['1_ay']:.2f}"
            
            d1_val = float(row.get('1_gun', 0))
            d5_val = float(row.get('5_gun', 0))
            m_alf = float(row.get('mtf_alpha_score', 0))
            
            m1g_det = "🟩" if d1_val > 0 else ("🟥" if d1_val < 0 else "⬛️")
            m5g_det = "🟩" if d5_val > 0 else ("🟥" if d5_val < 0 else "⬛️")
            fark_1h = float(row['1_hafta']) - 1.0  # Haftalık risksiz tahmini
            fark_1a = float(row['1_ay']) - 4.0   # Aylık risksiz tahmini
            kiyas_1h = "🟢 Yendi" if fark_1h > 0 else "🔴 Yenildi"
            kiyas_1a = "🟢 Yendi" if fark_1a > 0 else "🔴 Yenildi"
            f_1h_str = f"%+{fark_1h:.2f}" if fark_1h > 0 else f"%{fark_1h:.2f}"
            f_1a_str = f"%+{fark_1a:.2f}" if fark_1a > 0 else f"%{fark_1a:.2f}"

            mdd = float(row['max_dd_1m'])
            mdd_icon = "🟢 (Düşük Risk)" if mdd > -5.0 else "🔸 (Orta Risk)" if mdd > -12.0 else "🔴 (Yüksek Risk)"
            
            z = float(row['z_score_1m'])
            if z > 2.0:
                isi_str = "🔴 Aşırı Isınmış (Zirve)"
                aksiyon = "⚠️ Kâr satışı düşünülebilir. Yeni maliyetlenme riskli."
            elif z > 1.0:
                isi_str = "🟡 Isınıyor"
                aksiyon = "⚖️ Temkinli/Kademeli alım denenebilir."
            elif z < -1.0:
                isi_str = "🔵 Soğuk/Dipten Dönüş"
                aksiyon = "🏹 Fırsat bölgesi olabilir (Dipten dönüş)."
            else:
                isi_str = "🟢 Normal/Dengeli"
                aksiyon = "✅ Kademeli alım için uygun bölge."
                
            ret1m = float(row['1_hafta'])
            ret1m = float(row['1_hafta'])
            beats = []
            
            dyn_bench_1w = get_dynamic_tefas_benchmarks_1w()
            if dyn_bench_1w:
                for sym, val in dyn_bench_1w.items():
                    if ret1m > val: beats.append(sym)
                    
            tefas_str = ""
            if len(beats) > 0 and len(beats) == len(dyn_bench_1w): 
                tefas_str = f"🔥 TEFAS Bükücü: Tüm liderler ({', '.join(beats)}) aşıldı!"
            elif len(beats) > 0: 
                tefas_str = f"⚡ TEFAS Kıyası: Sadece {', '.join(beats)} fonlarını yendi."
            else: 
                tefas_str = "🐢 TEFAS Kıyası: Yerli liderlerin gerisinde."

            # Construct TEFAS visually matched string
            ad_lower = str(row['Ad']).lower()
            if 'oil' in ad_lower or 'crude' in ad_lower: dayanak_str = 'Ham Petrol (WTI/Brent)'
            elif 'energy' in ad_lower or 'gas' in ad_lower: dayanak_str = 'Ağır Enerji / Doğalgaz'
            elif 'gold' in ad_lower: dayanak_str = 'Fiziki Altın / Madencilik'
            elif 'silver' in ad_lower: dayanak_str = 'Fiziki Gümüş / Madencilik'
            elif 'tech' in ad_lower or 'software' in ad_lower: dayanak_str = 'Yüksek Teknoloji (IT)'
            elif 'semi' in ad_lower or 'chip' in ad_lower: dayanak_str = 'Yarı İletken Sektörü'
            elif 'bio' in ad_lower or 'genomic' in ad_lower: dayanak_str = 'Biyoteknoloji Endüstrisi'
            elif 'health' in ad_lower or 'medical' in ad_lower: dayanak_str = 'Sağlık Sektörü (Geniş)'
            elif 'fin' in ad_lower or 'bank' in ad_lower: dayanak_str = 'Banka ve Finans'
            elif 'real estate' in ad_lower or 'reit' in ad_lower: dayanak_str = 'Gayrimenkul (GYO)'
            elif 'agri' in ad_lower or 'food' in ad_lower: dayanak_str = 'Tarım ve Gıda'
            elif 'commodity' in ad_lower or 'metals' in ad_lower: dayanak_str = 'Emtia Sepeti / Maden'
            elif 'shipping' in ad_lower or 'tanker' in ad_lower: dayanak_str = 'Deniz Nakliyat / Lojistik'
            elif 'dividend' in ad_lower or 'yield' in ad_lower: dayanak_str = 'Yüksek Temettü Endeksi'
            else: dayanak_str = 'Tematik ABD Endeksi'

            korel_cat = row.get('Category', 'Bilinmiyor')
            korel_str = f"🔗 {korel_cat}"
            
            puan = int(row.get('Toplam Puan', 0))
            h_m = int(row.get('Haftalik_Master_Sira', 0))
            g_m = int(row.get('Gunluk_Master_Sira', 0))
            t_str = " ☢️ (Toksik / Kaldıraçlı)" if row.get('is_toxic', False) else ""
            msg += f"🔹 <b>{idx+1}. {row['Kod']}</b>{t_str} ({dayanak_str} | {korel_str} |\nKarma Puan: {puan} (Günlük S: #{g_m} + Haftalık S: #{h_m}))\n"
            
            alf = float(row.get('mtf_alpha_score', 0.0))
            if isinstance(row.get('daily_returns_5d'), list):
                import pandas as pd
                d_strs = []
                for i, dv in enumerate(row['daily_returns_5d'], 1):
                    v_s = f"🟢%{dv:.1f}" if dv > 0 else (f"🔴%{abs(dv):.1f}" if dv < 0 else f"⚪️%0.0")
                    rk = row.get(f'day{i}_rank')
                    rk_s = f" ({int(rk)})" if pd.notna(rk) else ""
                    d_strs.append(f"{i}G:{v_s}{rk_s}")
                msg += f"   ㄴ 📅 Günlük Akış (Master Sıra: #{g_m} | Raw Puan: {alf:.0f})\n"
                msg += f"      " + "\n      ".join(d_strs) + "\n"
            
            w1_pct = float(row.get('1_hafta_izo', 0))
            w2_pct = float(row.get('2_hafta_izo', 0))
            w3_pct = float(row.get('3_hafta_izo', 0))
            w4_pct = float(row.get('4_hafta_izo', 0))
            
            w1_s = f"🟢%{w1_pct:.1f}" if w1_pct > 0 else (f"🔴%{abs(w1_pct):.1f}" if w1_pct < 0 else f"⚪️%0.0")
            w2_s = f"🟢%{w2_pct:.1f}" if w2_pct > 0 else (f"🔴%{abs(w2_pct):.1f}" if w2_pct < 0 else f"⚪️%0.0")
            w3_s = f"🟢%{w3_pct:.1f}" if w3_pct > 0 else (f"🔴%{abs(w3_pct):.1f}" if w3_pct < 0 else f"⚪️%0.0")
            w4_s = f"🟢%{w4_pct:.1f}" if w4_pct > 0 else (f"🔴%{abs(w4_pct):.1f}" if w4_pct < 0 else f"⚪️%0.0")

            r1 = int(row.get('1_hafta_izo_rank', 0))
            r2 = int(row.get('2_hafta_izo_rank', 0))
            r3 = int(row.get('3_hafta_izo_rank', 0))
            r4 = int(row.get('4_hafta_izo_rank', 0))
            
            h_raw = int(row.get('Haftalik Puan', 0))
            msg += f"   ㄴ 🏆 İzole Sıra (Master Sıra: #{h_m} | Raw Puan: {h_raw})\n"
            msg += f"      1.H:{w1_s} ({r1})\n      2.H:{w2_s} ({r2})\n      3.H:{w3_s} ({r3})\n      4.H:{w4_s} ({r4})\n"

            msg += f"   ㄴ 🔗 Korelasyon: {korel_str}\n"
            
            msg += get_risk_block(row)
            
            msg += f"   ㄴ 📝 Aksiyon: {aksiyon.replace(' (Kâr beyana tabi)','').replace('💡 Aksiyon Planı: ','').replace('⚖️ ','').replace('⚠️ ','').replace('✅ ','').replace('🏹 ','').strip()} (Kâr beyana tabi)\n\n"
            

    analiz_id = datetime.now().strftime('%Y%m%d-%H%M')
    taranan = len(df_mutlak) + len(df_elenen)
    filtrelenen_sayi = 5093 - taranan if taranan > 2000 else len(TICKERS) - taranan
    msg += f"───────────────\n"
    msg += f"💡 <b>Piyasa:</b> ABD (NYSE/NASDAQ) | 📎 <b>ID:</b> #{analiz_id} | <b>ETF:</b> {taranan} ({filtrelenen_sayi} Junk Elendi)\n"
    msg += f"⚠️ Kantitatif Skor Modeli. Limit emir önerilir."
    return msg

def format_piyasa_message(df_res, toxic_filter=True):
    import json
    if df_res.empty:
        return "⚠️ ETF verileri çekilirken hata oluştu."
        
    now_str = datetime.now().strftime('%Y-%m-%d')
    msg = f"🎯 <b>ABD ETF ANALİZ (PİYASA GÖRECE)</b>\n"
    msg += f"🕒 Analiz: {now_str}\n\n"
    
    # Makro Durum Göstergesi (Canlı OHLC ve Heikin Ashi)
    macro_tickers = [
        "SPY", "QQQ", "DIA", "IWM", 
        "XLK", "SMH", "XBI", "XLF", "XLV", "XLE", "XLI", "VNQ", "XLY", "ITA",
        "DBC", "DBA", "USO", "BNO", "GLD", "SLV", "IBIT", "VIXY",
        "SCHD", "TLT", "VWO", "VEA"
    ]
    macro_names = {
        "SPY": "S&P 500", "QQQ": "Nasdaq 100", "DIA": "Dow Jones", "IWM": "Russell 2000",
        "XLK": "Teknoloji", "SMH": "Yarı İletken", "XBI": "Biyoteknoloji", 
        "XLF": "Banka/Finans", "XLV": "Sağlık", "XLE": "Enerji", "XLI": "Endüstri",
        "VNQ": "Gayrimenkul", "XLY": "Tüketim", "ITA": "Savunma",
        "DBC": "Emtia Geniş", "DBA": "Tarım",
        "USO": "Petrol WTI", "BNO": "Petrol Brent", "GLD": "Altın", "SLV": "Gümüş", "IBIT": "Kripto Bitcoin", "VIXY": "VIX Korku",
        "SCHD": "Temettü/Değer", "TLT": "Hazine/Tahvil", "VWO": "Gelişen Piyasalar", "VEA": "Dış Piyasalar"
    }
    
    keyword_map = {
        "SPY": ["s&p 500", "large cap", "spx"],
        "QQQ": ["nasdaq", "ndx"],
        "DIA": ["dow jones", "dow"],
        "IWM": ["russell", "small cap", "micro"],
        "XLK": ["tech", "cyber", "cloud", "robot", " ai ", "software", "internet", "innovat", "digital"],
        "SMH": ["semi", "chip"],
        "XBI": ["bio", "genom", "life sci", "medical"],
        "XLF": ["finan", "bank", "broker", "insur", "credit", "payment"],
        "XLV": ["health", "med", "pharma", "care"],
        "XLE": ["energy", "oil", "gas", "pipeline", "uranium", "solar", "clean", "wind", " bp ", "bp plc", "exxon", "chevron", "shell", "valero", "phillips", "petrobras"],
        "XLI": ["industr", "aero", "defense", "transport", "machin", "build"],
        "VNQ": ["estate", "reit", "prop", "hous", "mortgage"],
        "XLY": ["consum", "retail", "leisure", "auto"],
        "DBC": ["commodit", "metals", "mater", "copper", "miner", "steel"],
        "DBA": ["agri", "food", "farm", "crop", "wheat", "corn", "soy"],
        "USO": ["crude", "wti", "petrol", "tanker", "shipping", " bp ", "bp plc"],
        "BNO": ["brent"],
        "GLD": ["gold", "bullion", "aurum"],
        "SLV": ["silver"],
        "IBIT": ["crypto", "bitcoin", "blockchain", "digital asset"],
        "VIXY": ["vix", "volatil", "fear"],
        "SCHD": ["dividend", "income", "yield", "value"],
        "TLT": ["bond", "treasury", "fixed income", "t-bill", "mbs", "fixed rate", "mortgage-backed"],
        "VWO": ["emerging", "emg", "china", "india", "brazil", "taiwan", "korea", "mexico"],
        "VEA": ["europe", "japan", "australia", "germany", "france", "international", "msci", "global x", "developed", "ex-us"]
    }
    
    msg += "📊 <b>Güncel Makro Durum (ABD Piyasası):</b>\n"
    try:
        import yfinance as yf
        import pandas as pd
        macro_pct = pd.DataFrame()
        
        # Sadece macro ticker'ları anlık 3 aylık çekiyoruz (Heikin Ashi ve EMA için gerekli)
        df_macro = yf.download(macro_tickers, period="3mo", progress=False, threads=False, auto_adjust=False)
        if hasattr(df_macro.columns, 'levels'):
            macro_close = df_macro['Adj Close'] if 'Adj Close' in df_macro.columns else df_macro['Close']
        else:
            macro_close = df_macro
        macro_pct = macro_close.pct_change().dropna()
        
        bench_1m_map = {}
        for x_t in macro_tickers:
            try:
                c_data = macro_close[x_t].dropna()
                bench_1m_map[x_t] = ((c_data.iloc[-1] / c_data.iloc[-21]) - 1) * 100.0 if len(c_data) >= 21 else 0.0
            except:
                bench_1m_map[x_t] = 0.0
        
        pusu_list = []
        
        for t in macro_tickers:
            try:
                if hasattr(df_macro.columns, 'levels'):
                    op = df_macro['Open'][t].dropna()
                    hi = df_macro['High'][t].dropna()
                    lo = df_macro['Low'][t].dropna()
                    cl = df_macro['Adj Close'][t].dropna() if 'Adj Close' in df_macro.columns else df_macro['Close'][t].dropna()
                else:
                    continue # Should not happen with multiple tickers
                
                if len(op) < 20: continue
                
                # Heikin Ashi 
                ha_c = (op + hi + lo + cl) / 4
                ha_o = pd.Series(0.0, index=op.index)
                ha_o.iloc[0] = (op.iloc[0] + cl.iloc[0]) / 2
                for i in range(1, len(op)):
                    ha_o.iloc[i] = (ha_o.iloc[i-1] + ha_c.iloc[i-1]) / 2
                
                last_ha_c = ha_c.iloc[-1]
                last_ha_o = ha_o.iloc[-1]
                ha_color = "🟩" if last_ha_c >= last_ha_o else "🟥"
                
                last_close = cl.iloc[-1]
                p1g = cl.iloc[-2]
                p1h = cl.iloc[-6] if len(cl) >= 6 else cl.iloc[0]
                
                ret1g = ((last_close / p1g) - 1) * 100
                ret1h = ((last_close / p1h) - 1) * 100
                
                ema10 = cl.ewm(span=10, adjust=False).mean()
                ema20 = cl.ewm(span=20, adjust=False).mean()
                
                trend1 = "🟩" if ema10.iloc[-1] > ema20.iloc[-1] else "🟥"
                trend2 = "🟩" if last_close > ema20.iloc[-1] else "🟥"
                
                if ha_color == "🟩" and trend1 == "🟩" and trend2 == "🟩":
                    karar = "AL 🟢"
                elif ha_color == "🟥" and trend1 == "🟥" and trend2 == "🟥":
                    karar = "SAT 🔴"
                else:
                    karar = "BEKLE 🟡"
                    
                if t == "VIXY":
                    if karar == "AL 🟢": karar = "RİSKLİ ⚠️"
                    elif karar == "SAT 🔴": karar = "GÜVENLİ 🟢"
                    
                r1h_str = f"🟢%{ret1h:.1f}" if ret1h > 0 else (f"🔴%{abs(ret1h):.1f}" if ret1h < 0 else f"⚪️%0.0")
                r1g_str = f"🟢%{ret1g:.1f}" if ret1g > 0 else (f"🔴%{abs(ret1g):.1f}" if ret1g < 0 else f"⚪️%0.0")
                
                msg += f"▪️ {ha_color} ({trend1}{trend2}): {karar} | {macro_names[t]} (1H:{r1h_str} | 1G:{r1g_str})\n"
                
                if karar in ["BEKLE 🟡", "SAT 🔴"] and t in keyword_map:
                    pusu_list.append((t, macro_names[t], keyword_map[t]))
                    
            except Exception as e:

                continue
        msg += "\n"
        
        if len(pusu_list) > 0 and not df_res.empty:
            msg += "📌 <b>İZLEME LİSTESİ (Pusu / Takip - Tematik Evren):</b>\n"
            safe_df = df_res[df_res['is_toxic'] == False]
            
            for m_t, m_name, kws in pusu_list:
                matched_funds = []
                for _, row in safe_df.iterrows():
                    if row['Kod'] == m_t: continue # Skip the macro index itself
                    ad = str(row.get('Ad', '')).lower()
                    if any(kw in ad for kw in kws):
                        matched_funds.append(row)
                
                if matched_funds:
                    matched_df = pd.DataFrame(matched_funds)
                    matched_df = matched_df.sort_values(by="1_hafta", ascending=False).head(3)
                    
                    theme_str = []
                    for _, r in matched_df.iterrows():
                        th = r['Kod']
                        m1 = float(r['1_hafta'])
                        m1_str = f"🟢%{m1:.1f}" if m1 > 0 else (f"🔴%{abs(m1):.1f}" if m1 < 0 else f"⚪️%0.0")
                        theme_str.append(f"{th} (1H:{m1_str})")
                        
                    if theme_str:
                        msg += f"▪️ {m_name}: {' / '.join(theme_str)}\n"
            msg += "\n"
            
    except Exception as e:

        msg += f"⚠️ Makro veriler hesaplanamadı: {e}\n\n"

    banned_keywords = []
    for m_t, m_name, kws in pusu_list:
        banned_keywords.extend(kws)

    # Kaldıraçlı ve Toksik Kelimeler Ekstrası (Filtreleme iptal edildi, sadece işaretlenecek)
    leverage_keywords = ["2x", "3x", "-2x", "-3x", "ultra", "short", "bear", "inverse", "vix", "direxion daily"]

    # Emtia Karşılaştırma Endeksleri
    emtia_benchmarks = ['USO', 'BNO', 'GLD', 'SLV', 'DBA', 'DBC']

    df_filtered_list = []
    toxic_list = []
    for _, row in df_res.iterrows():
        # Makro filtreleri listeye girmesini engellemeyecek, sadece etiketletecek.
        # df_filtered'a eklenecekler ama Portföy seçimine (top3) katılamayacaklar.
        
        # Is toxic kontrolü
        if any(kw in str(row.get('Ad', '')).lower() for kw in leverage_keywords):
            row['is_toxic'] = True
            
        bench = row['Benchmark']
        cat = row['Category']
        
        bench_ret = bench_1m_map.get(bench, 0.0)
        etf_ret = float(row.get('1_ay', 0.0))
            
        # Alpha Check - Benchmark vs ETF (Artık Vectorize Edilmiş DataFrame üzerinden alınıyor)
        bench = row['Benchmark']
        cat = row['Category']
        
        bench_ret = bench_1m_map.get(bench, 0.0)
        etf_ret = float(row.get('1_ay', 0.0))
        
        # Filtre: Fon kendi endeksindeki ivmeyi (Benchmark Getirisini) yenmek zorundadır! (İPTAL EDİLDİ)
        # if etf_ret <= bench_ret:
        #     continue
            
        df_filtered_list.append(row)
        
    df_filtered = pd.DataFrame(df_filtered_list) if df_filtered_list else pd.DataFrame(columns=df_res.columns)
    
    if 'mtf_alpha_score' in df_res.columns:
        mtf_df = df_filtered.sort_values(by="mtf_alpha_score", ascending=True).head(10)
        
        # Portföye girebilecek temiz fonları filtrele (Makro Yasaklılar ve Ana Endeksler Model'e Giremez)
        def is_eligible(r):
            ad_l = str(r.get('Ad', '')).lower()
            if any(kw in ad_l for kw in banned_keywords): return False
            if r.get('Benchmark', 'SPY') in emtia_benchmarks: return False
            return True
            
        df_eligible = df_filtered[df_filtered.apply(is_eligible, axis=1)]
        top3_res_kod = df_eligible.sort_values(by="Toplam Puan", ascending=True).head(3)['Kod'].tolist() if not df_eligible.empty else []
        top_n = min(10, len(df_filtered))
        top_weekly_df = df_filtered.sort_values(by="Haftalik_Master_Sira", ascending=True).head(top_n)
        top_karma_df = df_filtered.sort_values(by="Toplam Puan", ascending=True).head(top_n)
        
        df_filtered['raw_ret_score'] = pd.to_numeric(df_filtered.get('1_hafta', 0.0), errors='coerce').fillna(0.0) + pd.to_numeric(df_filtered.get('1_ay', 0.0), errors='coerce').fillna(0.0)
        agresif_df = df_filtered[pd.to_numeric(df_filtered.get('1_hafta', 0.0), errors='coerce').fillna(0.0) >= 0].sort_values(by='raw_ret_score', ascending=False).head(10)

        vol_df = df_filtered.copy()
        vol_df['vol_ratio_float'] = pd.to_numeric(vol_df.get('vol_ratio', 1.0), errors='coerce').fillna(1.0)
        vol_top10 = vol_df[vol_df['vol_ratio_float'] >= 1.5].sort_values(by='Toplam Puan', ascending=True).head(10)

        all_tickers = set()
        if not mtf_df.empty: all_tickers.update(mtf_df['Kod'].tolist())
        if not top_weekly_df.empty: all_tickers.update(top_weekly_df['Kod'].tolist())
        if not top_karma_df.empty: all_tickers.update(top_karma_df['Kod'].tolist())
        if not agresif_df.empty: all_tickers.update(agresif_df['Kod'].tolist())
        if not vol_top10.empty: all_tickers.update(vol_top10['Kod'].tolist())
        
        all_tickers = list(all_tickers)
        all_etf_pct = pd.DataFrame()
        
        if all_tickers:
            try:
                import yfinance as yf
                df_all = yf.download(all_tickers, period="1mo", progress=False, threads=False, auto_adjust=False)
                if hasattr(df_all.columns, 'levels'):
                    all_close = df_all['Adj Close'] if 'Adj Close' in df_all.columns else df_all['Close']
                else:
                    all_close = df_all
                if isinstance(all_close, pd.Series):
                    all_etf_pct = all_close.pct_change().dropna().to_frame(name=all_tickers[0])
                else:
                    all_etf_pct = all_close.pct_change().dropna(how='all')
            except Exception:
                pass
                
        def get_corr_strings(ticker, default_korel="Bilinmiyor"):
            if all_etf_pct.empty or macro_pct.empty or ticker not in all_etf_pct.columns:
                return f"{default_korel} (Veri Yetersiz)", f"{default_korel} (Veri Yetersiz)"
            try:
                etf_s = all_etf_pct[ticker].dropna()
                if len(etf_s) < 5: return f"{default_korel} (Veri Yetersiz)", f"{default_korel} (Veri Yetersiz)"
                c1a = macro_pct.tail(len(etf_s)).corrwith(etf_s).dropna().sort_values(ascending=False)
                c1w = macro_pct.tail(5).corrwith(etf_s.tail(5)).dropna().sort_values(ascending=False)
                def fmt(s):
                    s = s[s >= 0.50]
                    if s.empty: return "Bağımsız / Özgün"
                    return " | ".join([f"{macro_names.get(i, i)} (%{v*100:.0f})" for i, v in s.head(2).items()])
                return fmt(c1w), fmt(c1a)
            except Exception:
                return f"{default_korel} (Hata)", f"{default_korel} (Hata)"

    def get_sektor(ad):
        ad_lower = str(ad).lower()
        if 'oil' in ad_lower or 'crude' in ad_lower: return 'Ham Petrol (WTI/Brent)'
        elif 'energy' in ad_lower or 'gas' in ad_lower: return 'Ağır Enerji / Doğalgaz'
        elif 'gold' in ad_lower: return 'Fiziki Altın/Madencilik'
        elif 'silver' in ad_lower: return 'Fiziki Gümüş/Madencilik'
        elif 'tech' in ad_lower or 'software' in ad_lower: return 'Yüksek Teknoloji (IT)'
        elif 'semi' in ad_lower or 'chip' in ad_lower: return 'Yarı İletken Sektörü'
        elif 'bio' in ad_lower or 'genomic' in ad_lower: return 'Biyoteknoloji Endüstrisi'
        elif 'health' in ad_lower or 'medical' in ad_lower: return 'Sağlık Sektörü (Geniş)'
        elif 'fin' in ad_lower or 'bank' in ad_lower: return 'Banka ve Finans'
        elif 'real estate' in ad_lower or 'reit' in ad_lower: return 'Gayrimenkul (GYO)'
        elif 'agri' in ad_lower or 'food' in ad_lower: return 'Tarım ve Gıda'
        elif 'commodity' in ad_lower or 'metals' in ad_lower: return 'Emtia Sepeti/Maden'
        elif 'shipping' in ad_lower or 'tanker' in ad_lower: return 'Deniz Nakliyat/Lojistik'
        elif 'dividend' in ad_lower or 'yield' in ad_lower: return 'Yüksek Temettü Endeksi'
        else: return 'Tematik ABD/Endüstri'

    def get_portfolio_correlation(top_final_df, all_etf_pct, macro_pct, macro_names):
        try:
            if top_final_df.empty or all_etf_pct.empty or macro_pct.empty:
                return ""
            
            # Create a synthetic series of portfolio daily returns
            synth_returns = pd.Series(0.0, index=all_etf_pct.index)
            valid_funds = 0
            
            for _, row in top_final_df.iterrows():
                ticker = row['Kod']
                w = float(row['final_weight']) / 100.0
                if ticker in all_etf_pct.columns:
                    s_r = all_etf_pct[ticker].fillna(0.0)
                    synth_returns += s_r * w
                    valid_funds += 1
                    
            if valid_funds == 0:
                return ""
                
            # Drop zero-rows if any, to avoid skew
            synth_returns = synth_returns.replace(0.0, pd.NA).dropna()
            if len(synth_returns) < 10:
                return ""
                
            c1a = macro_pct.tail(len(synth_returns)).corrwith(synth_returns).dropna().sort_values(ascending=False)
            
            # Find extreme correlations > 0.85
            warnings = []
            port_tickers = top_final_df['Kod'].tolist() if not top_final_df.empty else []
            for m_tick, c_val in c1a.items():
                if c_val >= 0.85 and m_tick not in port_tickers:
                    m_name = macro_names.get(m_tick, m_tick)
                    warnings.append(f"<b>{m_name}</b> (%{c_val*100:.0f})")
                    
            if warnings:
                warn_str = " | ".join(warnings)
                return f"\n⚠️ <b>RİSK UYARISI:</b> Model Portföyünüz yüksek derecede <b>{warn_str}</b> yönüne maruz! Çeşitlendirme zayıf."
            else:
                def get_sector_for_heatmap(k, a):
                    a_l = str(a).lower()
                    k_l = str(k).lower()
                    if any(x in a_l or x in k_l for x in ['ionl', 'qbtx', 'ionq', 'qbts', 'quantum', 'ai ', 'artificial', 'ionx', 'qubt', 'qubx', 'rgti', 'rgtu', 'rgtx']):
                        return "Kuantum/AI"
                    if any(x in k_l for x in ['crdu', 'crdo', 'nvda', 'amd', 'smhx', 'soxl', 'smh']):
                        return "Yarı İletken / Çip"
                    if any(x in k_l for x in ['okll', 'oklo', 'urnj', 'ura', 'ccj']):
                        return "Nükleer / Enerji"
                    if any(x in k_l for x in ['mvm', 'mrv', 'mar', 'coin', 'con']):
                        return "Kripto / Blockchain"
                    # Fallback
                    dy = extract_dayanak(a)
                    if not dy or len(dy) <= 4:
                        return f"Endeks (Dayanak: {dy})"
                    return dy

                import collections
                sector_weights = collections.defaultdict(float)
                for _, r in top_final_df.iterrows():
                    w = r.get('final_weight', 0.0)
                    if w > 0:
                        sec = get_sector_for_heatmap(r['Kod'], r.get('Ad', ''))
                        sector_weights[sec] += w
                
                if sector_weights:
                    c = max(sector_weights.items(), key=lambda x: x[1])
                    sorted_sec = sorted(sector_weights.items(), key=lambda x: x[1], reverse=True)
                    dist_str = " | ".join([f"{k} (%{v:.1f})" for k, v in sorted_sec])
                    
                    if c[1] >= 40.0:
                        return f"\n⚠️ <b>RİSK UYARISI:</b> Portföyünüz <b>'{c[0]}'</b> alanında (Kümelenme: %{c[1]:.0f}) aşırı yoğunlaşmıştır!\n📊 <b>Sektörel Dağılım:</b> {dist_str}"
                    else:
                        return f"\n🛡️ <b>RİSK DAĞILIMI:</b> Model Portföy sektörel olarak yeterince izole.\n📊 <b>Sektörel Dağılım:</b> {dist_str}"
                return f"\n🛡️ <b>RİSK DAĞILIMI:</b> Model Portföy ana endekslerden (ve sektörel aşırılıklardan) yeterince izole."
        except Exception as e:

            return ""

    msg += "───────────────\n"
    msg += "👑 <b>GÜNLÜK İZOLE AKIŞ LİDERLERİ (1G-5G) TOP 10</b>\n"
    msg += "<i>Yakın Çekim İvmesi Yüksek Olanlar (Her günün kendi izole performans sırasına göre)</i>\n"
    msg += "───────────────\n\n"
    
    top10_tickers_list = mtf_df['Kod'].tolist()
    for rank_idx, (_, r) in enumerate(mtf_df.iterrows(), 1):
        ad_kisa = str(r.get('Ad', ''))[:25].strip()
        toksik = " ☢️ (Toksik / Kaldıraçlı)" if r.get('is_toxic', False) else ""
        cat = r.get('Category', get_sektor(r.get('Ad', '')))
        w_s = f"🟢%+{float(r.get('1_hafta', 0.0)):.1f}" if r.get('1_hafta', 0.0) > 0 else f"🔴%{float(r.get('1_hafta', 0.0)):.1f}"
        m_s = f"🟢%+{float(r.get('1_ay', 0.0)):.1f}" if r.get('1_ay', 0.0) > 0 else f"🔴%{float(r.get('1_ay', 0.0)):.1f}"
        p = int(r.get('Toplam Puan', 0))
        gm = int(r.get('Gunluk_Master_Sira', 0))
        hm = int(r.get('Haftalik_Master_Sira', 0))
        msg += f"<b>{rank_idx}. {r['Kod']}</b> ({ad_kisa}){toksik} | {cat}\n"
        msg += f"📈 1H: {w_s} | 1A: {m_s} | Karma Puan: {p} (Günlük: #{gm} + Haftalık: #{hm}) {{FUNNEL_{r['Kod']}}}\n"    
    
    msg += "\n"
    msg += "───────────────\n"
    msg += "🏆 <b>HAFTALIK İZOLE AKIŞ LİDERLERİ (1.H-4.H) TOP 10</b>\n"
    msg += "<i>Orta Vade İvmesi Yüksek Olanlar (Her haftanın kendi izole sırasına göre)</i>\n"
    msg += "───────────────\n\n"
    top_n = min(10, len(df_filtered))
    if df_filtered.empty:
        msg += "⚠️ <b>HİÇBİR FON BARAJINI GEÇEMEDİ!</b>\n\n"
    else:
        top_weekly_df = df_filtered.sort_values(by="Haftalik_Master_Sira", ascending=True).head(top_n)
        rank_counter_w = 1
        for idx, row in enumerate(top_weekly_df.iterrows(), 1):
            r = row[1]
            ad_kisa = str(r.get('Ad', ''))[:25].strip()
            toksik = " ☢️ (Toksik / Kaldıraçlı)" if r.get('is_toxic', False) else ""
            cat = r.get('Category', get_sektor(r.get('Ad', '')))
            w_s = f"🟢%+{float(r.get('1_hafta', 0.0)):.1f}" if r.get('1_hafta', 0.0) > 0 else f"🔴%{float(r.get('1_hafta', 0.0)):.1f}"
            m_s = f"🟢%+{float(r.get('1_ay', 0.0)):.1f}" if r.get('1_ay', 0.0) > 0 else f"🔴%{float(r.get('1_ay', 0.0)):.1f}"
            p = int(r.get('Toplam Puan', 0))
            gm = int(r.get('Gunluk_Master_Sira', 0))
            hm = int(r.get('Haftalik_Master_Sira', 0))
            msg += f"<b>{idx}. {r['Kod']}</b> ({ad_kisa}){toksik} | {cat}\n"
            msg += f"📈 1H: {w_s} | 1A: {m_s} | Karma Puan: {p} (Günlük: #{gm} + Haftalık: #{hm}) {{FUNNEL_{r['Kod']}}}\n"
    msg += "\n"

    msg += "───────────────\n"
    msg += "🏆 <b>GÜNLÜK MASTER + HAFTALIK MASTER KARMA SIRALAMASI (PİYASA GÖRECE)</b>\n"
    msg += "<i>Puan = Tüm Günlüklerin Sırası + Tüm Haftalıkların Sırasının Toplamı (%50/%50 Ağırlık)</i>\n"
    msg += "───────────────\n\n"
    
    top_n = min(10, len(df_filtered))
    if df_filtered.empty:
        msg += "⚠️ <b>HİÇBİR FON HEDEF AYLIK GETİRİ BARAJINI (%4) GEÇEMEDİ!</b>\n\n"
    else:
        top_karma_df = df_filtered.sort_values(by="Toplam Puan", ascending=True).head(top_n)
        rank_counter = 1
        for idx, row in enumerate(top_karma_df.iterrows(), 1):
            r = row[1]
            ad_kisa = str(r.get('Ad', ''))[:25].strip()
            toksik = " ☢️ (Toksik / Kaldıraçlı)" if r.get('is_toxic', False) else ""
            cat = r.get('Category', get_sektor(r.get('Ad', '')))
            w_s = f"🟢%+{float(r.get('1_hafta', 0.0)):.1f}" if r.get('1_hafta', 0.0) > 0 else f"🔴%{float(r.get('1_hafta', 0.0)):.1f}"
            m_s = f"🟢%+{float(r.get('1_ay', 0.0)):.1f}" if r.get('1_ay', 0.0) > 0 else f"🔴%{float(r.get('1_ay', 0.0)):.1f}"
            p = int(r.get('Toplam Puan', 0))
            gm = int(r.get('Gunluk_Master_Sira', 0))
            hm = int(r.get('Haftalik_Master_Sira', 0))
            msg += f"<b>{idx}. {r['Kod']}</b> ({ad_kisa}){toksik} | {cat}\n"
            msg += f"📈 1H: {w_s} | 1A: {m_s} | Karma Puan: {p} (Günlük: #{gm} + Haftalık: #{hm}) {{FUNNEL_{r['Kod']}}}\n"
    msg += "\n"
    
    msg += "───────────────\n"
    msg += "🐳 <b>HACİM ŞİDDETİ LİDERLERİ TOP 10 (DEV PARA GİRİŞ/ÇIKIŞLARI)</b>\n"
    msg += "<i>Son 1 Haftada Olağandışı Hacim Şiddeti (Volüm X) Görülen Fonlar</i>\n"
    msg += "───────────────\n\n"
    
    vol_df = df_filtered.copy()
    vol_df['vol_ratio_float'] = pd.to_numeric(vol_df.get('vol_ratio', 1.0), errors='coerce').fillna(1.0)
    vol_top10 = vol_df[vol_df['vol_ratio_float'] >= 1.5].sort_values(by='Toplam Puan', ascending=True).head(10)
    
    if vol_top10.empty:
        msg += "<i>Olağandışı hacim şiddeti tespit edilemedi.</i>\n\n"
    else:
        for rank_v, (_, r) in enumerate(vol_top10.iterrows(), 1):
            vol_r = float(r.get('vol_ratio_float', 1.0))
            ad_kisa = str(r.get('Ad', ''))[:25].strip()
            toksik = " ☢️ (Toksik / Kaldıraçlı)" if r.get('is_toxic', False) else ""
            cat = r.get('Category', get_sektor(r.get('Ad', '')))
            w_s = f"🟢%+{float(r.get('1_hafta', 0.0)):.1f}" if r.get('1_hafta', 0.0) > 0 else f"🔴%{float(r.get('1_hafta', 0.0)):.1f}"
            m_s = f"🟢%+{float(r.get('1_ay', 0.0)):.1f}" if r.get('1_ay', 0.0) > 0 else f"🔴%{float(r.get('1_ay', 0.0)):.1f}"
            p = int(r.get('Toplam Puan', 0))
            gm = int(r.get('Gunluk_Master_Sira', 0))
            hm = int(r.get('Haftalik_Master_Sira', 0))
            msg += f"<b>{rank_v}. {r['Kod']}</b> ({ad_kisa}){toksik} | {cat} | Hacim: {vol_r:.1f}x\n"
            msg += f"📈 1H: {w_s} | 1A: {m_s} | Karma Puan: {p} (Günlük: #{gm} + Haftalık: #{hm}) {{FUNNEL_{r['Kod']}}}\n"

    msg += "\n"
    
    msg += "───────────────\n"
    msg += "🚀 <b>AGRESİF GETİRİ LİDERLERİ (SAF MOMENTUM) TOP 10</b>\n"
    msg += "───────────────\n\n"
    if agresif_df.empty:
        msg += "<i>Agresif getiri verisi bulunamadı.</i>\n\n"
    else:
        for idx, row in enumerate(agresif_df.iterrows(), 1):
            r = row[1]
            ad_kisa = str(r.get('Ad', ''))[:25].strip()
            toksik = " ☢️ (Toksik / Kaldıraçlı)" if r.get('is_toxic', False) else ""
            cat = r.get('Category', get_sektor(r.get('Ad', '')))
            w_s = f"🟢%+{float(r.get('1_hafta', 0.0)):.1f}" if r.get('1_hafta', 0.0) > 0 else f"🔴%{float(r.get('1_hafta', 0.0)):.1f}"
            m_s = f"🟢%+{float(r.get('1_ay', 0.0)):.1f}" if r.get('1_ay', 0.0) > 0 else f"🔴%{float(r.get('1_ay', 0.0)):.1f}"
            p = int(r.get('Toplam Puan', 0))
            gm = int(r.get('Gunluk_Master_Sira', 0))
            hm = int(r.get('Haftalik_Master_Sira', 0))
            msg += f"<b>{idx}. {r['Kod']}</b> ({ad_kisa}){toksik} | {cat}\n"
            msg += f"📈 1H: {w_s} | 1A: {m_s} | Karma Puan: {p} (Günlük: #{gm} + Haftalık: #{hm}) {{FUNNEL_{r['Kod']}}}\n"
    
    msg += "\n"
    
    # Ağırlık / Tahsisat Hesaplama (Risk Parity & Inverse Puan)
    def is_portfoy_eligible(r):
        ad_l = str(r.get('Ad', '')).lower()
        
        # YALNIZCA düşüşe/krize oynayanlar ve short fonlar yasak (2x ve 3x Long Serbest Bırakıldı)
        strict_bans = ["short", "bear", "inverse", "-2x", "-3x", "vix", "direxion daily bear"]
        if any(kw in ad_l for kw in strict_bans): return False
        
        if r.get('Benchmark', '') in emtia_benchmarks: return False
        
        # Özel Emtia/Korelasyon Filtresi
        emtia_keywords = ['oil', 'crude', 'gas', 'gold', 'silver', 'agri', 'commodity', 'metals', 'copper', 'uranium', 'miner', 'energy']
        if any(kw in ad_l for kw in emtia_keywords): return False
        
        # Kategori bazlı emtia filtresi
        cat = str(r.get('Category', '')).lower()
        if 'commodity' in cat or 'metals' in cat or 'energy' in cat or 'gold' in cat or 'agri' in cat: return False
        
        # Taktiksel Tek Kural (Kullanıcı İsteği): Son 2 gün izole olarak asla eksi yazmamış olmalı
        # Böylece tek günlük sahte ölü kedi sıçramaları (Dead Cat Bounce) elenir, ivmesi gerçek olanlar seçilir.
        try:
            day4 = float(r.get('day4_ret', 0.0))
            day5 = float(r.get('day5_ret', 0.0))
            if day4 < 0.0 or day5 < 0.0: return False
        except:
            return False
            
        # KULLANICI STRATEJİSİ YENİLEMESİ: Haftalık getirisi "Mutlak Getiri" (TEFAS) fonlarının "EN YÜKSEK" haftalık getirisini geçenler seçilsin!
        dyn_bench_1w = get_dynamic_tefas_benchmarks_1w()
        if dyn_bench_1w:
            tefas_baraj_1w = list(dyn_bench_1w.values())[0]
        else:
            tefas_baraj_1w = 1.0
            
        haftalik_getiri = float(r.get('1_hafta', 0.0))
        if haftalik_getiri <= tefas_baraj_1w:
            return False
            
        return True

    def get_eligibility_reason(r):
        ad_l = str(r.get('Ad', '')).lower()
        strict_bans = ["short", "bear", "inverse", "-2x", "-3x", "vix", "direxion daily bear"]
        if any(kw in ad_l for kw in strict_bans): return "Toksik/Ters Fon (Short/Bear)"
        if r.get('Benchmark', '') in emtia_benchmarks: return "Emtia Benchmark"
        emtia_keywords = ['oil', 'crude', 'gas', 'gold', 'silver', 'agri', 'commodity', 'metals', 'copper', 'uranium', 'miner', 'energy']
        if any(kw in ad_l for kw in emtia_keywords): return "Emtia/Enerji (İsim)"
        cat = str(r.get('Category', '')).lower()
        if 'commodity' in cat or 'metals' in cat or 'energy' in cat or 'gold' in cat or 'agri' in cat: return "Emtia/Enerji Kategorisi"
        try:
            day4 = float(r.get('day4_ret', 0.0))
            day5 = float(r.get('day5_ret', 0.0))
            if day4 < 0.0 and day5 < 0.0: return f"Son 2 Gün Aralıksız Düşüş (2G: %{day4:.1f}, 1G: %{day5:.1f})"
            elif day4 < 0.0: return f"Ölü Kedi Filtresi (Evvelsi Gün/2G Eksi Kapanış: %{day4:.1f})"
            elif day5 < 0.0: return f"Ölü Kedi Filtresi (Dün/1G Eksi Kapanış: %{day5:.1f})"
        except: return "Veri Eksikliği (Son Günler)"
        
        dyn_bench_1w = get_dynamic_tefas_benchmarks_1w()
        tefas_baraj_1w = list(dyn_bench_1w.values())[0] if dyn_bench_1w else 1.0
        if float(r.get('1_hafta', 0.0)) <= tefas_baraj_1w:
            return f"Haftalık Getirisi TEFAS Liderini (%{tefas_baraj_1w:.1f}) Geçemedi"
            
        return "Bilinmeyen Neden"
    
    # 1. Bütün geçerli fonları (API limiti olmadan) Kelly için topla
    candidates = df_filtered[df_filtered.apply(is_portfoy_eligible, axis=1)].sort_values(by="Toplam Puan", ascending=True).copy()
    candidates.reset_index(drop=True, inplace=True) # Reset index to avoid loc issues
    
    # 2. KELLY RAW SKOR HESAPLAMASI
    raw_weights_dict = {}
    for idx, row in candidates.iterrows():
        z_1w = float(row.get('z_score_1w', 0.0))
        mdd_1w = abs(float(row.get('max_dd_1w', 0.0)))
        ret_1h = float(row.get('1_hafta', 0.0))
        
        # Sadece son 1 Haftalık (ultra-agresif) metrikler kullanılıyor (1 Aylık hantal geçmiş atıldı)
        edge = max(0.1, z_1w) * max(0.1, ret_1h)
        pain = (mdd_1w + 1.0)
        
        raw_weights_dict[idx] = edge / pain
        
    candidates['raw_kelly'] = candidates.index.map(raw_weights_dict)
    candidates = candidates.sort_values(by="raw_kelly", ascending=False)
    
    # --- KELLY GEÇMİŞİNİ KAYDET VE OKU ---
    now_str_kelly = datetime.now().strftime('%Y-%m-%d')
    kelly_history_file = "/Users/alimacpc/fon/kelly_history.json"
    kelly_history = {}
    if os.path.exists(kelly_history_file):
        try:
            with open(kelly_history_file, 'r', encoding='utf-8') as f:
                kelly_history = json.load(f)
        except Exception:
            pass
            
    # Sadece yeni bir gün için (veya aynı günü güncellemek için) listeyi kaydet
    kelly_history[now_str_kelly] = candidates['Kod'].tolist()
    
    sorted_kelly_dates = sorted(kelly_history.keys())
    if len(sorted_kelly_dates) > 7: # Son 7 günü tutalım fazlasını silelim
        for d in sorted_kelly_dates[:-7]:
            del kelly_history[d]
            
    try:
        with open(kelly_history_file, 'w', encoding='utf-8') as f:
            json.dump(kelly_history, f, ensure_ascii=False, indent=2)
    except Exception as e:

        print("KELLY ERROR:", e)
        pass
        
    past_kelly_dates = sorted([d for d in kelly_history.keys() if d < now_str_kelly], reverse=True)
    kelly_t1 = kelly_history[past_kelly_dates[0]] if len(past_kelly_dates) > 0 else []
    kelly_t2 = kelly_history[past_kelly_dates[1]] if len(past_kelly_dates) > 1 else []
    kelly_t3 = kelly_history[past_kelly_dates[2]] if len(past_kelly_dates) > 2 else []
    # -----------------------------------
    
    # Tüm geçerli fonları (TEFAS barajını aşanların hepsini) alıyoruz
    top_candidates = candidates.copy()
    
    approved_indices = []
    # 2. KELLY ELEMESİ (1/N)
    valid_indices = list(top_candidates.index)
    original_n = max(1, len(valid_indices))
    threshold_pct = (1.0 / original_n) * 100.0
    
    dropped_kelly = []
    weight_pcts = {}
    
    while True:
        total_inv = sum(raw_weights_dict.get(i, 0) for i in valid_indices)
        if total_inv == 0:
            weight_pcts = {i: 0 for i in valid_indices}
            break
            
        weight_pcts = {i: (raw_weights_dict[i] / total_inv) * 100.0 for i in valid_indices}
        
        to_drop = [i for i, w in weight_pcts.items() if w < threshold_pct]
        if not to_drop:
            break
            
        # Sadece en zayıf olanı ele
        to_drop_sorted = sorted(to_drop, key=lambda k: weight_pcts[k])
        weakest_idx = to_drop_sorted[0]
        valid_indices.remove(weakest_idx)
        
        k_kod = top_candidates.loc[weakest_idx, 'Kod']
        dropped_kelly.append(f"{k_kod} (%{weight_pcts[weakest_idx]:.1f})")

    stat_1n_survivors = len(valid_indices)

    # 3. KLON AYIKLAMA & PineScript (Sadece Kelly'den Geçenler Üzerinde)
    # Kelly ağırlıklarına göre sıralanarak klon taramasına sokulur (Böylece en yüksek ağırlıklı klon hayatta kalır)
    survivors_df = top_candidates.loc[valid_indices].copy()
    survivors_df['kelly_w'] = survivors_df.index.map(weight_pcts)
    
    # KLON ROTASYONU İPTALİ: T+1 nakit bekleme döngüsüne girmemek için, 
    # aktif kasanızda olan fonların ağırlığını suni olarak artırıp klon savaşını kazanmalarını sağlarız.
    try:
        import us_paper_trader
        curr_holdings = us_paper_trader.load_portfolio().get("holdings", {})
    except:
        curr_holdings = {}
        
    def adjust_weight(row):
        return row['kelly_w'] + 1000 if row['Kod'] in curr_holdings else row['kelly_w']
        
    survivors_df['kelly_sort'] = survivors_df.apply(adjust_weight, axis=1)
    survivors_df = survivors_df.sort_values(by='kelly_sort', ascending=False)
    
    duplicate_dropped = []
    seen_dayanaks = {}
    defeated_clones_map = {}
    pine_msgs = {}
    approved_indices = []
    
    ignored_better_clones = {}
    
    for idx, row in survivors_df.iterrows():
        kod = row['Kod']
        ad_str = str(row.get('Ad', ''))
        dayanak = extract_dayanak(ad_str)
        
        # 3.1 Çeşitlendirme (Duplicate) Testi (Sadece Birebir Klon / Tekil Hisse/Endeks)
        is_duplicate = False
        is_exact_ticker = bool(dayanak and dayanak.isupper() and len(dayanak) <= 6 and dayanak.isalpha())
        
        if is_exact_ticker:
            if dayanak in seen_dayanaks:
                winner = seen_dayanaks[dayanak]
                duplicate_dropped.append(f"<b>{kod}</b> (Ortak dayanak ({dayanak}) havuzunu <b>{winner}</b> temsil ettiği için elendi)")
                
                # Check if the dropped clone was mathematically better than the winner (indicating T+1 hold suppression)
                winner_true_kelly = survivors_df[survivors_df['Kod'] == winner]['kelly_w'].values[0]
                if row['kelly_w'] > winner_true_kelly:
                    if winner not in ignored_better_clones:
                        ignored_better_clones[winner] = []
                    ignored_better_clones[winner].append(kod)
                else:
                    if winner not in defeated_clones_map:
                        defeated_clones_map[winner] = []
                    defeated_clones_map[winner].append(kod)
                    
                is_duplicate = True
            else:
                seen_dayanaks[dayanak] = kod
                
        if is_duplicate:
            continue
            
        approved_indices.append(idx)
        
    survivors_df = survivors_df.loc[approved_indices].copy()
    stat_unique = len(approved_indices)
    
    # 4. EMTİA VE FİZİKSEL VARLIK FİLTRESİ
    non_emtia_indices = []
    dropped_emtia = []
    emtia_keywords_ad = ["COMMODITY", "GOLD", "SILVER", "OIL", "PALLADIUM", "PLATINUM", "CORN", "WHEAT", "AGRICULTURE", "METALS", "COPPER"]
    emtia_keywords_dy = ["Değerli Maden", "Tarım"]
    
    for idx in approved_indices:
        kod = survivors_df.loc[idx, 'Kod']
        ad_str = str(survivors_df.loc[idx, 'Ad']).upper()
        dayanak = extract_dayanak(ad_str)
        
        is_emtia = any(k in dayanak for k in emtia_keywords_dy) or any(k in ad_str for k in emtia_keywords_ad)
        if kod in ["GLD", "SLV", "USO", "BNO", "DBC", "DBA", "WEAT", "CORN", "CPER", "PALL", "PPLT"]:
            is_emtia = True
            
        if is_emtia:
            dropped_emtia.append(kod)
        else:
            non_emtia_indices.append(idx)
            
    approved_indices = non_emtia_indices
    stat_non_emtia = len(approved_indices)
    
    survivors_df = survivors_df.loc[approved_indices].copy()
    valid_indices_kelly_backup = valid_indices.copy()
    valid_indices = list(survivors_df.index)

    # 5. TOP 10 SEÇİMİ VE YENİDEN AĞIRLIKLANDIRMA (Normalize)
    # 1/N kesintisinden sağ çıkanları ağırlığa göre sıralayıp ilk 10'u seç
    survivor_weights = {i: weight_pcts[i] for i in valid_indices}
    sorted_top10 = sorted(survivor_weights.keys(), key=lambda k: survivor_weights[k], reverse=True)[:10]
    
    top10_indices = sorted_top10.copy()
    
    dropped_top10 = []
    
    initial_top10_total = sum(raw_weights_dict[i] for i in top10_indices)
    original_top10_weights = {i: (raw_weights_dict[i] / initial_top10_total) * 100.0 for i in top10_indices} if initial_top10_total > 0 else {}
    
    # 5.1 Final %10 Elemesi (Dinamik)
    while True:
        final_total = sum(raw_weights_dict[i] for i in top10_indices)
        if final_total == 0:
            final_weight_pcts = {i: 0 for i in top10_indices}
            break
            
        final_weight_pcts = {i: (raw_weights_dict[i] / final_total) * 100.0 for i in top10_indices}
        
        to_drop = [i for i, w in final_weight_pcts.items() if w < 10.0]
        if not to_drop:
            break
            
        to_drop_sorted = sorted(to_drop, key=lambda k: final_weight_pcts[k])
        weakest_idx = to_drop_sorted[0]
        top10_indices.remove(weakest_idx)
        
        k_kod = survivors_df.loc[weakest_idx, 'Kod']
        orig_w = original_top10_weights.get(weakest_idx, 0.0)
        dropped_top10.append(f"{k_kod} (%{orig_w:.1f})")

    top_final_df = survivors_df.loc[top10_indices].copy()
    if not top_final_df.empty:
        # Maksimum Ağırlık Limiti (Aşırı Yoğunlaşma Koruması)
        w_dict = final_weight_pcts.copy()
        while True:
            over = {k: v for k, v in w_dict.items() if v > 40.0}
            if not over: break
            excess = sum(v - 40.0 for v in over.values())
            for k in over: w_dict[k] = 40.0
            under = {k: v for k, v in w_dict.items() if v < 40.0}
            if not under: break
            u_tot = sum(under.values())
            for k in under: w_dict[k] += excess * (w_dict[k] / u_tot)
        final_weight_pcts = w_dict
        
        top_final_df['final_weight'] = top_final_df.index.map(final_weight_pcts)
    else:
        top_final_df['final_weight'] = 0.0

    # Tüm 10 aday (elmeler dahil) — detay kartları için kullanılır
    all_top10_df = survivors_df.loc[sorted_top10].copy()
    all_top10_df['original_weight'] = all_top10_df.index.map(lambda i: original_top10_weights.get(i, 0.0))
    all_top10_df['final_weight'] = all_top10_df.index.map(lambda i: final_weight_pcts.get(i, 0.0))
    all_top10_df['is_eliminated'] = all_top10_df.index.map(lambda i: i not in top10_indices)

    # 6. PORTFÖY GEÇMİŞİ VE KELLY SÜRE HESAPLAMASI
    current_port = []
    current_tickers_unsorted = top_final_df['Kod'].tolist()
    
    portfoy_dosyasi = "portfoy_gecmisi.json"
    old_port = []
    ticker_durations = {}
    current_durations = {}
    diff_msg = ""
    
    now_str = datetime.now().strftime('%Y-%m-%d')
    if os.path.exists(portfoy_dosyasi):
        try:
            with open(portfoy_dosyasi, 'r', encoding='utf-8') as f:
                data = json.load(f)
                old_port = data.get("portfoy", [])
                ticker_durations = data.get("ticker_durations", {})
                last_date = data.get("tarih", "")
                is_new_day = (last_date != now_str)
        except Exception:
            is_new_day = True
    else:
        is_new_day = True

    if not old_port:
        try:
            import us_paper_trader
            paper_port = us_paper_trader.load_portfolio()
            daily_weights = paper_port.get("daily_target_weights", {})
            past_dates = sorted([d for d in daily_weights.keys() if d < now_str])
            if past_dates:
                old_port = list(daily_weights[past_dates[-1]].keys())
        except Exception:
            pass
            
    for kod in current_tickers_unsorted:
        if kod in old_port:
            dur = ticker_durations.get(kod, 1)
            current_durations[kod] = dur + 1 if is_new_day else dur
        else:
            current_durations[kod] = 1
            
    try:
        with open(portfoy_dosyasi, 'w', encoding='utf-8') as f:
            json.dump({"tarih": now_str, "portfoy": current_tickers_unsorted, "ticker_durations": current_durations}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

    if set(old_port) == set(current_tickers_unsorted) and len(old_port) > 0:
        diff_msg = "✅ Kelly Sepetinde Değişim Yok: Seçimler stabil devam ediyor."
        gercek_yeni = []
    else:
        yeni_girenler = set(current_tickers_unsorted) - set(old_port)
        diff_msg = "⚠️ <b>DİKKAT: Portföy Kararı Dünden Bugüne Değişti!</b>\n"
        
        p_holdings = {}
        try:
            import us_paper_trader
            p_holdings = us_paper_trader.load_portfolio().get("holdings", {})
        except Exception:
            pass
            
        cikanlar = [t for t in p_holdings.keys() if t not in current_tickers_unsorted]
        
        gercek_yeni = [t for t in yeni_girenler if t not in p_holdings]
        agirlik_guncellenen = [t for t in yeni_girenler if t in p_holdings]
        # us_paper_trader.py üzerinden alınan portfoy (p_holdings okunan port'tan geliyor)
        try:
            p_orders = us_paper_trader.load_portfolio().get("pending_orders", [])
            has_pending = len(p_orders) > 0
        except:
            has_pending = False
            
        if cikanlar:
            diff_msg += f"🔴 <b>Elden Çıkarılacaklar:</b> {', '.join(cikanlar)}\n"
        if gercek_yeni:
            diff_msg += f"🟢 <b>Yerine Alınacaklar (İlk Kez, 0 Lot):</b> {', '.join(gercek_yeni)}\n"
        if not cikanlar and not gercek_yeni:
            if has_pending:
                diff_msg += f"⚙️ <b>Bekleyen Emirler Mevcut:</b> Histerezis eşiği gereği ağırlık dengeleme (Kısmi Al/Sat) işlemleri devrededir.\n"
            else:
                diff_msg += f"✅ <b>İşlem Yok:</b> Bugün satılacak veya yerine alınacak yeni bir fon bulunmuyor.\n"
        if agirlik_guncellenen:
            diff_msg += f"🔵 Ağırlığı Güncellenenler (HODL): {', '.join(agirlik_guncellenen)}\n"
            
    # -- HURDLE REPORTING -- 
    dyn_bench_1w = get_dynamic_tefas_benchmarks_1w()
    if dyn_bench_1w:
        b_sym = list(dyn_bench_1w.keys())[0]
        b_val = list(dyn_bench_1w.values())[0]
        hurdle_str = f"🏆 <b>TEFAS Mutlak Getiri Barajı:</b> {b_sym} (%{b_val:.1f} Haftalık)\n"
    else:
        hurdle_str = ""
        

    # --- SYNC PORTFOLIO EARLY TO GET ACCURATE STATE BEFORE TAGGING ---
    try:
        import us_paper_trader
        target_weights = {row['Kod']: float(row['final_weight']) for _, row in top_final_df.iterrows()}
        port_pre_sync = us_paper_trader.load_portfolio()
        us_paper_trader.sync_paper_trade(target_weights)
        port = us_paper_trader.load_portfolio()
    except Exception as e:

        import traceback; traceback.print_exc()
        port_pre_sync = {"holdings": {}, "pending_orders": [], "target_history": {}, "cash_available": 100000}
        port = {"holdings": {}, "pending_orders": [], "target_history": {}, "cash_available": 100000}
    # -----------------------------------------------------------------

    bolum2_str = "💼 <b>BÖLÜM 2: POZİSYONU KORUNANLAR</b>\n(Her iki analizde de yer alan kemik kadro)\n\n"
    bolum4_str = "💼 <b>BÖLÜM 4: PORTFÖYE YENİ GİRENLER</b>\n(Yeni listede yer alan taze girişler)\n\n"
    
    t_list = []
    korunanlar = []
    yeni_girenler = []
    d_weights = port_pre_sync.get("daily_target_weights", {})
    pre_holdings = {}
    print("D_WEIGHTS LEN:", len(d_weights))
    if len(d_weights) > 1:
        sorted_days = sorted(d_weights.keys())
        prev_day = sorted_days[-2]
        pre_holdings = d_weights[prev_day]
        print(">>> LEN:", len(d_weights), "PREV:", prev_day, "KEYS:", pre_holdings.keys())
    else:
        pre_holdings = port_pre_sync.get("holdings", {})

    print("TOP FINAL DF KODS:", top_final_df["Kod"].tolist())
    for i, (_, row) in enumerate(top_final_df.iterrows()):
        kod = row['Kod']
        t_list.append(kod)
        
        if kod in pre_holdings:
            korunanlar.append(kod)
        else:
            is_klon = any(c in pre_holdings for c in defeated_clones_map.get(kod, []))
            tag = "(Yeni Giriş - Klon değişimi)" if is_klon else "(Yeni Giriş)"
            emoji = "🔄" if is_klon else "🟢"
            yeni_girenler.append((kod, tag, emoji, float(row.get('final_weight', 0.0)), float(row.get('Fiyat', 0.0))))

    if korunanlar:
        bolum2_str += f"▪️ 🤝 {', '.join(korunanlar)} (Bu varlıklar sistemde kalmaya devam ediyor)\n"
    else:
        bolum2_str += "✅ Korunan işlem bulunmuyor.\n"

    if yeni_girenler:
        for yg, tag, em, w, fiyat in yeni_girenler:
            bolum4_str += f"▪️ {em} {yg} {tag} | Kelly: %{w:.1f} | 💰 Fiyat: ${fiyat:,.2f}\n"
    else:
        bolum4_str += "✅ Yeni giriş bulunmamaktadır.\n"

    bolum3_str = "💼 <b>BÖLÜM 3: PORTFÖYDEN ÇIKANLAR</b>\n(Önceki analizde olup listeden düşenler)\n\n"
    cikanlar = [t for t in pre_holdings.keys() if t not in t_list]
    open("/Users/alimacpc/fon/debug_super.txt", "w").write(f"d_weights len: {len(d_weights)} prev_day: {prev_day} pre_holdings: {pre_holdings} cikanlar: {cikanlar}")
    open("/Users/alimacpc/fon/debug.txt", "w").write(f"d_weights len: {len(d_weights)} prev_day: {prev_day} pre: {list(pre_holdings.keys())} t: {t_list} c: {cikanlar}")
    
    # Reverse map for checking if a drop was due to a clone winner
    clone_to_winner = {}
    for winner, clones in defeated_clones_map.items():
        for c in clones:
            clone_to_winner[c] = winner
            
    if not cikanlar:
        bolum3_str += "✅ Satılacak veya eksiltilecek herhangi bir portföy varlığı bulunmamaktadır.\n"
    else:
        for c in cikanlar:
            winner = clone_to_winner.get(c)
            if winner and winner in t_list:
                tag = f"(Yerini klonu {winner}'a/e bıraktı)"
                em = "🥊"
            else:
                tag = "(Listeden düştü)"
                em = "🔴"
            bolum3_str += f"▪️ {em} {c} {tag}\n"

    risk_warning = get_portfolio_correlation(top_final_df, all_etf_pct, macro_pct, macro_names)
    bolum5_str = "💼 <b>BÖLÜM 5: RİSK PARAMETRELERİ</b>\n\n"
    clean_risk = str(risk_warning).replace("⚠️ <b>RİSK VE MARUZİYET ANALİZİ</b>\n", "").strip()
    clean_risk = clean_risk.replace("RİSK UYARISI:", "KRİTİK YOĞUNLAŞMA:")
    bolum5_str += clean_risk + "\n"

    try:
        with open("/Users/alimacpc/fon/last_model_portfoy.txt", "w", encoding="utf-8") as f:
            import json
            json.dump({
                "bolum_2": bolum2_str,
                "bolum_3": bolum3_str,
                "bolum_4": bolum4_str,
                "bolum_5": bolum5_str
            }, f, ensure_ascii=False)
    except Exception as e:

        print("Model portfoy yazilirken hata: ", e)

    final_end_msg = "\\n\\n" + bolum2_str + "\\n" + bolum3_str + "\\n" + bolum4_str + "\\n" + bolum5_str + "\\n\\n"


    
    top3_kodlari = top_final_df['Kod'].tolist()
    top3_pct = pd.DataFrame()
    if top3_kodlari:
        try:
            import yfinance as yf
            df_top3 = yf.download(top3_kodlari, period="1mo", progress=False, threads=False, auto_adjust=False)
            if hasattr(df_top3.columns, 'levels'):
                top3_close = df_top3['Adj Close'] if 'Adj Close' in df_top3.columns else df_top3['Close']
            else:
                top3_close = pd.DataFrame({top3_kodlari[0]: df_top3['Adj Close'] if 'Adj Close' in df_top3.columns else df_top3['Close']})
            top3_pct = top3_close.pct_change().dropna()
        except:
            pass

    msg += "───────────────\n"
    msg += "🔬 <b>MODEL PORTFÖY (TOP 10 SEPETİ) DETAYLI ANALİZİ</b>\n"
    msg += "───────────────\n"


    # Her fonun kartına numara + kelly ağırlığı gömülecek — ayrı özet bloku yok
    holdings_ref = port.get("holdings", {}) if 'port' in dir() else {}
    today_ref = datetime.now().strftime('%Y-%m-%d')

    for card_no, (idx, row) in enumerate(all_top10_df.iterrows(), start=1):
        ad = str(row.get('Ad', ''))[:20].strip()
        if ad.count('(') > ad.count(')'): ad += ')'
        
        m1 = f"%{row['1_hafta']:.2f}"
        m3 = f"%{row['2_hafta']:.2f}"
        m6 = f"%{row['3_hafta']:.2f}"
        y1 = f"%{row['1_ay']:.2f}"
        
        d1_val = float(row.get('1_gun', 0))
        d5_val = float(row.get('5_gun', 0))
        m_alf = float(row.get('mtf_alpha_score', 0))
        
        fark_1h = float(row['1_hafta']) - 1.0
        fark_1a = float(row['1_ay']) - 4.0
        kiyas_1h = "🟢 Yendi" if fark_1h > 0 else "🔴 Yenildi"
        kiyas_1a = "🟢 Yendi" if fark_1a > 0 else "🔴 Yenildi"
        f_1h_str = f"%+{fark_1h:.2f}" if fark_1h > 0 else f"%{fark_1h:.2f}"
        f_1a_str = f"%+{fark_1a:.2f}" if fark_1a > 0 else f"%{fark_1a:.2f}"

        mdd = float(row['max_dd_1m'])
        mdd_icon = "🟢 (Düşük Risk)" if mdd > -5.0 else "🔸 (Orta Risk)" if mdd > -12.0 else "🔴 (Yüksek Risk)"
        
        z = float(row['z_score_1m'])
        if z > 2.0:
            isi_str = "🔴 Aşırı Isınmış (Zirve)"
            aksiyon = "⚠️ Kâr satışı düşünülebilir. Yeni maliyetlenme çok riskli."
        elif z > 1.0:
            isi_str = "🟡 Isınıyor"
            aksiyon = "⚖️ Temkinli/Kademeli alım denenebilir."
        elif z < -1.0:
            isi_str = "🔵 Soğuk/Dipten Dönüş"
            aksiyon = "🏹 Fırsat bölgesi olabilir (Dipten dönüş)."
        else:
            isi_str = "🟢 Normal/Dengeli"
            aksiyon = "✅ Kademeli alım için uygun bölge."

        ret1m = float(row.get('1_ay', 0.0))  # Kıyaslama 1 aylık TEFAS'la yapılmalı!
        ret1w = float(row.get('1_hafta', 0.0))
        dyn_bench = get_dynamic_tefas_benchmarks()
        beats = []
        tefas_str = ""
        
        if dyn_bench:
            for t_sym, t_ret in dyn_bench.items():
                if ret1m > t_ret:
                    beats.append(f"{t_sym} (%{t_ret})")
            if len(beats) == len(dyn_bench) and len(dyn_bench) > 0:
                tefas_str = f"🔥 TEFAS Bükücü (Fon 1H: %{ret1w:.1f} | 1A: %{ret1m:.1f}): Liderlerin tamamı ({', '.join([b.split(' ')[0] for b in beats])}) aşıldı!"
            elif len(beats) > 0: 
                tefas_str = f"⚡ TEFAS Kıyası (Fon 1H: %{ret1w:.1f} | 1A: %{ret1m:.1f}): {', '.join(beats)} geçildi."
            elif len(dyn_bench) > 0: 
                liderler = ", ".join([f"{k} (%{v})" for k, v in list(dyn_bench.items())[:3]])
                tefas_str = f"🐢 TEFAS Kıyası (Fon 1H: %{ret1w:.1f} | 1A: %{ret1m:.1f}): Liderlerin ({liderler}) gerisinde."
        else:
            if ret1m > 14.8: beats.append("PHE")
            if ret1m > 12.0: beats.append("TLY")
            if ret1m > 11.0: beats.append("PBR")
            if len(beats) == 3: tefas_str = f"🔥 TEFAS Bükücü (Fon 1H: %{ret1w:.1f} | 1A: %{ret1m:.1f}): PBR, TLY ve PHE aşıldı!"
            elif len(beats) > 0: tefas_str = f"⚡ TEFAS Kıyası (Fon 1H: %{ret1w:.1f} | 1A: %{ret1m:.1f}): {', '.join(beats)} geçildi."
            else: tefas_str = f"🐢 TEFAS Kıyası (Fon 1H: %{ret1w:.1f} | 1A: %{ret1m:.1f}): Yerli liderlerin gerisinde."
            
        ad_lower = str(row['Ad']).lower()
        if 'oil' in ad_lower or 'crude' in ad_lower: dayanak_str = 'Ham Petrol (WTI/Brent)'
        elif 'energy' in ad_lower or 'gas' in ad_lower: dayanak_str = 'Ağır Enerji / Doğalgaz'
        elif 'gold' in ad_lower: dayanak_str = 'Fiziki Altın / Madencilik'
        elif 'silver' in ad_lower: dayanak_str = 'Fiziki Gümüş / Madencilik'
        elif 'tech' in ad_lower or 'software' in ad_lower: dayanak_str = 'Yüksek Teknoloji (IT)'
        elif 'semi' in ad_lower or 'chip' in ad_lower: dayanak_str = 'Yarı İletken Sektörü'
        elif 'bio' in ad_lower or 'genomic' in ad_lower: dayanak_str = 'Biyoteknoloji Endüstrisi'
        elif 'health' in ad_lower or 'medical' in ad_lower: dayanak_str = 'Sağlık Sektörü (Geniş)'
        elif 'fin' in ad_lower or 'bank' in ad_lower: dayanak_str = 'Banka ve Finans'
        elif 'real estate' in ad_lower or 'reit' in ad_lower: dayanak_str = 'Gayrimenkul (GYO)'
        elif 'agri' in ad_lower or 'food' in ad_lower: dayanak_str = 'Tarım ve Gıda'
        elif 'commodity' in ad_lower or 'metals' in ad_lower: dayanak_str = 'Emtia Sepeti / Maden'
        elif 'shipping' in ad_lower or 'tanker' in ad_lower: dayanak_str = 'Deniz Nakliyat / Lojistik'
        elif 'dividend' in ad_lower or 'yield' in ad_lower: dayanak_str = 'Yüksek Temettü Endeksi'
        else: dayanak_str = 'Tematik ABD Endeksi'

        korel_cat = row.get('Category', 'Bilinmiyor')
        corr_1h, corr_1a = get_corr_strings(row['Kod'], default_korel=korel_cat)
            
        puan = int(row.get('Toplam Puan', 0))
        h_m = int(row.get('Haftalik_Master_Sira', 0))
        g_m = int(row.get('Gunluk_Master_Sira', 0))
        
        t_str = " ☢️ (Toksik / Kaldıraçlı)" if row.get('is_toxic', False) else ""
        dayanak_et = extract_dayanak(row['Ad'])
        is_elim = bool(row.get('is_eliminated', False))
        if is_elim:
            orig_w = float(row.get('original_weight', 0))
            msg += f"\n🔹 <b>{card_no}. {row['Kod']}</b> — ❌ ELENDİ (%10 Eşiği Altı | Orijinal: %{orig_w:.1f})\n"
        else:
            w_card = float(row.get('final_weight', 0))
            if row['Kod'] in holdings_ref:
                etiket_card = "🤝 Elinde Tut"
            else:
                etiket_card = "🟢 Yeni Alım"
            msg += f"\n🔹 <b>{card_no}. {row['Kod']}</b> — ⭐ Kelly: <b>%{w_card:.1f}</b> | {etiket_card}\n"
        msg += f"   ㄴ 🎯 Dayanak: {dayanak_et}{t_str} | {dayanak_str} | {korel_cat}\n"
        msg += f"   ㄴ 🧮 Karma Puan: {puan} (Günlük S: #{g_m} + Haftalık S: #{h_m})\n"
        
        alf = float(row.get('mtf_alpha_score', 0))
        if isinstance(row.get('daily_returns_5d'), list):
            import pandas as pd
            d_strs = []
            for i, dv in enumerate(reversed(row['daily_returns_5d']), 1):
                v_s = f"🟢%{dv:.1f}" if dv > 0 else (f"🔴%{abs(dv):.1f}" if dv < 0 else f"⚪️%0.0")
                real_idx = 6 - i  # 1G -> day5, 2G -> day4 vb.
                rk = row.get(f'day{real_idx}_rank')
                rk_s = f" ({int(rk)})" if pd.notna(rk) else ""
                d_strs.append(f"{i}G:{v_s}{rk_s}")
            msg += f"   ㄴ 📅 Günlük Akış (Master Sıra: #{g_m} | Raw Puan: {alf:.0f})\n"
            msg += f"      " + "\n      ".join(d_strs) + "\n"

        w1_pct = float(row.get('1_hafta_izo', 0))
        w2_pct = float(row.get('2_hafta_izo', 0))
        w3_pct = float(row.get('3_hafta_izo', 0))
        w4_pct = float(row.get('4_hafta_izo', 0))
        
        w1_s = f"🟢%{w1_pct:.1f}" if w1_pct > 0 else (f"🔴%{abs(w1_pct):.1f}" if w1_pct < 0 else f"⚪️%0.0")
        w2_s = f"🟢%{w2_pct:.1f}" if w2_pct > 0 else (f"🔴%{abs(w2_pct):.1f}" if w2_pct < 0 else f"⚪️%0.0")
        w3_s = f"🟢%{w3_pct:.1f}" if w3_pct > 0 else (f"🔴%{abs(w3_pct):.1f}" if w3_pct < 0 else f"⚪️%0.0")
        w4_s = f"🟢%{w4_pct:.1f}" if w4_pct > 0 else (f"🔴%{abs(w4_pct):.1f}" if w4_pct < 0 else f"⚪️%0.0")

        r1 = int(row.get('1_hafta_izo_rank', 0))
        r2 = int(row.get('2_hafta_izo_rank', 0))
        r3 = int(row.get('3_hafta_izo_rank', 0))
        r4 = int(row.get('4_hafta_izo_rank', 0))
        
        h_raw = int(row.get('Haftalik Puan', 0))
        msg += f"   ㄴ 🏆 İzole Sıra (Master Sıra: #{h_m} | Raw Puan: {h_raw})\n"
        msg += f"      1.H:{w1_s} ({r1})\n      2.H:{w2_s} ({r2})\n      3.H:{w3_s} ({r3})\n      4.H:{w4_s} ({r4})\n"

        # Kelly geçmişi sırasını ekle
        current_kelly_list = candidates['Kod'].tolist() if 'candidates' in locals() else []
        rank_t0 = f"#{current_kelly_list.index(row['Kod']) + 1}" if row['Kod'] in current_kelly_list else "-"
        rank_t1 = f"#{kelly_t1.index(row['Kod']) + 1}" if row['Kod'] in kelly_t1 else "-"
        rank_t2 = f"#{kelly_t2.index(row['Kod']) + 1}" if row['Kod'] in kelly_t2 else "-"
        rank_t3 = f"#{kelly_t3.index(row['Kod']) + 1}" if row['Kod'] in kelly_t3 else "-"
        msg += f"   ㄴ 🕰️ Kelly Sırası: Bugün: {rank_t0} | T-1: {rank_t1} | T-2: {rank_t2} | T-3: {rank_t3}\n"

        msg += f"   ㄴ 🔗 Korelasyon (1H): {corr_1h}\n"
        msg += f"   ㄴ 🔗 Korelasyon (1A): {corr_1a}\n"
        if tefas_str:
            msg += f"   ㄴ {tefas_str}\n"
        
        msg += get_risk_block(row)
        
        msg += f"   ㄴ 📝 Aksiyon: {aksiyon.replace(' (Kâr beyana tabi)','').replace('💡 Aksiyon Planı: ','').replace('⚖️ ','').replace('⚠️ ','').replace('✅ ','').replace('🏹 ','').strip()} (Kâr beyana tabi)\n\n"





    # removed bottom_msg since it's already appended
    stat_tefas = len(top_candidates)
    stat_unique = len(approved_indices)
    stat_final = len(top_final_df)
    
    taranan = len(df_res)
    filtrelenen_sayi = 5093 - taranan if taranan > 2000 else len(TICKERS) - taranan
    
    # TEFAS Mutlak Getiri botunun her gün ürettiği yerel rapordan saniyeler içinde dinamik okunur.
    dyn_bench_1w = get_dynamic_tefas_benchmarks_1w()
    
    if dyn_bench_1w:
        b_sym = list(dyn_bench_1w.keys())[0]
        b_val = list(dyn_bench_1w.values())[0]
        tefas_label = f"[{b_sym} %{b_val:.1f} Haftalık] Kralını"
    else:
        tefas_label = "TEFAS Haftalık Kralını"
    
    funnel_str = f"""
📊 <b>Algoritma Eliminasyon Özeti:</b>
1️⃣ <b>TEFAS Barajı:</b> {taranan} fondan {tefas_label} geçebilen <b>{stat_tefas} Fon</b> listeye girdi.
2️⃣ <b>1/N Kelly Gladyatör:</b> Ağırlık eşiğinin (1/N) altında kalan zayıf fonlar elendi ➜ <b>{stat_1n_survivors} Güçlü Fon</b> hayatta kaldı.
3️⃣ <b>Klon Ayıklama:</b> Birebir aynı varlığa odaklanan zayıf klonlar çıkarıldı ➜ <b>{stat_unique} Benzersiz Fon</b> arenaya dizildi.
4️⃣ <b>Emtia Filtresi:</b> Fiziksel dayanaklı {len(dropped_emtia)} adet maden/tarım fonu elendi ➜ <b>{stat_non_emtia} Fon</b> yarışa devam ediyor.
5️⃣ <b>Top10 ve %10 Kuralı:</b> Zirve Top 10 seçildi, %10 zayıf ağırlıklar kesildi ➜ <b>{stat_final} Fonluk</b> altın sepet!
"""
    
    tefas_codes_original = df_filtered[df_filtered.apply(is_portfoy_eligible, axis=1)].sort_values(by="Toplam Puan", ascending=True)['Kod'].tolist()
    kelly_ordered_codes = top_candidates['Kod'].tolist()
    kelly_pass_codes = top_candidates.loc[valid_indices_kelly_backup, 'Kod'].tolist()
    clone_dropped_codes = [c for clist in defeated_clones_map.values() for c in clist]
    loser_to_winner_map = {loser: winner for winner, losers in defeated_clones_map.items() for loser in losers}
    top10_codes = top_final_df['Kod'].tolist()

    for t_kod in all_tickers:
        f_lines = []
        if t_kod in tefas_codes_original:
            t_rnk = tefas_codes_original.index(t_kod) + 1
            f_lines.append(f"   ㄴ 1️⃣ TEFAS Barajı: ✅ (#{t_rnk})")
        else:
            try:
                r_k = df_filtered[df_filtered['Kod'] == t_kod].iloc[0]
                reason = get_eligibility_reason(r_k)
            except:
                reason = "Baraj Altı"
            f_lines.append(f"   ㄴ 1️⃣ TEFAS Barajı: ❌ ({reason})")
            
        if t_kod in tefas_codes_original:
            k_rnk = kelly_ordered_codes.index(t_kod) + 1 if t_kod in kelly_ordered_codes else "-"
            if t_kod in kelly_pass_codes:
                f_lines.append(f"   ㄴ 2️⃣ 1/N Kelly Gladyatör: ✅ (#{k_rnk})")
            else:
                f_lines.append(f"   ㄴ 2️⃣ 1/N Kelly Gladyatör: ❌ (#{k_rnk})")
                
        if t_kod in clone_dropped_codes:
            winner = loser_to_winner_map.get(t_kod, '?')
            f_lines.append(f"   ㄴ 3️⃣ Klon Ayıklama: ❌ (Yerine {winner} seçildi)")
            
        if t_kod in dropped_emtia:
            f_lines.append(f"   ㄴ 4️⃣ Emtia Filtresi: ❌")
            
        if t_kod in top10_codes:
            rnk = top10_codes.index(t_kod) + 1
            f_lines.append(f"   ㄴ 5️⃣ Top10 ve %10 Kuralı: 👑 SEÇİLDİ (#{rnk})")
        elif t_kod in kelly_pass_codes and t_kod not in clone_dropped_codes and t_kod not in dropped_emtia:
            f_lines.append(f"   ㄴ 5️⃣ Top10 ve %10 Kuralı: ❌ (Hacim Dışı)")
            
        f_s = "\n" + "\n".join(f_lines) + "\n"
            
        msg = msg.replace(f" {{FUNNEL_{t_kod}}}", f_s)
        msg = msg.replace(f"{{FUNNEL_{t_kod}}}", f_s)

    msg += funnel_str
    msg += "\n\n" + final_end_msg
    
    analiz_id = datetime.now().strftime('%Y%m%d-%H%M')
    msg += f"\n───────────────\n"
    msg += f"📎 ID: #{analiz_id} | 💡 {taranan} ABD ETF'i tarandı ({filtrelenen_sayi} Junk Elendi).\n"
    msg += "⚠️ TSİ 16:30-23:00 arası aktiftir. Limit emir önerilir."
    return msg


def format_mega_message(df_res):
    import pandas as pd
    from datetime import datetime
    
    if df_res.empty:
        return "⚠️ Mega ETF verisi bulunamadı."
        
    now_str = datetime.now().strftime('%Y-%m-%d')
    msg = f"🗽 <b>ABD MEGA ETF RADARI (5000+ FON İÇİNDEN)</b>\n"
    msg += f"<i>Filtre: Toksik Ayıklama + Benchmark Katlama + 4 Farklı İZOLE Hafta Puan Liderliği</i>\n\n"
    
    macro_tickers = [
        "SPY", "QQQ", "DIA", "IWM", "XLK", "SMH", "XBI", "XLF", "XLV", 
        "XLE", "XLI", "VNQ", "XLY", "DBC", "DBA", "USO", "BNO", "GLD", 
        "SLV", "IBIT", "SCHD", "TLT", "VWO", "VEA"
    ]
    bench_1m_map = {}
    try:
        import yfinance as yf
        df_macro = yf.download(macro_tickers, period="1mo", progress=False, threads=False, auto_adjust=False)
        macro_cl = df_macro['Adj Close'] if 'Adj Close' in df_macro.columns else df_macro['Close']
        for x_t in macro_tickers:
            try:
                c_data = macro_cl[x_t].dropna()
                bench_1m_map[x_t] = ((c_data.iloc[-1] / c_data.iloc[0]) - 1) * 100.0 if len(c_data) > 10 else 0.0
            except:
                bench_1m_map[x_t] = 0.0
    except Exception as e:

        msg += f"⚠️ Makro Benchmarks çekilemedi: {e}\n\n"

    # Toksik ve Kaldıraçlı Yasaklı Kelimeler
    banned_keywords = ["short", "bear", "inverse", "-2x", "-3x", "2x", "3x", "vix", "direxion daily", "ultra"]
    
    # Emtia Benchmarks
    emtia_benchmarks = ['USO', 'BNO', 'GLD', 'SLV', 'DBA', 'DBC']
    
    df_filtered_list = []
    
    for _, row in df_res.iterrows():
        bench = row.get('Benchmark', 'SPY')
        
        # Filtre 0: Emtia Yasaklama
        if bench in emtia_benchmarks:
            continue
            
        # Filtre 1: Toksik filtre
        if row.get('is_toxic', False): continue
        ad_lower = str(row.get('Ad', '')).lower()
        if any(kw in ad_lower for kw in banned_keywords): continue
        
        # Filtre 2: Hareketsiz veya Verisiz ETF'leri Eleme
        if pd.isna(row.get('1_gun')) or pd.isna(row.get('1_hafta')): continue
        if row['1_gun'] == 0 and row['1_hafta'] == 0: continue
            
        bench = row.get('Benchmark', 'SPY')
        bench_ret = bench_1m_map.get(bench, 0.0)
        etf_ret = float(row.get('1_ay', 0.0))
        
        # Filtre 3: Kendi Endeksini Aynen Yenmek Zorunda + Sıfır Üzerinde Getiri Zorunluluğu
        if etf_ret <= max(0.0, bench_ret):
            continue
            
        # Filtre 4: Son 1 Hafta Negatif Olmasın (Güncel Momentum Düşüşte Olmasın)
        if float(row.get('1_hafta', 0.0)) < 0.0:
            continue
            
        df_filtered_list.append(row)
        
    df_filtered = pd.DataFrame(df_filtered_list)
    
    if df_filtered.empty:
        msg += "⚠️ <b>HİÇBİR FON MEGA FİLTREMİZİ (Endeksini ve Sıfırı Aşma) GEÇEMEDİ!</b>\n"
    else:
        # Sort by Karma Puan (Toplam Puan is already computed in fetch_and_score_etfs for the entire dataset)
        # Toplam Puan represents rank sum of 1H, 2H, 3H, 1M, so smaller is better.
        top_mega = df_filtered.sort_values(by="Toplam Puan", ascending=True).head(5)
        
        msg += f"✅ <b>ONAYLANAN MEGA LİDERLER (İlk 5 Momentum)</b>\n"
        
        rank = 1
        for idx, row in top_mega.iterrows():
            puan = int(row.get('Toplam Puan', 0))
            kod = row['Kod']
            ad = str(row.get('Ad', 'Bilinmiyor'))[:20].strip()
            if ad.count('(') > ad.count(')'): ad += ')'
            
            m1 = row.get('1_hafta_izo', 0)
            m2 = row.get('2_hafta_izo', 0)
            m3 = row.get('3_hafta_izo', 0)
            m4 = row.get('4_hafta_izo', 0)
            
            m1_s = f"%+{m1:.1f}" if m1>0 else f"%{m1:.1f}"
            m2_s = f"%+{m2:.1f}" if m2>0 else f"%{m2:.1f}"
            m3_s = f"%+{m3:.1f}" if m3>0 else f"%{m3:.1f}"
            m4_s = f"%+{m4:.1f}" if m4>0 else f"%{m4:.1f}"
            
            p_str = f"{puan} ☄️ (Ultra)" if puan < 1000 else str(puan)
            
            bench = row.get('Benchmark', 'SPY')
            bench_ret = bench_1m_map.get(bench, 0.0)
            cat = row.get('Category', 'Bilinmiyor')
            
            sharpe = row.get('sharpe', 0)
            mdd = row.get('max_dd_1m', 0)
            z = row.get('z_score_1m', 0)
            
            dayanak_et = extract_dayanak(row.get('Ad', ''))
            msg += f"▪️ <b>{rank}. {kod}</b> 🎯 [Dayanak: {dayanak_et}] ({ad}) | Puan: {p_str}\n"
            msg += f"   ㄴ 📈 <b>1.H:</b>{m1_s} | <b>2.H:</b>{m2_s} | <b>3.H:</b>{m3_s} | <b>4.H:</b>{m4_s}\n"
            msg += f"   ㄴ ⚔️ <b>Karşılaştırma:</b> Kümülatif 1A %{row.get('1_ay',0):.1f} vs {bench} %{bench_ret:.1f} ({cat})\n"
            msg += f"   ㄴ ⚖️ <b>Risk Metrik:</b> Sharpe: {sharpe:.1f} | MaxDD: %{mdd:.1f} | Z-Skor: {z:.1f}\n\n"
            rank += 1
            
    analiz_id = datetime.now().strftime('%Y%m%d-%H%M')
    msg += f"───────────────\n"
    msg += f"📎 ID: #{analiz_id} | 💡 {len(df_res)} Mega ETF tarandı.\n"
    msg += "⚠️ Mega Tarama kantitatif otonom bir sistemdir. Limit emir önerilir."
    return msg

def get_v4_unified_report(*args, **kwargs):
    import json
    import os
    from datetime import datetime
    import us_paper_trader
    
    bolum_2 = ""
    bolum_3 = ""
    bolum_4 = ""
    bolum_5 = ""
    if os.path.exists("/Users/alimacpc/fon/last_model_portfoy.txt"):
        try:
            with open("/Users/alimacpc/fon/last_model_portfoy.txt", "r", encoding="utf-8") as f:
                d = json.load(f)
                bolum_2 = d.get("bolum_2", "")
                bolum_3 = d.get("bolum_3", "")
                bolum_4 = d.get("bolum_4", "")
                bolum_5 = d.get("bolum_5", "")
        except: pass

    paper = us_paper_trader.get_paper_trader_report()
    bolum_1 = paper.get("bolum_1", "")
    
    analiz_id = datetime.now().strftime('%Y%m%d-%H%M')
    db_path = "/Users/alimacpc/fon/mega_etf_database.json"
    if os.path.exists(db_path):
        mtime = os.path.getmtime(db_path)
        db_dt = datetime.fromtimestamp(mtime)
    else:
        db_dt = datetime.now()
        
    ay_tr = ['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık']
    tarih_str = f"{db_dt.day} {ay_tr[db_dt.month-1]} {db_dt.year} | {db_dt.strftime('%H:%M')}"

    msg = f"🛡️ <b>ANTIGRAVITY | MODEL PORTFÖY RAPORU</b>\n"
    msg += f"Veritabanı Güncellemesi: {tarih_str} | ID: #{analiz_id}\n"
    msg += f"Strateji: Kelly (T+0 Direkt Alım) / %5 Histerezis (Dinamik Eşik)\n"
    msg += "───────────────\n"
    msg += f"{bolum_1}\n"
    msg += "───────────────\n"
    msg += f"{bolum_2}"
    msg += "───────────────\n"
    msg += f"{bolum_3}"
    msg += "───────────────\n"
    msg += f"{bolum_4}"
    msg += "───────────────\n"
    msg += f"{bolum_5}"
    msg += "───────────────\n"
    
    return msg

# Removed alias
format_mega_message = get_v4_unified_report
format_mutlak_message = get_v4_unified_report

def send_etf_report_to_telegram(chat_id, token, status_msg_id=None, mode="mutlak"):
    if status_msg_id:
        try:
            if mode == "mega":
                mode_text = "Ultra Performans (5000+ ETF)"
            else:
                mode_text = "Mutlak Getiri" if mode == "mutlak" else "Piyasa Görece"
                
            requests.post(f"https://api.telegram.org/bot{token}/editMessageText", json={
                "chat_id": chat_id,
                "message_id": status_msg_id,
                "text": f"📊 ABD {mode_text} Filtresi hesaplanıyor... Lütfen bekleyin ⏳"
            })
        except: pass
        
    df_res = fetch_and_score_etfs()

    if mode == "mega":
        msg = format_mega_message(df_res)
    elif mode == "mutlak":
        df_mutlak = df_res[df_res['is_mutlak'] == True].copy()
        df_elenen = df_res[df_res['is_mutlak'] == False].copy()
        msg = format_mutlak_message(df_mutlak, df_elenen)
    else:
        msg = format_piyasa_message(df_res)
    
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    
    if len(msg) <= 4000:
        payload = {
            "chat_id": chat_id,
            "text": msg,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        requests.post(url, json=payload)
    else:
        parts = []
        current_part = ""
        for line in msg.split("\n"):
            if len(current_part) + len(line) + 1 > 4000:
                parts.append(current_part)
                current_part = line + "\n"
            else:
                current_part += line + "\n"
        if current_part:
            parts.append(current_part)
            
        for i, p in enumerate(parts):
            if not p.strip(): continue
            payload = {
                "chat_id": chat_id,
                "text": p,
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            }
            requests.post(url, json=payload)
            import time; time.sleep(0.5)
    
    if status_msg_id:
        try:
            requests.post(f"https://api.telegram.org/bot{token}/deleteMessage", json={
                "chat_id": chat_id,
                "message_id": status_msg_id
            })
        except: pass

if __name__ == "__main__":
    import sys
    mode = "mega" if "--mega" in sys.argv else ("piyasa" if "--piyasa" in sys.argv else "mutlak")
    
    df_res = fetch_and_score_etfs()
    
    if mode == "mega":
        print(format_mega_message(df_res))
    elif mode == "mutlak":
        df_mutlak = df_res[df_res['is_mutlak'] == True].copy()
        df_elenen = df_res[df_res['is_mutlak'] == False].copy()
        print(format_mutlak_message(df_mutlak, df_elenen))
    else:
        print(format_piyasa_message(df_res))
