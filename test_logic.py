port = {
  "holdings": {"QPUX": {}},
  "daily_target_weights": {
      "2026-04-15": {"QBTX": 10.0},
      "2026-04-16": {"QPUX": 16.6}
  }
}
today_str = "2026-04-16"
daily_weights = port.get("daily_target_weights", {})
past_dates = sorted([d for d in daily_weights.keys() if d < today_str])
last_weights = daily_weights[past_dates[-1]] if past_dates else None

kod = "QPUX"
holdings = port.get("holdings", {})
w_val = 16.6

delta_str = ""
if last_weights is not None:
    old_val = last_weights.get(kod, 0.0)
    print(f"old_val: {old_val}")
    if old_val == 0.0 and kod not in holdings:
        delta_str = " <code>[🆕 Yeni]</code>"
    else:
        diff = w_val - old_val
        if diff > 0.1:
            delta_str = f" <code>[▲ +{diff:.1f}%]</code>"
        elif diff < -0.1:
            delta_str = f" <code>[▼ {diff:.1f}%]</code>"

print(delta_str)
