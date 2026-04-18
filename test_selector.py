import json

# Set up test AL signals for GOLD and SILVER
macro_state = {
    "XU100.IS": {"sinyal": "NÖTR"},
    "GC=F": {"sinyal": "AL"},
    "SI=F": {"sinyal": "AL"}
}
with open("macro_state.json", "w", encoding="utf-8") as f:
    json.dump(macro_state, f)

# Create a small dummy all_funds_data.xlsx to test without crashing
import pandas as pd
df = pd.DataFrame([
    {"Kod": "MAC", "Şemsiye": "Hisse Senedi Şemsiye Fonu", "1_ay": 5.0, "zskor_1ay": 1.0, "FlowRatio": 1.5, "momentum_acceleration_score": 1.0, "1_hafta": 1.0},
    {"Kod": "KZL", "Şemsiye": "Kıymetli Madenler Şemsiye Fonu", "1_ay": 6.0, "zskor_1ay": 2.0, "FlowRatio": 1.2, "momentum_acceleration_score": 2.0, "1_hafta": 1.5},
    {"Kod": "TGE", "Şemsiye": "Karma Şemsiye Fonu", "1_ay": 3.0, "zskor_1ay": 0.5, "FlowRatio": 0.9, "momentum_acceleration_score": 1.0, "1_hafta": 0.5},
])
df.to_excel("all_funds_data.xlsx", index=False)
