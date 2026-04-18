import os

files = ["Varant_Bot_Indicator.pine", "Varant_Bot_Strategy.pine"]

for file in files:
    if not os.path.exists(file): continue
    with open(file, "r") as f:
        text = f.read()
        
    text = text.replace("var float pos_peak_price = na\n\nif in_long", "var float pos_peak_price = na\nvar float pos_dip_price = na\n\nif in_long")
    
    text = text.replace(
        "if in_long\n    pos_peak_price := na(pos_peak_price) ? high : math.max(pos_peak_price, high)\nif in_short\n    pos_peak_price := na(pos_peak_price) ? low : math.min(pos_peak_price, low)",
        "if in_long\n    pos_peak_price := na(pos_peak_price) ? high : math.max(pos_peak_price, high)\n    pos_dip_price := na(pos_dip_price) ? low : math.min(pos_dip_price, low)\nif in_short\n    pos_peak_price := na(pos_peak_price) ? low : math.min(pos_peak_price, low)\n    pos_dip_price := na(pos_dip_price) ? high : math.max(pos_dip_price, high)"
    )
    
    text = text.replace("pos_peak_price := na\n    \n    // Dashboard variables", "pos_peak_price := na\n    pos_dip_price := na\n    \n    // Dashboard variables")
    text = text.replace("pos_peak_price := na\n\n    // Dashboard variables", "pos_peak_price := na\n    pos_dip_price := na\n\n    // Dashboard variables")

    old_pnl = """    float peak_pnl = 0.0
    if state == 1 or state == 11
        peak_pnl := (pos_peak_price - pos_entry_price) / pos_entry_price * 100
    else if state == -1 or state == -11
        peak_pnl := (pos_entry_price - pos_peak_price) / pos_entry_price * 100"""
        
    new_pnl = """    float peak_pnl = 0.0
    float dip_pnl = 0.0
    if state == 1 or state == 11
        peak_pnl := (pos_peak_price - pos_entry_price) / pos_entry_price * 100
        dip_pnl := (pos_dip_price - pos_entry_price) / pos_entry_price * 100
    else if state == -1 or state == -11
        peak_pnl := (pos_entry_price - pos_peak_price) / pos_entry_price * 100
        dip_pnl := (pos_entry_price - pos_dip_price) / pos_entry_price * 100"""
        
    text = text.replace(old_pnl, new_pnl)
    
    text = text.replace('"Görülen Zirve/Dip (Max %):"', '"Max/Min Görülen:"')
    text = text.replace('table.cell(t_id, 1, 4, "%" + str.tostring(peak_pnl, "#.##"),', 'table.cell(t_id, 1, 4, "%" + str.tostring(peak_pnl, "#.##") + " | %" + str.tostring(dip_pnl, "#.##"),')
    
    with open(file, "w") as f:
        f.write(text)
