import us_paper_trader
port_pre_sync = us_paper_trader.load_portfolio()
d_weights = port_pre_sync.get("daily_target_weights", {})
sorted_days = sorted(d_weights.keys())
prev_day = sorted_days[-2]
pre_holdings = d_weights[prev_day]
t_list = ["IONL", "HIMZ", "QBTX", "NVTX", "QPUX", "ORCU", "RKLX"]
cikanlar = [t for t in pre_holdings.keys() if t not in t_list]
print("Cikanlar:", cikanlar)
