import yfinance as yf
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import os

def generate_macro_chart(output_path="macro_correlation.png"):
    # 1. Fetch data for last 30 days
    symbols = ["XU100.IS", "^GSPC", "^IXIC"]
    end_date = datetime.now()
    start_date = end_date - timedelta(days=35) # Extra buffer for weekends/holidays
    
    raw_data = yf.download(symbols, start=start_date, end=end_date, progress=False)
    
    if raw_data.empty:
        print("Veri çekilemedi.")
        return

    # Handle yfinance column structure
    if "Adj Close" in raw_data.columns:
        data = raw_data["Adj Close"]
    elif "Close" in raw_data.columns:
        data = raw_data["Close"]
    else:
        if isinstance(raw_data.columns, pd.MultiIndex):
            data = raw_data["Adj Close"] if "Adj Close" in raw_data.columns.levels[0] else raw_data["Close"]
        else:
            print("Uygun sütun bulunamadı.")
            return

    # Drop NaNs and take last 20 trading days (appx 1 month)
    data = data.ffill().dropna().tail(22)
    
    if len(data) < 2:
        print("Yetersiz veri.")
        return

    # 2. Normalize to 100 at the start of the period
    normalized = (data / data.iloc[0]) * 100

    # 3. Plotting
    plt.figure(figsize=(12, 6))
    
    plt.plot(normalized.index, normalized["XU100.IS"], label="BIST 100", color="red", linewidth=2.5, marker='o', markersize=4)
    plt.plot(normalized.index, normalized["^GSPC"], label="S&P 500", color="blue", linewidth=1.5, linestyle='--')
    plt.plot(normalized.index, normalized["^IXIC"], label="Nasdaq", color="green", linewidth=1.5, linestyle=':')
    
    plt.title(f"BIST 100 vs ABD Borsaları (Normalize Getiri - Son 1 Ay)", fontsize=14, fontweight='bold')
    plt.xlabel("Tarih", fontsize=10)
    plt.ylabel("Normalize Değer (Base=100)", fontsize=10)
    plt.legend(loc="best")
    plt.grid(True, linestyle="--", alpha=0.7)
    
    # Shade the background based on BIST relative performance (optional polish)
    plt.fill_between(normalized.index, normalized["XU100.IS"], normalized["^GSPC"], color='gray', alpha=0.1)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    print(f"Grafik kaydedildi: {output_path}")

if __name__ == "__main__":
    generate_macro_chart()
