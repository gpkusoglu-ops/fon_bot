import pandas as pd
pd.set_option('display.max_columns', None)
import glob
files = glob.glob("outputs/Fintables_*.xlsx") + glob.glob("scripts/outputs/Fintables_*.xlsx") + glob.glob("*.xlsx")
if files:
    f = max([f for f in files if "Fintables" in f], key=lambda x: x)
    df = pd.read_excel(f)
    print(df[df["Kod"] == "TGE"][["Kod", "1_hafta", "1_ay", "3_ay", "6_ay", "1_yil", "zskor_1ay", "FlowRatio"]])
