import us_paper_trader
import json

port = us_paper_trader.load_portfolio()
d_weights = port.get("daily_target_weights", {})
sorted_days = sorted(d_weights.keys())
last_key = sorted_days[-1]
last_targets = d_weights[last_key]

target_weights_dict = {
  "IONL": 17.8,
  "HIMZ": 16.7,
  "QBTX": 16.5,
  "NVTX": 14.0,
  "QPUX": 13.0,
  "ORCU": 11.6,
  "RKLX": 10.1
}

print("last_targets keys:", set(last_targets.keys()))
print("new targets keys:", set(target_weights_dict.keys()))
print("Equal?", set(last_targets.keys()) == set(target_weights_dict.keys()))
