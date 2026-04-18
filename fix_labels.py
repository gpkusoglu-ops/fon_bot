import os

files = ["Varant_Bot_Indicator.pine", "Varant_Bot_Strategy.pine"]

for file in files:
    if not os.path.exists(file): continue
    with open(file, "r") as f:
        text = f.read()

    # Change Zirve Kar to Görülen Max Kâr:
    text = text.replace('"Zirve Kâr (Max %):"', '"Görülen Max Kâr:"')
    # Change Dip Zarar to Görülen Max Dip:
    text = text.replace('"Dip Zarar (Min %):"', '"Görülen Max Dip:"')
    
    with open(file, "w") as f:
        f.write(text)
