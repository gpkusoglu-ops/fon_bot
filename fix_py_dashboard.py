with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

# I will use regex or simple string replacement to replace the single line with three lines.
# Previous format: msg += f" ├ 💰 <b>Anlık Kâr/Zarar:</b> %{s['pnl']:.2f} (Max: %{s['peak_pnl']:.2f} | Min: %{s.get('dip_pnl', 0):.2f})\n"

old1 = "if s.get('pnl', 0) != 0 or s.get('peak_pnl', 0) != 0:\n                    msg += f\" ├ 💰 <b>Anlık Kâr/Zarar:</b> %{s['pnl']:.2f} (Max: %{s['peak_pnl']:.2f} | Min: %{s.get('dip_pnl', 0):.2f})\\n\""
new1 = "if s.get('pnl', 0) != 0 or s.get('peak_pnl', 0) != 0:\n                    msg += f\" ├ 💰 <b>Anlık Kâr/Zarar:</b> %{s['pnl']:.2f}\\n\"\n                    msg += f\" ├ 🔼 <b>Görülen Max Kâr:</b> %{s['peak_pnl']:.2f}\\n\"\n                    msg += f\" ├ 🔽 <b>Görülen Max Dip:</b> %{s.get('dip_pnl', 0):.2f}\\n\""
text = text.replace(old1, new1)

old2 = "if s.get('pnl', 0) != 0 or s.get('peak_pnl', 0) != 0:\n                        msg += f\" ├ 💰 <b>Anlık Kâr/Zarar:</b> %{s['pnl']:.2f} (Max: %{s['peak_pnl']:.2f} | Min: %{s.get('dip_pnl', 0):.2f})\\n\""
new2 = "if s.get('pnl', 0) != 0 or s.get('peak_pnl', 0) != 0:\n                        msg += f\" ├ 💰 <b>Anlık Kâr/Zarar:</b> %{s['pnl']:.2f}\\n\"\n                        msg += f\" ├ 🔼 <b>Görülen Max Kâr:</b> %{s['peak_pnl']:.2f}\\n\"\n                        msg += f\" ├ 🔽 <b>Görülen Max Dip:</b> %{s.get('dip_pnl', 0):.2f}\\n\""
text = text.replace(old2, new2)

old3 = "if s.get('pnl', 0) != 0 or s.get('peak_pnl', 0) != 0:\n                    msg += f\" ├ 💰 <b>Kapanış Kâr/Zarar:</b> %{s['pnl']:.2f} (Max: %{s['peak_pnl']:.2f} | Min: %{s.get('dip_pnl', 0):.2f})\\n\""
new3 = "if s.get('pnl', 0) != 0 or s.get('peak_pnl', 0) != 0:\n                    msg += f\" ├ 💰 <b>Kapanış Kâr/Zarar:</b> %{s['pnl']:.2f}\\n\"\n                    msg += f\" ├ 🔼 <b>Ulaşılan Max Kâr:</b> %{s['peak_pnl']:.2f}\\n\"\n                    msg += f\" ├ 🔽 <b>Ulaşılan Max Dip:</b> %{s.get('dip_pnl', 0):.2f}\\n\""
text = text.replace(old3, new3)

old4 = "if s.get('pnl', 0) != 0 or s.get('peak_pnl', 0) != 0:\n                        msg += f\" ├ 💰 <b>Kapanış Kâr/Zarar:</b> %{s['pnl']:.2f} (Max: %{s['peak_pnl']:.2f} | Min: %{s.get('dip_pnl', 0):.2f})\\n\""
new4 = "if s.get('pnl', 0) != 0 or s.get('peak_pnl', 0) != 0:\n                        msg += f\" ├ 💰 <b>Kapanış Kâr/Zarar:</b> %{s['pnl']:.2f}\\n\"\n                        msg += f\" ├ 🔼 <b>Ulaşılan Max Kâr:</b> %{s['peak_pnl']:.2f}\\n\"\n                        msg += f\" ├ 🔽 <b>Ulaşılan Max Dip:</b> %{s.get('dip_pnl', 0):.2f}\\n\""
text = text.replace(old4, new4)

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
