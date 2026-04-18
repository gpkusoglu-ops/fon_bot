import re

with open('/Users/alimacpc/fon/us_paper_trader.py', 'r', encoding='utf-8') as f:
    text = f.read()

start_marker = r'def get_paper_trader_report\(\):'
end_marker = r'def generate_equity_curve_image\(\):'

match = re.search(f"({start_marker}.*?)({end_marker})", text, re.DOTALL)
if not match:
    print("Could not find the block to replace!")
    exit(1)

new_logic = """def get_paper_trader_report():
    port = load_portfolio()
    nav_holdings = 0.0
    tickers_to_fetch = list(port["holdings"].keys()) + [o["ticker"] for o in port.get("pending_orders", [])]
    prices = fetch_current_prices(list(set(tickers_to_fetch)))

    for tick, data in port["holdings"].items():
        p = prices.get(tick) or data["avg_cost"]
        nav_holdings += data["shares"] * p

    nav_total = port["cash_available"] + nav_holdings
    port["last_known_nav"] = nav_total
    save_portfolio(port)
    profit_pct = ((nav_total - INITIAL_CASH) / INITIAL_CASH) * 100
    profit_icon = "🟢" if profit_pct >= 0 else "🔴"

    import os
    mtime = os.path.getmtime("/Users/alimacpc/fon/last_model_portfoy.txt") if os.path.exists("/Users/alimacpc/fon/last_model_portfoy.txt") else time.time()
    from datetime import datetime
    veri_str = datetime.fromtimestamp(mtime).strftime('%d.%m.%Y %H:%M')

    target_weights_ref = {}
    try:
        daily_tw = port.get("daily_target_weights", {})
        if daily_tw:
            latest_date = sorted(daily_tw.keys())[-1]
            target_weights_ref = daily_tw[latest_date]
    except Exception:
        pass

    kasa_blogu = f"💼 <b>BÖLÜM 1: GÜNCEL POZİSYONLAR</b>\\n"
    kasa_blogu += f"<i>Strateji: Kelly (T+0 Direkt Alım) / %5 Histerezis (Dinamik Eşik) | Veri: {veri_str}</i>\\n"

    if port["holdings"]:
        kasa_blogu += "\\n"
        holding_list = []
        for tick, data in port["holdings"].items():
            p = prices.get(tick) or data["avg_cost"]
            val = data["shares"] * p
            holding_list.append((tick, data, p, val))
        holding_list.sort(key=lambda x: x[3], reverse=True)

        for tick, data, p, val in holding_list:
            ret_pct = ((p - data["avg_cost"]) / data["avg_cost"]) * 100 if data["avg_cost"] > 0 else 0
            icon = "🟢" if ret_pct >= 0 else "🔴"
            w_pct = (val / nav_total * 100) if nav_total > 0 else 0
            
            hedef_w = target_weights_ref.get(tick, 0.0)
            if hedef_w > 0:
                hedef_str = f"[Hedef: %{hedef_w:.1f}]"
            else:
                hedef_str = "[Hedef dışı]"

            kasa_blogu += f"▪️ {tick} — ✅ AKTİF | %{w_pct:.1f} anlık | {icon} %{ret_pct:+.2f} | {hedef_str}\\n"

    return {
        "bolum_1": kasa_blogu.strip()
    }

"""

new_text = text[:match.start(1)] + new_logic + text[match.end(1):]
with open('/Users/alimacpc/fon/us_paper_trader.py', 'w', encoding='utf-8') as f:
    f.write(new_text)

print("Patch applied to us_paper_trader.py")
