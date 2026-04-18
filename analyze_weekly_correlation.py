import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import logging

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

def analyze_weekly_alignment():
    # 1. Fetch data for last 30 days to ensure enough trading days for a week
    symbols = ["XU100.IS", "^GSPC", "^IXIC"]
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    raw_data = yf.download(symbols, start=start_date, end=end_date, progress=False)
    
    # Check if we got data
    if raw_data.empty:
        print("Veri çekilemedi.")
        return

    # Handle yfinance column structure (Close or Adj Close)
    if "Adj Close" in raw_data.columns:
        data = raw_data["Adj Close"]
    elif "Close" in raw_data.columns:
        data = raw_data["Close"]
    else:
        # If it's a MultiIndex, try to get the first level that matches
        if isinstance(raw_data.columns, pd.MultiIndex):
            if "Adj Close" in raw_data.columns.levels[0]:
                data = raw_data["Adj Close"]
            else:
                data = raw_data["Close"]
        else:
            print("Uygun sütun bulunamadı.")
            return

    # Calculate daily returns
    returns = data.pct_change().dropna()
    
    # 2. Focus on the last 5 TRADING days (appx 1 week)
    last_week_returns = returns.tail(5)
    
    print(f"\n--- Son 5 İş Günü (1 Hafta) Performans Karşılaştırması ---")
    print(last_week_returns)
    print("\n" + "="*50)
    
    # 3. Directional Alignment (Aynı yönde hareket)
    # 1 if positive, -1 if negative, 0 if flat
    directions = last_week_returns.applymap(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
    
    bist_dir = directions["XU100.IS"]
    sp_dir = directions["^GSPC"]
    nd_dir = directions["^IXIC"]
    
    sp_alignment = (bist_dir == sp_dir).mean() * 100
    nd_alignment = (bist_dir == nd_dir).mean() * 100
    
    # 4. Correlation for the last 5 days
    sp_corr = last_week_returns["XU100.IS"].corr(last_week_returns["^GSPC"])
    nd_corr = last_week_returns["XU100.IS"].corr(last_week_returns["^IXIC"])
    
    # 5. Cumulative Returns for the last week
    cum_ret = ((1 + last_week_returns).prod() - 1) * 100

    print(f"\n📊 1 HAFTALIK UYUM ANALİZİ (Son 5 Gün)")
    print(f"--------------------------------------------------")
    print(f"🔹 Yönlü Uyum (BIST vs S&P 500): %{sp_alignment:.1f}")
    print(f"🔹 Yönlü Uyum (BIST vs Nasdaq): %{nd_alignment:.1f}")
    print(f"🔹 Korelasyon (BIST vs S&P 500): {sp_corr:.2f}")
    print(f"🔹 Korelasyon (BIST vs Nasdaq): {nd_corr:.2f}")
    print(f"--------------------------------------------------")
    print(f"📈 1 Haftalık Toplam Getiri:")
    print(f"🔸 BIST 100: %{cum_ret['XU100.IS']:.2f}")
    print(f"🔸 S&P 500: %{cum_ret['^GSPC']:.2f}")
    print(f"🔸 Nasdaq: %{cum_ret['^IXIC']:.2f}")
    
    # Summary Observation
    print("\n📝 Gözlem:")
    if sp_alignment >= 80:
        print("Piyasalar yüksek oranda paralel hareket ediyor. Küresel rüzgar BIST'i doğrudan etkiliyor.")
    elif sp_alignment <= 40:
        print("BIST şu an küresel piyasalardan negatif veya pozitif ayrışmış durumda (Ayrışma Modu).")
    else:
        print("Piyasalar karışık bir seyir izliyor, net bir kolerasyon haftalık bazda oturmamış.")

if __name__ == "__main__":
    analyze_weekly_alignment()
