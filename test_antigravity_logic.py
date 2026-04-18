import json, os

macro_path = "macro_metrics.json"
f_data = {"zskor_1ay": 5.40}

if os.path.exists(macro_path):
    with open(macro_path, "r") as f:
        macro = json.load(f)
    vix_val = macro.get("vix_level", 15.0)
    sp_corr = macro.get("bist_sp_corr", 0.4)
    sp_corr_5d = macro.get("bist_sp_corr_5d", sp_corr)
    
    is_shock = False
    if sp_corr_5d > (sp_corr + 0.3) or sp_corr_5d > 0.8:
        is_shock = True

    antigravity_logic = ""
    if sp_corr < 0.30:
        antigravity_logic = "🛰️ <b>Yarı-Ayrışma:</b> Roket kendi yakıtıyla uçuyor. İrtifa kontrolü yerel dinamiklerde."
    elif sp_corr < 0.60:
        antigravity_logic = "⚖️ <b>Paralel Seyir:</b> Küresel rüzgarla uyumluyuz ama kendi rotamızdayız. Dikkatli iyimserlik."
    else:
        antigravity_logic = "🔗 <b>Kritik Bağ:</b> Küresel yerçekimine yakalandık. S&P 500 düşerse BIST kaçınılmaz aşağı çekilir."

    zskor_primary = float(f_data.get("zskor_1ay", 0))
    if sp_corr < 0.30 and zskor_primary > 4.0:
        antigravity_logic += "\n🎈 <b>Yerel Şişme:</b> Dünya sakin ama biz çok şiştik. Kar realizasyonu vaktidir."
    elif sp_corr > 0.60 and zskor_primary > 4.0:
        antigravity_logic += "\n🚨 <b>Tehlike:</b> Hem biz şiştik hem dünya ile el eleyiz. Kaçacak yer yok!"

    print("--- ANTIGRAVITY RADARI ---")
    print(antigravity_logic)
    
    if is_shock:
        print("\n🚨 SİSTEMİK ŞOK RADARI AKTİF!")
    
    decision = "🚀 Karar: Trend hala güçlü."
    if is_shock or vix_val > 30:
        decision = "🛑 KARAR: Makro şok sinyali! Riskli fonları azalt."
        
    print(f"\n{decision}")
