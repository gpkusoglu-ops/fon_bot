with open("scripts/varant_bot.py", "r") as f:
    text = f.read()

# 1. Add consecutive_losses tracking in the loop
old_state = "        state = 0\n        hedge_state = 0\n        peak_price = np.nan"
new_state = "        consecutive_losses = 0\n        state = 0\n        hedge_state = 0\n        peak_price = np.nan"
text = text.replace(old_state, new_state)

old_just = """            if state == 0 and just_exited:
                pos_type = just_exited
                if i == len(df_1d) - 1:
                    last_peak = peak_price"""
                    
new_just = """            if state == 0 and just_exited:
                pos_type = just_exited
                if pnl < 0:
                    consecutive_losses += 1
                else:
                    consecutive_losses = 0
                if i == len(df_1d) - 1:
                    last_peak = peak_price"""
text = text.replace(old_just, new_just)

# Return HEAL if triggered
old_return = """        if state != prev_st:
            if state == 1 and prev_st == 0:
                # Yeni AL sinyali
                res["type"] = "BUY_CALL"
                res["pnl"] = 0
            elif state == -1 and prev_st == 0:"""
            
new_return = """        if state == 0 and prev_st != 0 and consecutive_losses >= 2:
            return {"action": "HEAL", "ticker": ticker, "old_tf": tf}
            
        if state != prev_st:
            if state == 1 and prev_st == 0:
                # Yeni AL sinyali
                res["type"] = "BUY_CALL"
                res["pnl"] = 0
            elif state == -1 and prev_st == 0:"""
text = text.replace(old_return, new_return)

# Catch HEAL in the async loop
old_loop = """        if not res: continue
        
        if res["type"] == "BUY_CALL":"""
        
new_loop = """        if not res: continue
        
        if res.get("action") == "HEAL":
            import optimizer
            new_tf = await loop.run_in_executor(None, optimizer.optimize_single, tk)
            if new_tf and new_tf != tf:
                timeframes[tk] = new_tf
                with open("timeframes_config.json", "w") as f:
                    import json
                    json.dump(timeframes, f, indent=4)
                await bot.send_message(chat_id=CHAT_ID, text=f"🔄 <b>#{tk}</b> üst üste 2 zarar yazdı. Vites değiştirildi! Yeni Sistem: {new_tf}", parse_mode='HTML')
            else:
                await bot.send_message(chat_id=CHAT_ID, text=f"⚠️ <b>#{tk}</b> aşırı toksik. Hiçbir grafikte güvenli trade fırsatı bırakmıyor, bir süre işlemi askıya alın!", parse_mode='HTML')
            continue
            
        if res["type"] == "BUY_CALL":"""
text = text.replace(old_loop, new_loop)

with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
