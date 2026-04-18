import re

with open("scripts/optimizer.py", "r") as f:
    text = f.read()

# Replace the resample call to include the custom origin
old_resample = """        for tf_label, pandas_rule in RESAMPLE_MAP.items():
            df_resampled = df_15.resample(pandas_rule).agg({"""

new_resample = """        for tf_label, pandas_rule in RESAMPLE_MAP.items():
            first_idx = df_15.index[0]
            # yfinance returns UTC timestamps natively for BIST (06:30 is 09:30 local)
            custom_origin = first_idx.replace(hour=6, minute=30, second=0, microsecond=0)
            df_resampled = df_15.resample(pandas_rule, origin=custom_origin).agg({"""

text = text.replace(old_resample, new_resample)

with open("scripts/optimizer.py", "w") as f:
    f.write(text)
