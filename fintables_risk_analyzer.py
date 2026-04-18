import sqlite3
import pandas as pd
import numpy as np
import logging
import os

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
log = logging.getLogger("risk_engine")

DB_PATH = os.path.join(os.path.dirname(__file__), "tefas_history.db")

def calculate_all_risk_metrics(fund_codes=None):
    if not os.path.exists(DB_PATH):
        log.warning(f"Database {DB_PATH} not found!")
        return pd.DataFrame()

    conn = sqlite3.connect(DB_PATH)
    query = "SELECT kod, date, price FROM fund_prices ORDER BY date ASC"
    df = pd.read_sql_query(query, conn)
    conn.close()

    if df.empty:
        return pd.DataFrame()

    df['date'] = pd.to_datetime(df['date'])
    pivot_prices = df.pivot(index='date', columns='kod', values='price')
    # Forward-fill to handle holiday/weekend gaps smoothly
    pivot_prices = pivot_prices.ffill()

    if fund_codes:
        available = [c for c in fund_codes if c in pivot_prices.columns]
        pivot_prices = pivot_prices[available]

    trading_days = len(pivot_prices)
    if trading_days < 21:
        log.warning("Not enough history to compute full 21-day risk metrics.")
    
    results = []

    # Calculate standard periods
    d_0 = pivot_prices.iloc[-1]
    
    # Check bounds (1 week ~5 days, 2 weeks ~10 days, 3 weeks ~15 days, 1 month ~21 days, 6 months ~126 days, 1 yr ~252 days)
    # Using specific index lookbacks:
    lookbacks = {
        '1_hafta_t': 5,
        '2_hafta_t': 10,
        '3_hafta_t': 15,
        '1_ay_t': 21,
        '6_hafta_t': 30
    }

    # Rolling Volatility & Momentum for Z-Score
    sma_21 = pivot_prices.rolling(window=21).mean().iloc[-1]
    std_21 = pivot_prices.rolling(window=21).std().iloc[-1]
    
    # Calculate True Z-Score (Price stretch from 21-day mean)
    # E.g. (Price - SMA21) / StdDev21
    # Adding a small epsilon to avoid division by zero
    z_scores = (d_0 - sma_21) / (std_21 + 1e-9)
    # For reporting alignment with our synthetic 0-3 scale, typical Price Z-Score ranges -3 to +3.
    # We round it.
    
    # Calculate Sharpe (Annualized)
    # Risk-free rate roughly 40-50% in TR context, let's say 40% (0.40) -> Daily ~ 0.40/252 = 0.0015
    daily_rf = 0.40 / 252.0
    daily_returns = pivot_prices.pct_change()
    mean_daily_ret = daily_returns.rolling(window=252, min_periods=21).mean().iloc[-1]
    std_daily_ret = daily_returns.rolling(window=252, min_periods=21).std().iloc[-1]
    
    sharpe_daily = (mean_daily_ret - daily_rf) / (std_daily_ret + 1e-9)
    sharpe_annualized = sharpe_daily * math.sqrt(252) if 'math' in globals() else sharpe_daily * np.sqrt(252)

    # Calculate Max Drawdown (1 Month)
    rolling_max_1m = pivot_prices.tail(21).cummax()
    drawdown_1m = (pivot_prices.tail(21) / rolling_max_1m) - 1.0
    max_dd_1m_pct = drawdown_1m.min() * 100.0  # e.g -5.34

    for kod in pivot_prices.columns:
        res = {
            "Kod": kod,
            "zskor_1ay_t": round(float(z_scores[kod]), 2) if pd.notna(z_scores[kod]) else 0.0,
            "sharpe_orani_t": round(float(sharpe_annualized[kod]), 2) if pd.notna(sharpe_annualized[kod]) else 0.0,
            "max_drawdown_1ay_pct_t": round(float(max_dd_1m_pct[kod]), 2) if pd.notna(max_dd_1m_pct[kod]) else 0.0
        }
        
        # Calculate Returns
        for label, days in lookbacks.items():
            if trading_days > days:
                p_past = pivot_prices.iloc[- (days + 1)][kod]
                p_now = d_0[kod]
                if pd.notna(p_past) and pd.notna(p_now) and p_past != 0:
                    ret = (p_now / p_past) - 1.0
                    res[label] = ret
                else:
                    res[label] = None
            else:
                res[label] = None
                
        # Calculate ISOLATED Returns
        iso_windows = {
            'iso_1w_t': (0, 5),   # d_0 vs d[-5]
            'iso_2w_t': (5, 10),  # d[-5] vs d[-10]
            'iso_3w_t': (10, 15), # d[-10] vs d[-15]
            'iso_4w_t': (15, 21), # d[-15] vs d[-21]
        }
        for label, (end_days, start_days) in iso_windows.items():
            if trading_days > start_days:
                p_start = pivot_prices.iloc[- (start_days + 1)][kod]
                p_end = d_0[kod] if end_days == 0 else pivot_prices.iloc[- (end_days + 1)][kod]
                if pd.notna(p_start) and pd.notna(p_end) and p_start != 0:
                    res[label] = (p_end / p_start) - 1.0
                else:
                    res[label] = None
            else:
                res[label] = None
                
        results.append(res)
        
    return pd.DataFrame(results)

if __name__ == "__main__":
    df = calculate_all_risk_metrics()
    if not df.empty:
        print(f"Calculated risk metrics for {len(df)} funds.")
        print(df.head())
