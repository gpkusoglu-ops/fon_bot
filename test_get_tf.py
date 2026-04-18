import json

with open("timeframes_config.json", "r") as f:
    timeframes = json.load(f)

BIST_STOCKS = ["THYAO", "TCELL", "XU030", "GARAN", "KRDMD"]
for tk in BIST_STOCKS:
    print(f"{tk}: {timeframes.get(tk, '1h')}")
