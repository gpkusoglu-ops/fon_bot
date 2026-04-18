with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

# Replace the Güncel Radar building loops
target_1 = """            if longs:
                msg += "✅ <b>RADARDA OLAN (CALL) FIRSATLAR</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
                for s in longs:
                    msg += f"🟢 <b>#{s['ticker']}</b>  —  <b>{s['price']:.2f} ₺</b>\\n"
                    msg += f" ├ 📈 <b>RSI(14):</b> %{s['rsi_1d']:.1f}\\n"
                    msg += f" └ 🚀 <b>Laguerre:</b> {s['lrsi']:.2f}\\n\\n" """

replacement_1 = """            if longs:
                msg += "✅ <b>RADARDA OLAN (CALL) FIRSATLAR</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
                for s in longs:
                    msg += f"🟢 <b>#{s['ticker']}</b>  —  <b>{s['price']:.2f} ₺</b>\\n"
                    msg += f" ├ 🎯 <b>Giriş Fiyatı:</b> {s.get('entry_price', 0):.2f} ₺\\n"
                    msg += f" ├ 💰 <b>Anlık Kâr:</b> %{s.get('pnl', 0):.2f} (Zirve: %{s.get('peak_pnl', 0):.2f})\\n"
                    msg += f" ├ 📈 <b>RSI(14):</b> %{s['rsi_1d']:.1f}\\n"
                    msg += f" └ 🚀 <b>Laguerre:</b> {s['lrsi']:.2f}\\n\\n" """

target_2 = """            if hedges:
                msg += "🛡 <b>RADARDA OLAN (HEDGE/PUT) POZİSYONLARI</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
                for s in hedges:
                    msg += f"🟡 <b>#{s['ticker']}</b>  —  <b>{s['price']:.2f} ₺</b>\\n"
                    msg += f" ├ 📉 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Aşırı Alım)\\n"
                    msg += f" └ 🩸 <b>Durum:</b> Düzeltme İhtimali\\n\\n" """

replacement_2 = """            if hedges:
                msg += "🛡 <b>RADARDA OLAN (HEDGE/PUT) POZİSYONLARI</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
                for s in hedges:
                    msg += f"🟡 <b>#{s['ticker']}</b>  —  <b>{s['price']:.2f} ₺</b>\\n"
                    msg += f" ├ 🎯 <b>Giriş Fiyatı:</b> {s.get('entry_price', 0):.2f} ₺\\n"
                    msg += f" ├ 💰 <b>Anlık Kâr:</b> %{s.get('pnl', 0):.2f} (Zirve: %{s.get('peak_pnl', 0):.2f})\\n"
                    msg += f" ├ 📉 <b>RSI(14):</b> %{s['rsi_1d']:.1f} (Aşırı Alım)\\n"
                    msg += f" └ 🩸 <b>Durum:</b> Düzeltme İhtimali\\n\\n" """

target_3 = """            if exits:
                msg += "🚨 <b>ÇIKIŞ İSTENENLER (STOP-LOSS)</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
                for s in exits:
                    msg += f"🔴 <b>#{s['ticker']}</b>  —  <b>{s['price']:.2f} ₺</b>\\n"
                    msg += f" └ ⚠️ <b>Durum:</b> Tamamen Terk Et.\\n\\n" """

replacement_3 = """            if exits:
                msg += "🚨 <b>ÇIKIŞ İSTENENLER (STOP-LOSS)</b>\\n━━━━━━━━━━━━━━━━━━━━━━━━━\\n"
                for s in exits:
                    msg += f"🔴 <b>#{s['ticker']}</b>  —  <b>{s['price']:.2f} ₺</b>\\n"
                    msg += f" ├ 🎯 <b>Giriş Fiyatı:</b> {s.get('entry_price', 0):.2f} ₺\\n"
                    msg += f" ├ 💰 <b>Nihai Kâr/Zarar:</b> %{s.get('pnl', 0):.2f}\\n"
                    msg += f" └ ⚠️ <b>Durum:</b> Tamamen Terk Et.\\n\\n" """

if target_1 in text: text = text.replace(target_1, replacement_1)
else: print("FAILED target 1")
if target_2 in text: text = text.replace(target_2, replacement_2)
else: print("FAILED target 2")
if target_3 in text: text = text.replace(target_3, replacement_3)
else: print("FAILED target 3")

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
