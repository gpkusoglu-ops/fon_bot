import json
with open("macro_state.json", "r") as f:
    data = json.load(f)
if "XUTUM.IS" in data:
    del data["XUTUM.IS"]
with open("macro_state.json", "w") as f:
    json.dump(data, f, indent=4)
