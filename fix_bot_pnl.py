with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

old_just = """            if state == 0 and just_exited:
                pos_type = just_exited
                if pnl < 0:
                    consecutive_losses += 1
                else:
                    consecutive_losses = 0"""

new_just = """            if state == 0 and just_exited:
                pos_type = just_exited
                _pnl = ((close - entry_price) / entry_price) * 100 if 'LONG' in just_exited else ((entry_price - close) / entry_price) * 100
                if _pnl < 0:
                    consecutive_losses += 1
                else:
                    consecutive_losses = 0"""
                    
text = text.replace(old_just, new_just)

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
