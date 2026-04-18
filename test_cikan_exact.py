import json

with open("/Users/alimacpc/fon/us_paper_portfolio.json", "r") as f:
    port_pre_sync = json.load(f)

d_weights = port_pre_sync.get("daily_target_weights", {})
sorted_days = sorted(d_weights.keys())
print("sorted_days:", sorted_days)
prev_day = sorted_days[-2]
print("prev_day:", prev_day)
pre_holdings = d_weights[prev_day]
print("pre_holdings keys:", list(pre_holdings.keys()))

# Simulate t_list from top_final_df
t_list = ['IONL', 'HIMZ', 'QBTX', 'NVTX', 'QPUX', 'ORCU', 'RKLX']
print("t_list:", t_list)

cikanlar = [t for t in pre_holdings.keys() if t not in t_list]
print("cikanlar:", cikanlar)

