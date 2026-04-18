import pandas as pd
import numpy as np
import os
import sys
import glob
import re

# We will re-use the functions from kelly_backtester.py for fetching price history
sys.path.insert(0, '/Users/alimacpc/fon')
from scripts.kelly_backtester import load_price_history, get_forward_return

DB_PATH = '/Users/alimacpc/fon/tefas_history.db'
prices_df = load_price_history(DB_PATH)

def run_optimization_sweep():
    print("🚀 KELLY MTF BÖLENİ OPTİMİZASYONU BAŞLIYOR...")
    
    files = glob.glob('/Users/alimacpc/fon/Fintables_Analiz_Raporu_*.xlsx')
    date_regex = re.compile(r"Fintables_Analiz_Raporu_(\d{4}-\d{2}-\d{2})\.xlsx")
    file_dates = []
    
    for f in files:
        m = date_regex.search(f)
        if m:
            file_dates.append((m.group(1), f))
    file_dates.sort()
    
    divisors_to_test = [20.0, 30.0, 50.0, 75.0, 100.0, 150.0, 200.0, 300.0]
    results = {}
    
    # To avoid relying on the telegram bot text parsing (which has a hardcoded divisor now), 
    # we will read the raw source 'df_all' and 'df_alpha' from the snapshot data files 
    # generated at the time if available, OR we will simulate using the latest data just for weights.
    # Since historical Alpha scores aren't perfectly archived per day in an easy SQLite format yet,
    # the absolute best proxy is the exact weights the bot CHOSE historically, and we can't retro-calculate 
    # alpha easily.
    
    # Wait, if we can't get historical MTF_Alpha scores for every past day easily, 
    # backtesting the MTF divisor precisely over the last 3 months is impossible without 
    # regenerating the entire MACD/EMA/MTF dataset for every historical day.
    
    print("HATA: Geriye dönük 'MTF_Alpha_Score' verisi gün gün arşivlenmediği için, geçmiş haftalardaki Kelly oranlarını yeni bir bölene göre yeniden hesaplamak tam bir sistem simülasyonu gerektirir (tüm EMA/MACD'leri geçmişteki o gün için baştan hesaplamak).")
    print("Bunun yerine, sadece güncel fon havuzunuzun son 1 yıllık getirilerini bu farklı ağırlıklandırmalarla (sanki 1 yıl önce bu ağırlıklarla alınmış gibi) statik olarak test edebiliriz.")
    
if __name__ == "__main__":
    run_optimization_sweep()
