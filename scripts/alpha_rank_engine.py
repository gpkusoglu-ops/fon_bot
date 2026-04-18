import pandas as pd
import numpy as np
import json
import glob
import os
import tefas
import yfinance as yf
from datetime import datetime, timedelta
import time
import warnings
import signal

def timeout_handler(signum, frame):
    raise TimeoutError("TEFAS API Timeout (Soket askıda kaldı)")

warnings.filterwarnings("ignore")

# --- Configuration & Benchmarks ---
DAILY_DEPOSIT_RATE_PERCENT = 0.137 # ~50% APR

# Multi-day escalation weights
WEIGHTS = {
    1: 0.35, # 1D Alpha (Most recent)
    2: 0.25, # 2D Alpha
    3: 0.20, # 3D Alpha
    4: 0.10, # 4D Alpha
    5: 0.10  # 5D Alpha
}

def load_latest_fintables():
    files = glob.glob("/Users/alimacpc/fon/Fintables_Analiz_Raporu_*.xlsx")
    if not files:
        raise FileNotFoundError("Hiçbir Fintables Raporu Yok")
    latest = max(files, key=os.path.getctime)
    return pd.read_excel(latest)

def assign_benchmark(kod, semsiye, fon_adi):
    k = str(kod).upper()
    s = str(semsiye).lower()
    f = str(fon_adi).lower()
    
    # Özel İstisnalar (İçeriği hisse taşıyan Serbest Fonlar)
    if k == "DFI": return "XU100.IS" # BIST ağırlıklı (%55)
    if k == "PPS": return "^SPX"     # Yabancı hisse ağırlıklı (%50+)
    
    if "değişken" in s: return "XU100.IS"
    if "petrol" in f: return "BZ=F"
    if "emtia" in f: return "DBC"
    if "borçlanma" in s or "para piyasası" in s or "katılım" in s: return "MEVDUAT"
    if "serbest" in s:
        if "hisse" in f or "pay" in f or "borsa" in f: return "XU100.IS"
        if "altın" in f or "kıymetli" in f: return "GC=F"
        if "yabancı" in f or "eurobond" in f: return "MEVDUAT" 
        return "MEVDUAT" 
    
    if "hisse" in s or "hisse" in f: return "XU100.IS"
    if "kıymetli" in s or "altın" in f: return "GC=F"
    if "gümüş" in f: return "SI=F"
    
    return "MEVDUAT"

def fetch_robust_tefas(start_date, end_date):
    cache_file = "/Users/alimacpc/fon/tefas_cache.csv"
    today_str = datetime.now().strftime("%Y-%m-%d")
    
    # Eğer önbellek dosyası varsa ve bugün değiştirilmişse, direkt diskten oku.
    # Bu sayede gün içinde defalarca (15dk süren) crawler çalıştırmak zorunda kalmayız.
    if os.path.exists(cache_file):
        mtime = datetime.fromtimestamp(os.path.getmtime(cache_file)).strftime("%Y-%m-%d")
        if mtime == today_str:
            print("💾 Önbellekten güncel TEFAS verisi yükleniyor (Bugün zaten çekilmiş)...")
            df = pd.read_csv(cache_file)
            df["date"] = pd.to_datetime(df["date"])
            return df
            
    print(f"🌐 TEFAS verileri güncelleniyor: {start_date} - {end_date} (Parçalı indirme...)")
    crawler = tefas.Crawler()
    
    # Generate daily dates to avoid massive chunk timeouts
    # Reset status
    status_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp_heikin_status.txt")
    try:
        with open(status_file, "w") as f: f.write("⏳ PUMA Veri Ağı: TEFAS (Aylık) Geçmişi İndiriliyor...")
    except: pass
    
    dates = pd.date_range(start=start_date, end=end_date).strftime("%Y-%m-%d").tolist()
    
    dfs = []
    
    # Set our custom timeout handler
    signal.signal(signal.SIGALRM, timeout_handler)
    
    total_dates = len(dates)
    for i, d in enumerate(dates):
        try:
            # 25% ile 50% arasını TEFAS tarihleri için bölüştür
            pct = 25 + int(((i+1)/total_dates) * 25)
            try:
                with open(status_file, "w") as f: f.write(f"⏳ [%{pct}] PUMA Veri Ağı: TEFAS (Aylık) Geçmişi Taranıyor...")
            except: pass
            
            signal.alarm(60) # 60 saniye içinde cevap gelmezse patlat
            temp_df = crawler.fetch(start=d, end=d, columns=["date", "code", "price", "number_of_shares"])
            signal.alarm(0) # Başarılı olursa timer'ı iptal et
            
            if temp_df is not None and not temp_df.empty:
                dfs.append(temp_df)
        except TimeoutError as te:
            print(f"[{d}] TEFAS Zaman Aşımı. Pass geçiliyor...")
            signal.alarm(0)
        except Exception as e:
            signal.alarm(0)
            pass # Skip missing days (weekends, holidays)
        time.sleep(0.5) # Be gentle on the API
        
    if not dfs:
        raise ValueError("TEFAS'tan hiçbir veri dönmedi!")
        
    df = pd.concat(dfs, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(by="date")
    
    # Save to Cache
    df.to_csv(cache_file, index=False)
    
    return df

def fetch_benchmark_history(dates):
    status_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp_heikin_status.txt")
    try:
        with open(status_file, "w") as f: f.write("⏳ [%60] PUMA Veri Ağı: Makro Endeksler (YFinance) Çekiliyor...")
    except: pass
    print("YFinance: Dayanak Endeksler (BIST, Altın, Brent) senkronize ediliyor...")
    start_dt = pd.to_datetime(dates[0]) - timedelta(days=5) 
    end_dt = pd.to_datetime(dates[-1]) + timedelta(days=2)
    
    tickers = ["XU100.IS", "GC=F", "SI=F", "BZ=F", "DBC", "^SPX"]
    data = yf.download(tickers, start=start_dt.strftime("%Y-%m-%d"), end=end_dt.strftime("%Y-%m-%d"), progress=False)["Close"]
    data = data.ffill().bfill()
    
    bm_prices = {}
    for t in tickers:
        bm_prices[t] = []
        for d in dates:
            d_ts = pd.Timestamp(d)
            if d_ts in data.index:
                val = data.loc[d_ts, t]
            else:
                past_dates = data.index[data.index <= d_ts]
                if not past_dates.empty:
                    val = data.loc[past_dates[-1], t]
                else:
                    val = data.iloc[0][t] if not data.empty else 1.0
            if isinstance(val, pd.Series):
                val = val.iloc[0]
            bm_prices[t].append(float(val))
            
    return bm_prices

def calc_ema(prices, period=5):
    """
    Standard TradingView / Pine Script EMA Definition.
    Requires 'period' number of prices to seed the Simple Moving Average (SMA).
    Then: EMA = (Price - Prev_EMA) * multiplier + Prev_EMA
    """
    if len(prices) < period:
        return [0.0] * len(prices) # Not enough data
        
    ema_array = []
    multiplier = 2 / (period + 1)
    
    # Calculate SMA for the first window to seed the EMA
    sma_seed = sum(prices[:period]) / period
    
    # Pad the start with 0 until the seed
    for i in range(period - 1):
        ema_array.append(0.0) 
        
    ema_array.append(sma_seed)
    
    # Calculate rest
    for i in range(period, len(prices)):
        price = prices[i]
        ema_prev = ema_array[-1]
        ema_curr = ((price - ema_prev) * multiplier) + ema_prev
        ema_array.append(ema_curr)
        
    return ema_array

def execute_alpha_engine():
    df_fintables = load_latest_fintables()
    
    # We need ~20 days of data to properly seed an EMA5 and get the last 5 days of actual sequence
    end = datetime.now()
    start = end - timedelta(days=20)
    
    df_tefas = fetch_robust_tefas(start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d"))
    valid_dates = sorted(list(df_tefas["date"].unique()))
    
    if len(valid_dates) < 6:
        # If still < 6 days, just fallback gracefully so we don't crash the whole bot report
        return pd.DataFrame()
        
    # We care about the final 6 days (T0 and T-1 to T-5)
    eval_dates = valid_dates[-6:]
    bm_prices = fetch_benchmark_history(eval_dates)
    
    status_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp_heikin_status.txt")
    try:
        with open(status_file, "w") as f: f.write("⏳ [%75] PUMA Skorlaması: Matris Analizleri Yapılıyor...")
    except: pass
    
    results = []
    
    for _, r in df_fintables.iterrows():
        kod = r.get("Kod")
        semsiye = r.get("Şemsiye", "")
        fon_adi = r.get("fon_adi", "")
        
        f_data = df_tefas[df_tefas["code"] == kod].sort_values("date")
        
        # We need the prices for the eval_dates
        prices_for_eval = []
        shares_for_eval = []
        has_all_data = True
        for d in eval_dates:
            d_row = f_data[f_data["date"] == d]
            if d_row.empty:
                has_all_data = False
                break
            prices_for_eval.append(float(d_row.iloc[0]["price"]))
            sh_val = d_row.iloc[0].get("number_of_shares", 1.0)
            if pd.isna(sh_val): sh_val = 1.0
            shares_for_eval.append(float(sh_val))
            
        if not has_all_data:
            continue
            
        # We also need the full available history for this fund to calculate a proper EMA5
        all_prices = f_data["price"].tolist()
        if len(all_prices) < 6: continue
        
        ema5_array = calc_ema(all_prices, period=5)
        current_price = all_prices[-1]
        current_ema5 = ema5_array[-1]
        
        # EMA Puanlaması (Fiyat EMA'nın ne kadar üzerinde?)
        # % olarak mesafe
        ema_diff_pct = ((current_price - current_ema5) / current_ema5) * 100
        
        # Calculate 1D to 5D cumulative AND daily returns
        p_t0 = prices_for_eval[5]
        s_t0 = shares_for_eval[5]
        cum_returns = {}
        daily_returns = {}
        flows = {}
        for i in range(1, 6):
            # Cumulative returns (T0 compared to T-i)
            p_past = prices_for_eval[5 - i]
            s_past = shares_for_eval[5 - i]
            cum_returns[i] = ((p_t0 - p_past) / p_past) * 100 if p_past > 0 else 0
            flows[i] = ((s_t0 - s_past) / s_past) * 100 if s_past > 0 else 0
            
            # Tek tek günlük getiriler (Daily Returns)
            # i=1 -> Güncel (T0 vs T-1)
            # i=2 -> Dün (T-1 vs T-2) ...
            p_curr_daily = prices_for_eval[6 - i]
            p_prev_daily = prices_for_eval[6 - i - 1]
            daily_returns[i] = ((p_curr_daily - p_prev_daily) / p_prev_daily) * 100 if p_prev_daily > 0 else 0
            
        flow_5d_tl = (s_t0 - shares_for_eval[0]) * p_t0
        flow_1d_tl = (s_t0 - shares_for_eval[4]) * p_t0
            
        bm = assign_benchmark(kod, semsiye, fon_adi)
        bm_returns = {}
        
        for i in range(1, 6):
            if bm == "MEVDUAT":
                bm_returns[i] = DAILY_DEPOSIT_RATE_PERCENT * i
            else:
                bm_past = bm_prices[bm][5 - i]
                bm_t0 = bm_prices[bm][5]
                bm_returns[i] = ((bm_t0 - bm_past) / bm_past) * 100 if bm_past > 0 else 0
                
        # Calculate 1D to 5D Alphas (Devre Dışı - Kullanıcı Puan = Getiri EMA'sı istedi)
        # total_alpha_score = 0
        # for i in range(1, 6):
        #     a_bm = returns[i] - bm_returns[i]
        #     a_mevduat = returns[i] - (DAILY_DEPOSIT_RATE_PERCENT * i)
        #     sub_score = a_bm
        #     if a_mevduat < 0:
        #         sub_score -= abs(a_mevduat) * 2 # Penalty
        #     total_alpha_score += sub_score * WEIGHTS[i]
            
        # Calculate Custom EMA of the DAILY Returns (1D, 2D, 3D, 4D, 5D)
        # As requested by user: tek tek günlük getirilerin EMA'sı.
        # Strict chronological order (Oldest -> Newest): [Daily(5), Daily(4), Daily(3), Daily(2), Daily(1)]
        ema_series = [daily_returns[5], daily_returns[4], daily_returns[3], daily_returns[2], daily_returns[1]]
        ret_ema = ema_series[0] # Seed with oldest
        multiplier = 2 / (5 + 1)
        for v in ema_series[1:]:
            ret_ema = (v * multiplier) + (ret_ema * (1 - multiplier))
            
        ema_diff_pct = ret_ema
        
        # USER REQUEST: Puan exactly equals the EMA of Returns
        total_alpha_score = ret_ema
        
        # Z-Skor Penalty (Devre Dışı)
        # z_skor = pd.to_numeric(r.get("zskor_1ay", 0), errors="coerce")
        # if pd.isna(z_skor): z_skor = 0.0
        # if z_skor > 3.0:
        #     total_alpha_score -= (z_skor - 3.0) * 3
            
        # USER REQUEST: Strict Weekly Deposit filter
        # If the 5-Day Return is worse than sitting in cash (deposit), mark a penalty or flag, but don't drop it from the dataframe completely so Hot Flow can read its score.
        min_5d_deposit_yield = DAILY_DEPOSIT_RATE_PERCENT * 5
        eliminated_by_deposit = cum_returns[5] < min_5d_deposit_yield
        
        # USER REQUEST: Calculate isolated 5-Day Sharpe Ratio for aggressive swing trading logic
        import math
        r_list = [daily_returns[i] for i in range(1, 6)]
        mean_r = sum(r_list) / 5.0
        rf_daily = DAILY_DEPOSIT_RATE_PERCENT
        
        variance = sum((r - mean_r)**2 for r in r_list) / 5.0
        std_r = math.sqrt(variance)
        
        sharpe_5d = 0.0
        if std_r > 0:
            # Scale to weekly (5-day) format instead of heavily inflated annualization
            sharpe_5d = ((mean_r - rf_daily) / std_r) * math.sqrt(5)

        results.append({
            "Kod": kod,
            "5D_Sharpe": sharpe_5d,
            "Şemsiye": semsiye.replace(" Şemsiye Fonu", ""),
            "Benchmark": bm,
            "1D_Ret": daily_returns[1],
            "2D_Ret": daily_returns[2],
            "3D_Ret": daily_returns[3],
            "4D_Ret": daily_returns[4],
            "5D_Ret": daily_returns[5],
            "1D_Flow": flows[1],
            "2D_Flow": flows[2],
            "3D_Flow": flows[3],
            "5D_Flow": flows[5],
            "5D_Flow_TL": flow_5d_tl,
            "1D_Flow_TL": flow_1d_tl,
            "EMA_Dist": ema_diff_pct,
            "MTF_Alpha_Score": total_alpha_score,
            "Data_Count": len(prices_for_eval),
            "Eliminated_By_Deposit": eliminated_by_deposit
        })
        
    res_df = pd.DataFrame(results)
    if not res_df.empty:
        for i in range(1, 6):
            res_df[f"{i}D_Rank"] = res_df[f"{i}D_Ret"].rank(ascending=False, method="min").fillna(9999).astype(int)
            
        res_df["MTF_Alpha_Score"] = res_df["1D_Rank"] + res_df["2D_Rank"] + res_df["3D_Rank"] + res_df["4D_Rank"] + res_df["5D_Rank"]
        res_df["Total_Funds"] = len(res_df)
        res_df = res_df.sort_values(by="MTF_Alpha_Score", ascending=True)
    else:
        res_df = pd.DataFrame()
        
    print("\n👑 EN İYİ 15 MTF ALPHA & EMA MOMENTUM KİMYASI (1D-5D Sıralı Analiz) 👑")
    print(f"{'Kod':<5} | {'Şemsiye':<15} | {'Kıyas':<8} | {'1G Get.':<8} | {'5G Get.':<8} | {'EMA5 Mesafe':<12} | Net Puan")
    print("-" * 80)
    for i, r in res_df.head(15).iterrows():
        print(f"{r['Kod']:<5} | {r['Şemsiye'][:15]:<15s} | {r['Benchmark']:<8s} | %{r['1D_Ret']:<7.2f} | %{r['5D_Ret']:<7.2f} | %{r['EMA_Dist']:<11.2f} | {r['MTF_Alpha_Score']:.2f}")

    return res_df

if __name__ == "__main__":
    execute_alpha_engine()
