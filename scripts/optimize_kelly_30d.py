import pandas as pd
import numpy as np
import os
import sys
from datetime import datetime, timedelta

# Import bot modules for consistent math
sys.path.insert(0, '/Users/alimacpc/fon')
import scripts.alpha_rank_engine as rank
from scripts.kelly_backtester import load_price_history, get_forward_return

DB_PATH = '/Users/alimacpc/fon/tefas_history.db'

def run_30_day_optimization():
    print("🚀 TEFAS 30-GÜNLÜK KELLY MTF BÖLENİ OPTİMİZASYONU")
    prices_df = load_price_history(DB_PATH)
    if prices_df is None or prices_df.empty:
        print("Hata: Veritabanı yüklenemedi.")
        return

    # Find the latest available date in the DB
    valid_dates = sorted(prices_df['date'].unique())
    if not valid_dates:
        print("Hata: Veritabanında tarih bulunamadı.")
        return
        
    end_date = pd.to_datetime(valid_dates[-1])
    # T-30 days analysis: We test 4 weekly rebalances
    start_date = end_date - timedelta(days=30)
    
    # Get daily rebalance dates starting from T-30
    eval_dates = []
    current_dt = start_date
    while current_dt < end_date:
        # Check if current_dt is a valid trading day in the DB
        is_trading_day = False
        for d in valid_dates:
            dt_obj = pd.to_datetime(d)
            if dt_obj.date() == current_dt.date():
                is_trading_day = True
                if dt_obj not in eval_dates and dt_obj < end_date:
                    eval_dates.append(dt_obj)
                break
        current_dt += timedelta(days=1)
        
    print(f"\n📊 Simülasyon Takvimi: {eval_dates[0].strftime('%Y-%m-%d')} -> {end_date.strftime('%Y-%m-%d')} (Toplam 30 Gün)")
    
    # Test multiple divisors for MTF boost (inf = Baseline/No MTF)
    test_divisors = [10.0, 30.0, 50.0, 75.0, 100.0, 150.0, float('inf'), "150.0_True_B"]
    portfolios = {div: {"capital": 100000.0, "history": []} for div in test_divisors}
    
    # Pre-process all prices to dictionary for instant O(1) access
    print("Veriler önbelleğe alınıyor (Hızlı vektörleştirme)...")
    fund_prices = {}
    report_lines = ["🚀 TEFAS GERÇEK GÜNLÜK KELLY AĞIRLIKLARI RAPORU\n", f"Simülasyon Takvimi: {eval_dates[0].strftime('%Y-%m-%d')} -> {end_date.strftime('%Y-%m-%d')}\n"]
    
    unique_funds = prices_df['kod'].unique()
    for f in unique_funds:
        f_df = prices_df[prices_df['kod'] == f].sort_values("date")
        # Store as dict of date_str -> price to avoid slow pandas filtering
        date_price_map = dict(zip(pd.to_datetime(f_df['date']).dt.date, f_df['price'].astype(float)))
        fund_prices[f] = date_price_map
        
    for i in range(len(eval_dates)):
        t_start = eval_dates[i]
        t_end = eval_dates[i+1] if i < len(eval_dates)-1 else end_date
        
        t_s_str = t_start.strftime("%Y-%m-%d")
        t_e_str = t_end.strftime("%Y-%m-%d")
        
        t_start_d = t_start.date()
        
        # Build valid dates array backwards for 40 days
        hist_dates = [t_start_d - timedelta(days=d) for d in range(40, -1, -1)]
        
        report_lines.append(f"\n--- 🗓 TARİH: {t_s_str} ---")
        
        day_metrics = []
        for fund, p_map in fund_prices.items():
            if t_start_d not in p_map: continue # Fund inactive today
            
            # Extract last ~40 days of prices quickly
            prices = []
            for d in hist_dates:
                if d in p_map: prices.append(p_map[d])
            
            if len(prices) < 20: continue 
            
            # Vectorized metrics
            p_arr = np.array(prices)
            daily_returns = np.diff(p_arr) / p_arr[:-1]
            if len(daily_returns) < 10: continue
            
            # --- SHARPE RATIO PROXY (The standard proxy used so far) ---
            std_ret = np.std(daily_returns)
            mean_ret = np.mean(daily_returns)
            sharpe = (mean_ret / std_ret) * np.sqrt(252) if std_ret > 0 else 0.5
            sharpe = max(0.1, sharpe)
            
            # --- TRUE ODDS RATIO 'b' (Average Win / Average Loss) ---
            pos_returns = daily_returns[daily_returns > 0]
            neg_returns = daily_returns[daily_returns < 0]
            
            avg_win = np.mean(pos_returns) if len(pos_returns) > 0 else 0.0001
            avg_loss = abs(np.mean(neg_returns)) if len(neg_returns) > 0 else 0.0001
            
            true_b = avg_win / avg_loss
            true_b = max(0.1, true_b) # Safeguard bottom limit
            
            if prices[-5] <= 0 or prices[-10] <= 0: continue
            
            ret_5d = ((prices[-1] - prices[-5]) / prices[-5]) * 100
            ret_10d = ((prices[-1] - prices[-10]) / prices[-10]) * 100
            acc_score = ret_5d - (ret_10d / 2)
            
            if acc_score < 0: continue
            
            ema5_list = rank.calc_ema(prices, 5)
            ema5 = ema5_list[-1]
            ema20_list = rank.calc_ema(prices, 20)
            ema20 = ema20_list[-1]
            
            ema12_list = rank.calc_ema(prices, 12)
            ema26_list = rank.calc_ema(prices, 26)
            macd_line = [e12 - e26 for e12, e26 in zip(ema12_list, ema26_list)]
            msig_list = rank.calc_ema(macd_line, 9)
            mhist = [m - s for m, s in zip(macd_line, msig_list)]
            
            mtf_score = 0.0
            if prices[-1] > ema5: mtf_score += 5
            if ema5 > ema20: mtf_score += 5
            if len(mhist) > 1 and mhist[-1] > 0: mtf_score += 5
            if len(mhist) > 1 and mhist[-1] > mhist[-2]: mtf_score += 5
            mtf_score += (ret_5d * 0.5)
            
            day_metrics.append({
                "fund": fund,
                "sharpe": sharpe,
                "true_b": true_b,
                "acc": acc_score,
                "mtf": mtf_score,
                "ret_5d": ret_5d
            })
            
        for div in test_divisors:
            # Gerçek kıyaslama: Eski sistem (inf) MTF Puanı bilmediği için fon seçimini MTF'ye göre yapamaz.
            if div == float('inf'):
                # Eski sistem simülasyonu: Fonları sadece İvme (Acc) ve Sharpe'a göre seç
                day_metrics.sort(key=lambda x: x["acc"] + (x["sharpe"] * 10), reverse=True)
            else:
                # Yeni sistem: Fon seçiminde belirleyici olan MTF Puanı + İvme kombosu
                day_metrics.sort(key=lambda x: x["mtf"] + x["acc"], reverse=True)
                
            top_candidates = day_metrics[:6]
            
            weights = {}
            for mets in top_candidates:
                fund = mets["fund"]
                if div == float('inf'):
                    mtf_boost = 0.0
                elif isinstance(div, str) and div == "150.0_True_B":
                    mtf_boost = mets["mtf"] / 150.0
                else:
                    mtf_boost = mets["mtf"] / div
                
                p_base = 0.5 + (0.1 * mets["acc"]) + mtf_boost
                p = max(0.1, min(0.95, p_base))
                
                # Test the True Empirical 'b' against the Sharpe Proxy 'b'
                if isinstance(div, str) and div == "150.0_True_B":
                    b = mets["true_b"]
                else:
                    b = mets["sharpe"]
                
                # EMTİA & DEĞERLİ MADEN ÖZEL İSTİSNASI (Aynı ana koddaki gibi)
                commodity_tickers = ["GUM", "GTZ", "MJG", "KMG", "DMG", "FMG", "FPG", "GMC", "GMI", "GUK", "IOG", "YZG", "KZA", "TTA", "KZG", "OBA", "YAS", "TGE", "ZGD"]
                if fund in commodity_tickers:
                    b *= 1.5
                
                w_k = (p * (b + 1) - 1) / b
                if w_k > 0.1:
                    weights[fund] = w_k
                    
            tot_w = sum(weights.values())
            final_w = {k: (v/tot_w) for k, v in weights.items()} if tot_w > 0 else {}
            
            # Incorporate T+1 Valör (Settlement Delay)
            # Signal generated at close of t_start (Day 0)
            # Bought at price of t_end (Day 1)
            # Return realized between t_end (Day 1) and next_day (Day 2)
            
            period_pnl = 0.0
            if i + 2 < len(eval_dates):
                buy_execution_dt_str = eval_dates[i+1].strftime("%Y-%m-%d")
                sell_execution_dt_str = eval_dates[i+2].strftime("%Y-%m-%d")
            else:
                buy_execution_dt_str = t_e_str
                sell_execution_dt_str = end_date.strftime("%Y-%m-%d")

            for fund, w in final_w.items():
                ret = get_forward_return(prices_df, fund, buy_execution_dt_str, sell_execution_dt_str)
                period_pnl += (ret * w)
                
            old_cap = portfolios[div]["capital"]
            new_cap = old_cap * (1 + period_pnl)
            portfolios[div]["capital"] = new_cap
            portfolios[div]["history"].append(period_pnl)
            
            # Format and save daily portfolio weights to report string
            sel_str = ', '.join([f"{k}(%{v*100:.1f})" for k,v in final_w.items()])
            report_lines.append(f"   [Çarpan {str(div):>14}] -> Ağırlıklar: {sel_str} | Günlük Kâr: %{period_pnl*100:.2f}")

    print("\n" + "="*50)
    print("🏆 30-GÜNLÜK OPTİMİZASYON (FİNAL SONUÇLAR)")
    print(f"{'MTF Böleni':<15} | {'Net Getiri':<15} | {'Bakiye':<15}")
    print("-" * 50)
    for div in test_divisors:
        final_cap = portfolios[div]["capital"]
        net_ret = ((final_cap - 100000.0) / 100000.0) * 100
        print(f"Bölen: {str(div):<15} | % {net_ret:<13.2f} | {final_cap:,.0f} TL")
        report_lines.append(f"Bölen: {str(div):<15} | % {net_ret:<13.2f} | {final_cap:,.0f} TL")
        
    # Write the full detailed log to a file
    with open('/Users/alimacpc/fon/daily_kelly_allocations.txt', 'w', encoding='utf-8') as f:
        f.write("\n".join(report_lines))
    print("\n✅ Detaylı günlük dağılım raporu oluşturuldu: /Users/alimacpc/fon/daily_kelly_allocations.txt")
        
if __name__ == "__main__":
    run_30_day_optimization()
