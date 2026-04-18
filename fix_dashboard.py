import os

files = ["Varant_Bot_Indicator.pine", "Varant_Bot_Strategy.pine"]

for file in files:
    if not os.path.exists(file): continue
    with open(file, "r") as f:
        text = f.read()
        
    # Table dimensions
    text = text.replace("table.new(position.top_right, 2, 5,", "table.new(position.top_right, 2, 6,")
    
    # Replace the packing:
    old_text = 'table.cell(t_id, 0, 4, "Max/Min Görülen:", text_color=color.black, bgcolor=color.silver, text_size=size.small, text_halign=text.align_right)\n    table.cell(t_id, 1, 4, "%" + str.tostring(peak_pnl, "#.##") + " | %" + str.tostring(dip_pnl, "#.##"), text_color=color.white, bgcolor=color.new(color.blue, 20), text_size=size.small, text_halign=text.align_center)'

    new_text = 'table.cell(t_id, 0, 4, "Zirve Kâr (Max %):", text_color=color.black, bgcolor=color.silver, text_size=size.small, text_halign=text.align_right)\n    table.cell(t_id, 1, 4, "%" + str.tostring(peak_pnl, "#.##"), text_color=color.white, bgcolor=color.new(color.green, 20), text_size=size.small, text_halign=text.align_center)\n    table.cell(t_id, 0, 5, "Dip Zarar (Min %):", text_color=color.black, bgcolor=color.silver, text_size=size.small, text_halign=text.align_right)\n    table.cell(t_id, 1, 5, "%" + str.tostring(dip_pnl, "#.##"), text_color=color.white, bgcolor=color.new(color.red, 20), text_size=size.small, text_halign=text.align_center)'
        
    text = text.replace(old_text, new_text)
    
    with open(file, "w") as f:
        f.write(text)
