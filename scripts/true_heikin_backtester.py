import sys
import os
import glob
import re
import pandas as pd
import sqlite3

# Import live Heikin Bot
sys.path.insert(0, '/Users/alimacpc/fon')
import telegram_bot
from scripts.kelly_backtester import load_price_history, get_forward_return

# Load DB once
DB_PATH = '/Users/alimacpc/fon/tefas_history.db'
prices_df = load_price_history(DB_PATH)

# Global simulation state
current_sim_date = None

# Mock the TEFAS API call inside the live bot to prevent lookahead bias and speed up execution
def mocked_get_fund_tefas_metrics(kod):
    global current_sim_date
    if prices_df is None or current_sim_date is None:
        return None, None, 0.0
        
    # Get last 30 days of prices from SQLite for this fund exactly up to sim_date
    fund_data = prices_df[(prices_df['kod'] == kod) & (prices_df['date'] <= current_sim_date)].copy()
    if fund_data.empty:
        return None, None, 0.0
        
    last_30 = fund_data.tail(21) # approx 30 calendar days -> 21 trading days
    if last_30.empty:
        return None, None, 0.0
        
    prices = last_30['price'].astype(float)
    rolling_max = prices.cummax()
    drawdowns = (prices / rolling_max) - 1.0
    max_dd = drawdowns.min() * 100.0
    
    return prices.iloc[-1], prices.iloc[-1], max_dd

# Apply monkey patch
telegram_bot.get_fund_tefas_metrics = mocked_get_fund_tefas_metrics

def run_true_backtest():
    full_invest = "--full-invest" in sys.argv
    global current_sim_date
    files = glob.glob('/Users/alimacpc/fon/Fintables_Analiz_Raporu_*.xlsx')
    
    date_regex = re.compile(r"Fintables_Analiz_Raporu_(\d{4}-\d{2}-\d{2})\.xlsx")
    file_dates = []
    
    for f in files:
        m = date_regex.search(f)
        if m:
            date_str = m.group(1)
            file_dates.append((date_str, f))
            
    file_dates.sort()
    
    capital = 1000000.0
    held_funds = []
    held_weights = []
    
    print(f"🚀 TRUE HEIKIN BOT BACKTEST BAŞLIYOR: (Bakiye: {capital:,.0f} TL)")
    print("=" * 60)
    
    for i in range(len(file_dates) - 1):
        t0_date, t0_file = file_dates[i]
        t1_date, t1_file = file_dates[i+1]
        
        current_sim_date = t0_date
        print(f"\n--- 🗓️ TARİH: {t0_date} -> {t1_date} ---")
        
        # 1. Calculate PnL for currently held funds over [t0, t1]
        step_pnl = 0.0
        invested_ratio = 0.0
        if held_funds:
            df_t1 = pd.read_excel(t1_file, sheet_name="Tüm Fonlar")
            t1_returns_dict = {}
            if '1_hafta' in df_t1.columns:
                t1_returns_dict = df_t1.set_index('Kod')['1_hafta'].to_dict()
            elif 'Haftalık Getiri (%)' in df_t1.columns:
                t1_returns_dict = df_t1.set_index('Kod')['Haftalık Getiri (%)'].to_dict()
                
            for idx, fund in enumerate(held_funds):
                w = held_weights[idx]
                invested_ratio += w
                ret = get_forward_return(prices_df, fund, t0_date, t1_date)
                
                # Fallback to T1's reported 1_hafta if missing SQLite
                if ret == 0.0:
                    ret_val = t1_returns_dict.get(fund)
                    if ret_val is not None:
                        try:
                            # 1_hafta is weekly. Real daily return needs to be scaled down linearly
                            # Assuming 5 trading days a week
                            ret = (float(ret_val) / 100.0) / 5.0
                        except:
                            pass
                            
                print(f"  > {fund} Valörlü Getiri: %{ret*100:.2f} (Kelly Ağırlığı: %{w*100:.0f})")
                step_pnl += (ret * w)
                
            cash_w = max(0.0, 1.0 - invested_ratio)
            if cash_w > 0.01:
                print(f"  > CASH (Nakit/Koruma) Getiri: %0.00 (Ağırlık: %{cash_w*100:.0f})")
        else:
            print("🛏️ Nakitte (CASH) bekleniyor, %100 Koruma")
            
        capital *= (1 + step_pnl)
        print(f"💵 Dönem Sonu Kasa: {capital:,.0f} TL (Zarar/Kar: %{step_pnl*100:.2f})")
        
        # 2. Ask Live Telegram Bot to generate today's portfolio
        try:
            tg_report = telegram_bot.generate_report_from_excel(t0_file, is_stale=False)
        except Exception as e:
            print(f"❌ Telegram Bot Hata Verdi: {e}")
            tg_report = ""
            
        # 3. Parse the generated report text to extract the EXACT sepet
        new_held = []
        new_weights = []
        
        lines = tg_report.split("\n")
        in_sepet = False
        
        for line in lines:
            if "MODEL PORTFÖY ÖNERİSİ" in line or "🪐 Heikin Ashi" in line:
                in_sepet = True
                continue
            
            if in_sepet and line.strip() == "":
                # End of sepet section
                continue
                
            if in_sepet and re.match(r"^\d+\.\s+", line.strip()):
                # Format: "1. <b>SKZ</b> (%33.3)" or "4. 🛡️ <b>NAKİT / ZARARSIZ</b> (%30.0)"
                m_nakit = re.search(r"NAK[Iİ]T", line, re.IGNORECASE)
                if m_nakit:
                    # Cash portion, don't buy funds with this weight
                    continue
                    
                m_kod = re.search(r"<b>([A-Z0-9]{3})</b>", line)
                m_pct = re.search(r"\(%([0-9\.]+)\)", line)
                
                if m_kod and m_pct:
                    kod = m_kod.group(1)
                    pct = float(m_pct.group(1)) / 100.0
                    new_held.append(kod)
                    new_weights.append(pct)
                    
            if in_sepet and "Bu sepet" in line:
                break # Reached footer note
                
        held_funds = new_held
        held_weights = new_weights
        
        # User requested exact scaling to 100% ignoring the cash buffer (full invest mode)
        if full_invest and held_weights and sum(held_weights) > 0:
            total_w = sum(held_weights)
            held_weights = [w / total_w for w in held_weights]
        
        if held_funds:
            str_list = [f"{hf} (%{hw*100:.0f})" for hf, hw in zip(held_funds, held_weights)]
            print(f"🛒 Canlı Botun Kapanış Emri: {', '.join(str_list)}")
        else:
            print(f"🛒 Canlı Bot Emir Vermedi -> NAKİTE DÖN!")
            
    print("\n" + "="*60)
    print(f"🏆 FİNAL KASA ALİ BEY: {capital:,.0f} TL")
    profit = (capital - 1000000.0) / 1000000.0
    print(f"📈 TOTAL NET BACKTEST KARI: %{profit*100:.2f}")

if __name__ == "__main__":
    run_true_backtest()
