with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

text = text.replace("peak_price = np.nan\n        entry_price = np.nan", "peak_price = np.nan\n        dip_price = np.nan\n        entry_price = np.nan")
text = text.replace("peak_price = high\n                    entry_price = close", "peak_price = high\n                    dip_price = low\n                    entry_price = close")
text = text.replace("peak_price = low\n                    entry_price = close", "peak_price = low\n                    dip_price = high\n                    entry_price = close")

text = text.replace("peak_price = max(peak_price, high) if not pd.isna(peak_price) else high", "peak_price = max(peak_price, high) if not pd.isna(peak_price) else high\n                dip_price = min(dip_price, low) if not pd.isna(dip_price) else low")

text = text.replace("peak_price = min(peak_price, low) if not pd.isna(peak_price) else low", "peak_price = min(peak_price, low) if not pd.isna(peak_price) else low\n                dip_price = max(dip_price, high) if not pd.isna(dip_price) else high")

text = text.replace("last_peak = peak_price\n                    last_entry = entry_price", "last_peak = peak_price\n                    last_dip = dip_price\n                    last_entry = entry_price")

text = text.replace("peak_price = np.nan\n                entry_price = np.nan", "peak_price = np.nan\n                dip_price = np.nan\n                entry_price = np.nan")

text = text.replace("current_pnl = 0.0\n        peak_pnl = 0.0\n        last_price = float(df_1d['Close'].iloc[-1])", "current_pnl = 0.0\n        peak_pnl = 0.0\n        dip_pnl = 0.0\n        last_price = float(df_1d['Close'].iloc[-1])")

# PNL calculation updates
text = text.replace("peak_pnl = ((peak_price - entry_price) / entry_price) * 100", "peak_pnl = ((peak_price - entry_price) / entry_price) * 100\n            dip_pnl = ((dip_price - entry_price) / entry_price) * 100")
text = text.replace("peak_pnl = ((entry_price - peak_price) / entry_price) * 100", "peak_pnl = ((entry_price - peak_price) / entry_price) * 100\n            dip_pnl = ((entry_price - dip_price) / entry_price) * 100")
text = text.replace("peak_pnl = ((last_peak - last_entry) / last_entry) * 100", "peak_pnl = ((last_peak - last_entry) / last_entry) * 100\n            dip_pnl = ((last_dip - last_entry) / last_entry) * 100")
text = text.replace("peak_pnl = ((last_entry - last_peak) / last_entry) * 100", "peak_pnl = ((last_entry - last_peak) / last_entry) * 100\n            dip_pnl = ((last_entry - last_dip) / last_entry) * 100")

# Adding dip_pnl to returning dict
text = text.replace("'peak_pnl': peak_pnl", "'peak_pnl': peak_pnl,\n            'dip_pnl': dip_pnl")

# String replace for the templates => "Max: %{s['peak_pnl']:.2f}" -> "Max: %{s['peak_pnl']:.2f} | Min: %{s['dip_pnl']:.2f}"
text = text.replace("(Max: %{s['peak_pnl']:.2f})", "(Max: %{s['peak_pnl']:.2f} | Min: %{s.get('dip_pnl', 0):.2f})")

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
