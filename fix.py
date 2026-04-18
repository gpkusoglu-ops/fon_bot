import re

def reorder_bot():
    with open("telegram_bot.py", "r", encoding="utf-8") as f:
        text = f.read()

    # 1. Change header
    text = text.replace(
        'summary.append("💼 <b>SENİN PORTFÖYÜN VE DEĞERLENDİRME</b>")', 
        'summary.append("💼 <b>MODEL PORTFÖY (3\\'LÜ SEPET) DETAYLI ANALİZİ</b>")'
    )

    # 2. Disable portfolio empty check
    text = text.replace(
        'if not my_funds_map:',
        'if False:'
    )

    # 3. Change the detailed analysis loop to iterate over `sepet` instead of `my_funds_map`
    # We must construct `sepet` right before the loop.
    res = []
    lines = text.split("\\n")
    for i, line in enumerate(lines):
        if 'for kod_raw, tutar in my_funds_map.items():' in line:
            # Inject sepet creation here
            indent = line[:len(line) - len(line.lstrip())]
            sepet_code = f"""{indent}# Generate `sepet` (Model Portfolio) dynamically for analysis
{indent}sepet = []
{indent}vix_val = 15.0
{indent}macro_path = Path(__file__).resolve().parent / "macro_metrics.json"
{indent}if macro_path.exists():
{indent}    import json
{indent}    try:
{indent}        with open(macro_path, "r", encoding="utf-8") as fm:
{indent}             mD = json.load(fm)
{indent}             if "vix" in mD: vix_val = float(mD["vix"])
{indent}    except: pass

{indent}if my_funds_map:
{indent}    for k in my_funds_map.keys():
{indent}        fund_z = 0
{indent}        if df_all is not None and not df_all.empty:
{indent}            m = df_all[df_all["Kod"] == k]
{indent}            if not m.empty: fund_z = m.iloc[0].get("zskor_1ay", 0)
{indent}        if fund_z < 5.0:
{indent}            if len(sepet) < 1: sepet.append(k)

{indent}pool = candidates.copy()
{indent}if "zskor_1ay" not in pool.columns: pool["zskor_1ay"] = 0.0
{indent}if "FlowRatio" not in pool.columns: pool["FlowRatio"] = 1.0

{indent}lider_sk = "Bilinmiyor"
{indent}if df_sector is not None and not df_sector.empty:
{indent}    try:
{indent}        lider_sk = df_sector.sort_values("Ortalama_1_Ay", ascending=False).iloc[0]["Şemsiye"]
{indent}    except: pass

{indent}if lider_sk != "Bilinmiyor" and "Şemsiye" in pool.columns:
{indent}    current_sectors = set()
{indent}    for s_kod in sepet:
{indent}        matches = pool[pool["Kod"] == s_kod]
{indent}        if not matches.empty: current_sectors.add(matches.iloc[0]["Şemsiye"])
{indent}    if lider_sk not in current_sectors:
{indent}        sector_funds = pool[(pool["Şemsiye"] == lider_sk) & (pool["zskor_1ay"] < 4.0)].sort_values("1_ay", ascending=False)
{indent}        for _, r in sector_funds.iterrows():
{indent}            if r["Kod"] not in sepet:
{indent}                sepet.append(r["Kod"])
{indent}                current_sectors.add(r["Şemsiye"])
{indent}                break

{indent}ideal_candidates = pool[(pool["zskor_1ay"] < 4.0) & (pool["FlowRatio"] >= 0.8)].sort_values("1_ay", ascending=False)
{indent}for _, r in ideal_candidates.iterrows():
{indent}    if len(sepet) >= 3: break
{indent}    if r["Kod"] not in sepet: sepet.append(r["Kod"])

{indent}if len(sepet) < 3:
{indent}     # extreme fallback
{indent}     for fallback_kod in ["PIR", "IML", "TLY", "IDL"]:
{indent}         if len(sepet) >= 3: break
{indent}         if fallback_kod not in sepet: sepet.append(fallback_kod)

{indent}for kod_raw in sepet:"""
            res.append(sepet_code)
        else:
            res.append(line)

    text = "\\n".join(res)

    with open("telegram_bot.py", "w", encoding="utf-8") as f:
        f.write(text)

if __name__ == "__main__":
    reorder_bot()
