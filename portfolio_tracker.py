import pandas as pd
import json
import os
from datetime import datetime

import sqlite3

PORTFOLIO_FILE = "/Users/alimacpc/fon/portfolio.json"
HISTORY_FILE = "/Users/alimacpc/fon/portfolio_history.json"
DB_FILE = "/Users/alimacpc/fon/tefas_history.db"
INITIAL_CAPITAL = 100000.0

def save_json(data, filename):
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def load_json(filename):
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None

def get_latest_prices_from_db():
    try:
        conn = sqlite3.connect(DB_FILE)
        query = "SELECT kod, price FROM fund_prices WHERE date = (SELECT MAX(date) FROM fund_prices) AND price IS NOT NULL AND price > 0"
        df = pd.read_sql(query, conn)
        conn.close()
        # Convert to dictionary {kod: price}
        df['kod'] = df['kod'].str.strip().str.upper()
        return df.set_index('kod')['price'].to_dict()
    except Exception:
        return {}

def update_portfolio(df_all, sepet_list):
    """
    df_all: Tüm piyasadaki fonların DataFrame'i (Fallback)
    sepet_list: Model Portföy Kodları Listesi (Genelde 3 fon)
    """
    today_date = datetime.now().strftime('%Y-%m-%d')
    port = load_json(PORTFOLIO_FILE)
    history = load_json(HISTORY_FILE) or []
    
    # Get current recommendations directly from the bot's intelligent sepet
    recommended_funds = sepet_list[:3]
    
    # Create price lookup dictionary from local DB
    db_prices = get_latest_prices_from_db()
    
    price_map = {}
    for kod in df_all["Kod"].tolist():
        if kod in db_prices:
            price_map[kod] = db_prices[kod]
        else:
            price_map[kod] = None

    if not port:
        # --- 1) INITIALIZATION (İlk Kurulum - 100k) ---
        capital_per_fund = INITIAL_CAPITAL / max(len(recommended_funds), 1)
        holdings = {}
        for f_kod in recommended_funds:
            price = price_map.get(f_kod)
            if price:
                shares = capital_per_fund / price
                holdings[f_kod] = {"shares": shares, "avg_cost": price}
        
        port = {
            "start_date": today_date,
            "initial_capital": INITIAL_CAPITAL,
            "current_capital": INITIAL_CAPITAL,
            "holdings": holdings,
            "last_updated": today_date
        }
        save_json(port, PORTFOLIO_FILE)
        
        
        # Build detailed history object
        detailed_holdings = {}
        for f, d in holdings.items():
            val = d['shares'] * d['avg_cost']
            detailed_holdings[f] = {
                "shares": d['shares'],
                "price": d['avg_cost'],
                "value": val,
                "weight_pct": (val / INITIAL_CAPITAL) * 100,
                "profit_from_cost_pct": 0.0
            }

        history.append({
            "date": today_date,
            "total_value": INITIAL_CAPITAL,
            "daily_return_pct": 0.0,
            "action": "BAŞLANGIÇ (100.000 TL)",
            "details": detailed_holdings
        })
        save_json(history, HISTORY_FILE)
        export_history_to_excel(history)
        return port

    # --- 2) DAILY UPDATE & MARK TO MARKET (Günlük Değerleme) ---
    holdings = port["holdings"]
    current_funds = list(holdings.keys())
    
    total_value = 0.0
    for f_kod, data in holdings.items():
        # Get latest price, fallback to purchase cost if network error
        price = price_map.get(f_kod) or data["avg_cost"] 
        total_value += data["shares"] * price

    action_taken = "TUT"
    
    # --- 3) REBALANCE CHECK (Yeniden Dengeleme) ---
    if set(recommended_funds) != set(current_funds) and len(recommended_funds) > 0:
        dropped = list(set(current_funds) - set(recommended_funds))
        added = list(set(recommended_funds) - set(current_funds))
        action_taken = f"YENİDEN DENGELEME (Satılan: {', '.join(dropped)} | Alınan: {', '.join(added)})"
        
        # Sell everything at today's mark-to-market value, re-divide by new recommendations
        capital_per_fund = total_value / len(recommended_funds)
        new_holdings = {}
        for f_kod in recommended_funds:
            price = price_map.get(f_kod)
            # If a fund price is completely missing for some reason, we assume it kept its old avg cost if we already held it
            if not price and f_kod in holdings:
                price = holdings[f_kod]["avg_cost"]
            
            if price:
                shares = capital_per_fund / price
                new_holdings[f_kod] = {"shares": shares, "avg_cost": price}
        
        port["holdings"] = new_holdings

    # Update state
    port["current_capital"] = total_value
    port["last_updated"] = today_date
    save_json(port, PORTFOLIO_FILE)
    
    # --- 4) DETAILED LOGGING (Detaylı Kayıt & Excel) ---
    # Calculate yesterday's value for daily return
    yesterday_value = history[-1]["total_value"] if history else INITIAL_CAPITAL
    daily_return_pct = ((total_value - yesterday_value) / yesterday_value) * 100 if yesterday_value > 0 else 0.0

    detailed_holdings = {}
    for f_kod, data in port["holdings"].items():
        price = price_map.get(f_kod) or data["avg_cost"]
        val = data["shares"] * price
        weight = (val / total_value) * 100 if total_value > 0 else 0
        profit_from_cost = ((price - data["avg_cost"]) / data["avg_cost"]) * 100 if data["avg_cost"] > 0 else 0
        detailed_holdings[f_kod] = {
            "shares": data["shares"],
            "price": price,
            "value": val,
            "weight_pct": weight,
            "profit_from_cost_pct": profit_from_cost
        }

    history_entry = {
        "date": today_date,
        "total_value": total_value,
        "daily_return_pct": daily_return_pct,
        "action": action_taken,
        "details": detailed_holdings
    }

    # Ensure history uses latest snapshot
    if not history or history[-1]["date"] != today_date:
        history.append(history_entry)
    else:
        # If it's the exact same day, calculate return from the PREVIOUS day technically, but we keep yesterday_value which might be overwritten if not careful, so we just replace today's log.
        prev_value = history[-2]["total_value"] if len(history) > 1 else INITIAL_CAPITAL
        history_entry["daily_return_pct"] = ((total_value - prev_value) / prev_value) * 100 if prev_value > 0 else 0.0
        history[-1] = history_entry
        
    save_json(history, HISTORY_FILE)
    export_history_to_excel(history)

    return port

def export_history_to_excel(history_data):
    """Converts the JSON history array to a detailed Excel spreadsheet."""
    rows = []
    for day in history_data:
        date = day.get("date", "")
        tot_val = day.get("total_value", 0)
        ret_pct = day.get("daily_return_pct", 0)
        action = day.get("action", "")
        
        details = day.get("details", {})
        funds = list(details.keys())
        
        # Create dynamic columns for up to 5 funds (since we usually do 3)
        row = {
            "Tarih": date,
            "Toplam Bakiye (TL)": tot_val,
            "Günlük Getiri (%)": ret_pct,
            "İşlem": action
        }
        
        for i, f in enumerate(funds):
            prefix = f"Fon {i+1}"
            d = details[f]
            row[f"{prefix} Kodu"] = f
            row[f"{prefix} Ağırlık (%)"] = d.get("weight_pct", 0)
            row[f"{prefix} Başabaş Kâr (%)"] = d.get("profit_from_cost_pct", 0)
            row[f"{prefix} Fiyat"] = d.get("price", 0)
            
        rows.append(row)
        
    df = pd.DataFrame(rows)
    export_path = "/Users/alimacpc/fon/portfoy_simulasyonu.xlsx"
    try:
        df.to_excel(export_path, index=False)
    except Exception:
        pass

def get_portfolio_summary_string():
    port = load_json(PORTFOLIO_FILE)
    if not port:
        return "Simülasyon henüz başlatılmadı."
    
    start_cap = port.get("initial_capital", 100000)
    cur_cap = port.get("current_capital", 100000)
    start_date = port.get("start_date", "?")
    
    profit_pct = ((cur_cap - start_cap) / start_cap) * 100
    profit_icon = "🟢" if profit_pct >= 0 else "🔴"
    profit_sign = "+" if profit_pct >= 0 else ""
    
    funds = list(port.get("holdings", {}).keys())
    funds_str = ", ".join(funds) if funds else "Yok"
    
    msg = (
        f"📈 <b>Model Portföy Performansı (100k Başlangıç)</b>\n"
        f"▪️ <b>Başlangıç:</b> {start_cap:,.0f} ₺ ({start_date})\n"
        f"▪️ <b>Güncel:</b> {cur_cap:,.2f} ₺ ({profit_icon} %{profit_sign}{profit_pct:.2f})\n"
        f"▪️ <b>Pozisyonlar (Eşit Ağırlık):</b> {funds_str}"
    )
    return msg
