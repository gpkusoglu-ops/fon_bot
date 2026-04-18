with open("Varant_Bot_Indicator.pine", "r") as f:
    text = f.read()

# adding var float dip_price
text = text.replace("var float peak_price = na\nvar float entry_price = na", "var float peak_price = na\nvar float dip_price = na\nvar float entry_price = na")

# adding to LONG
text = text.replace("peak_price := high\n        entry_price := close\n        signal_long := true", "peak_price := high\n        dip_price := low\n        entry_price := close\n        signal_long := true")

text = text.replace("peak_price := math.max(nz(peak_price, high), high)\n    cond_trail_long", "peak_price := math.max(nz(peak_price, high), high)\n    dip_price := math.min(nz(dip_price, low), low)\n    cond_trail_long")

text = text.replace("peak_price := na\n        entry_price := na", "peak_price := na\n        dip_price := na\n        entry_price := na")

# adding to SHORT
text = text.replace("peak_price := low\n        entry_price := close\n        signal_short := true", "peak_price := low\n        dip_price := high\n        entry_price := close\n        signal_short := true")

text = text.replace("peak_price := math.min(nz(peak_price, low), low)\n    cond_trail_short", "peak_price := math.min(nz(peak_price, low), low)\n    dip_price := math.max(nz(dip_price, high), high)\n    cond_trail_short")

# dashboard variables
text = text.replace("float peak_pnl = na\n    \n    if state", "float peak_pnl = na\n    float dip_pnl = na\n    \n    if state")

text = text.replace("peak_pnl := ((peak_price - entry_price) / entry_price) * 100\n    else if", "peak_pnl := ((peak_price - entry_price) / entry_price) * 100\n            if not na(dip_price)\n                dip_pnl := ((dip_price - entry_price) / entry_price) * 100\n    else if")

text = text.replace("peak_pnl := ((entry_price - peak_price) / entry_price) * 100\n        \n    table", "peak_pnl := ((entry_price - peak_price) / entry_price) * 100\n            if not na(dip_price)\n                dip_pnl := ((entry_price - dip_price) / entry_price) * 100\n        \n    table")

# dashboard table lines
old_table = '    table.cell(dash, 0, 4, "Max/Min Görülen:", text_color=color.white, bgcolor=color.new(color.black, 30))\n    table.cell(dash, 1, 4, na(peak_pnl) ? "-" : ("%" + str.tostring(peak_pnl, "#.##")), text_color=color.white, bgcolor=color.new(color.blue, 60), text_font_family=font.family_monospace)'
new_table = '    table.cell(dash, 0, 4, "Görülen Max Kâr:", text_color=color.white, bgcolor=color.new(color.black, 30))\n    table.cell(dash, 1, 4, na(peak_pnl) ? "-" : ("%" + str.tostring(peak_pnl, "#.##")), text_color=color.white, bgcolor=color.new(color.green, 60), text_font_family=font.family_monospace)\n    table.cell(dash, 0, 5, "Görülen Max Dip:", text_color=color.white, bgcolor=color.new(color.black, 30))\n    table.cell(dash, 1, 5, na(dip_pnl) ? "-" : ("%" + str.tostring(dip_pnl, "#.##")), text_color=color.white, bgcolor=color.new(color.red, 60), text_font_family=font.family_monospace)'

text = text.replace(old_table, new_table)
text = text.replace('var table dash = table.new(position.top_right, 2, 5,', 'var table dash = table.new(position.top_right, 2, 6,')

with open("Varant_Bot_Indicator.pine", "w") as f:
    f.write(text)

