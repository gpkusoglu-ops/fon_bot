import json

with open("/Users/alimacpc/fon/us_paper_portfolio.json", "r") as f:
    port = json.load(f)

port["daily_target_weights"]["2026-04-16"] = {
    "IONL": 20.65175861750738,
    "QBTX": 19.164665116769537,
    "CRDU": 17.13968772437357,
    "QPUX": 16.633052306723503,
    "QUBX": 14.327972763386546,
    "RGTU": 12.082863471239467
}

with open("/Users/alimacpc/fon/us_paper_portfolio.json", "w") as f:
    json.dump(port, f, indent=4)
