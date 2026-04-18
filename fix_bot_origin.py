with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

old_resample_bot = """            if tf in RESAMPLE_MAP and base_interval == "15m":
                df_1d = df_base.resample(RESAMPLE_MAP[tf]).agg({"""

new_resample_bot = """            if tf in RESAMPLE_MAP and base_interval == "15m":
                custom_origin = df_base.index[0].replace(hour=6, minute=30, second=0, microsecond=0)
                df_1d = df_base.resample(RESAMPLE_MAP[tf], origin=custom_origin).agg({"""

text = text.replace(old_resample_bot, new_resample_bot)

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
