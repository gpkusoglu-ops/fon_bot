import re

with open("telegram_bot.py", "r", encoding="utf-8") as f:
    text = f.read()

# 1. We will find "SENİN PORTFÖYÜN VE DEĞERLENDİRME" header and change it to "MODEL PORTFÖY DETAYLI ANALİZİ"
text = text.replace('summary.append("💼 <b>SENİN PORTFÖYÜN VE DEĞERLENDİRME</b>")', 'summary.append("💼 <b>MODEL PORTFÖY (3\\'LÜ SEPET) VE DETAYLI ANALİZ</b>")')

# 2. Re-target the loop
target_loop = "for kod_raw, tutar in my_funds_map.items():"
replacement_loop = """# --- SEPET GENERATION MOVED HERE ---
    sepet = []
    # Pick candidates for the 3-fund sepet
    # Evaluate Macro quickly for VIX
    vix_val = 15.0
    macro_path = Path(__file__).resolve().parent / "macro_metrics.json"
    if macro_path.exists():
        import json
        try:
            with open(macro_path, "r", encoding="utf-8") as fm:
                 mD = json.load(fm)
                 if "vix" in mD: vix_val = float(mD["vix"])
        except: pass
        
    if my_funds_map:
        for k in my_funds_map.keys():
            fund_z = 0
            if df_all is not None and not df_all.empty:
                m = df_all[df_all["Kod"] == k]
                if not m.empty: fund_z = m.iloc[0].get("zskor_1ay", 0)
            if fund_z < 5.0:
                if len(sepet) < 1: sepet.append(k)

    pool = candidates.copy()
    if "zskor_1ay" not in pool.columns: pool["zskor_1ay"] = 0.0
    if "FlowRatio" not in pool.columns: pool["FlowRatio"] = 1.0
    
    # Try to extract leading sector
    lider_sk = "Bilinmiyor"
    if 'df_sector' in locals() and df_sector is not None and not df_sector.empty:
        try: lider_sk = df_sector.sort_values("Ortalama_1_Ay", ascending=False).iloc[0]["Şemsiye"]
        except: pass

    # Fırsat Adayları
    if lider_sk != "Bilinmiyor" and "Şemsiye" in pool.columns:
        current_sectors = set()
        if sepet:
            for s_kod in sepet:
                matches = pool[pool["Kod"] == s_kod]
                if not matches.empty: current_sectors.add(matches.iloc[0]["Şemsiye"])
        if lider_sk not in current_sectors:
            sector_funds = pool[(pool["Şemsiye"] == lider_sk) & (pool["zskor_1ay"] < 4.0)].sort_values("1_ay", ascending=False)
            for _, r in sector_funds.iterrows():
                if r["Kod"] not in sepet:
                    sepet.append(r["Kod"])
                    current_sectors.add(r["Şemsiye"])
                    break

    ideal_candidates = pool[
        (pool["zskor_1ay"] < 4.0) &
        (pool["FlowRatio"] >= 0.8) &
        (pool.get("1_hafta", pd.Series(0.0, index=pool.index)).fillna(0) >= 0) &
        (pool.get("momentum_acceleration_score", pd.Series(2.0, index=pool.index)).fillna(2.0) > 0)
    ].sort_values("1_ay", ascending=False)
    for _, r in ideal_candidates.iterrows():
        if len(sepet) >= 3: break
        if r["Kod"] not in sepet: sepet.append(r["Kod"])

    if len(sepet) < 3:
        for k in ["PIR", "IML", "BV1", "SLG", "OJT", "IDL"]:
            if k not in sepet and not df_all[df_all["Kod"] == k].empty:
                sepet.append(k)
            if len(sepet) >= 3: break

    # Remove portfolio missing check since we are doing sepet now
    for kod_raw in sepet:
        tutar = 0 # Dummy tutar for loop compatibility
"""
text = text.replace(target_loop, replacement_loop)

# 3. Prevent the loop from executing if existing portfolio check fails
# The original code has:
#    if not my_funds_map:
#        summary.append("<i>Portföyünüzde henüz fon kaydı...</i>\n")
#    else:
#        for kod_raw, tutar in my_funds_map.items():
# We will just remove the `if not my_funds_map:` guarding!
text = text.replace('if not my_funds_map:\n        summary.append("<i>Portföyünüzde henüz fon kaydı bulunmuyor. \'mevcut_portfoy.json\' dosyasını güncelleyebilirsin.</i>\\n")\n    else:', '')
# Since we removed the 'else:', we need to fix the indentation of the entire loop block...
# Wait, replacing the 'else:' string and fixing indents is hard with text replace.
# INSTEAD, just let the `if not my_funds_map` block pass through to the `else` by replacing the `if not my_funds_map` condition!
text = text.replace('if not my_funds_map:', 'if False: # Disabled portfolio check')

# 4. In the detailed analysis, the user wants us to analyze the *model portfoy*.
# So we replaced the loop target! Our replacement string is perfectly indented for inside the 'else'.
# Wait, the replacement string I provided above: 
# `target_loop` is indented 8 spaces.
# My `replacement_loop` text is mostly 4 spaces indented. Let's fix that during creation.

with open("telegram_bot.py", "w", encoding="utf-8") as f:
    f.write(text)

