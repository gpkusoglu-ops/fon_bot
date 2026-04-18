import re

with open('/Users/alimacpc/fon/etf_scanner_bot.py', 'r', encoding='utf-8') as f:
    text = f.read()

# We need to target the block starting from `tahsisat_str = f"\n⚖️ <b>HEDEF TAHSİSAT PLANI (Güncel Ağırlık Dağılımı)</b>\n"`
# up to `    try:\n        import us_paper_trader` at line ~1723

start_marker = r'    tahsisat_str = f"\\n⚖️ <b>HEDEF TAHSİSAT PLANI \(Güncel Ağırlık Dağılımı\)</b>\\n"'
end_marker = r'    try:\n        import us_paper_trader\n        paper = us_paper_trader.get_paper_trader_report\(\)'

match = re.search(f"({start_marker}.*?)({end_marker})", text, re.DOTALL)
if not match:
    print("Could not find the block to replace!")
    exit(1)

new_logic = """
    # --- SYNC PORTFOLIO EARLY TO GET ACCURATE STATE BEFORE TAGGING ---
    try:
        import us_paper_trader
        target_weights = {row['Kod']: float(row['final_weight']) for _, row in top_final_df.iterrows()}
        port_pre_sync = us_paper_trader.load_portfolio()
        us_paper_trader.sync_paper_trade(target_weights)
        port = us_paper_trader.load_portfolio()
    except Exception as e:
        port_pre_sync = {"holdings": {}, "pending_orders": [], "target_history": {}, "cash_available": 100000}
        port = {"holdings": {}, "pending_orders": [], "target_history": {}, "cash_available": 100000}
    # -----------------------------------------------------------------

    bolum2_str = "💼 <b>BÖLÜM 2: POZİSYONU KORUNANLAR</b>\\n"
    bolum4_str = "💼 <b>BÖLÜM 4: PORTFÖYE YENİ GİRENLER</b>\\n"
    
    has_korunan = False
    has_yeni = False

    t_list = []
    
    for i, (_, row) in enumerate(top_final_df.iterrows()):
        w_val = row['final_weight']
        kod = row['Kod']
        t_list.append(kod)
        
        k_dur = current_durations.get(kod, 1)
        pre_holdings = port_pre_sync.get("holdings", {})

        a_l_2 = str(row.get('Ad', '')).lower()
        k_l_2 = str(kod).lower()
        if any(x in a_l_2 or x in k_l_2 for x in ['ionl', 'qbtx', 'ionq', 'qbts', 'quantum', 'ai ', 'artificial', 'ionx']):
            dayanak_isim = "Kuantum/AI"
        else:
            dayanak_isim = extract_dayanak(str(row.get('Ad', '')))
        d_etiket = f" ({dayanak_isim})" if dayanak_isim else ""

        defeated_str = ""
        if kod in defeated_clones_map:
            d_list = ", ".join(defeated_clones_map[kod])
            defeated_str += f"\\n   └ 🥊 <i>Elenen Klonlar: {d_list}</i>"
            
        if kod in ignored_better_clones:
            i_list = ", ".join(ignored_better_clones[kod])
            defeated_str += f"\\n   └ 💡 <i>Rotasyon Feragati: {i_list}</i>"
            
        if kod in pre_holdings:
            has_korunan = True
            bolum2_str += f"▪️ %{w_val:.1f} {kod}{d_etiket} 🏆 [Kelly: {k_dur}G]{defeated_str}\\n"
        else:
            has_yeni = True
            bolum4_str += f"▪️ %{w_val:.1f} {kod}{d_etiket} 🏆 [Kelly: {k_dur}G]{defeated_str}\\n"
            
    if dropped_top10:
        bolum2_str += "\\n🚫 <b>Ağırlığı Yetersiz Bulunarak Elenenler (%10'dan az):</b>\\n"
        dk_len = len(dropped_top10)
        if dk_len > 10:
            last_10 = dropped_top10[-10:]
            bolum2_str += "▪️ " + " | ".join(last_10[:5]) + "\\n▪️ " + " | ".join(last_10[5:]) + f"\\n... <i>ve ({dk_len - 10}) fon daha elendi.</i>\\n"
        else:
            bolum2_str += "▪️ " + " | ".join(dropped_top10) + " (Risk/ağırlık verimsiz)\\n"

    if not has_korunan:
        bolum2_str += "✅ Korunan işlem bulunmuyor.\\n"
    if not has_yeni:
        bolum4_str += "✅ Yeni giriş bulunmamaktadır.\\n"

    bolum3_str = "💼 <b>BÖLÜM 3: PORTFÖYDEN ÇIKANLAR</b>\\n"
    cikanlar = [t for t in port_pre_sync.get("holdings", {}).keys() if t not in t_list]
    if not cikanlar:
        bolum3_str += "✅ Satılacak herhangi bir varlık bulunmamaktadır.\\n"
    else:
        for c in cikanlar:
            bolum3_str += f"▪️ {c}\\n"

    risk_warning = get_portfolio_correlation(top_final_df, all_etf_pct, macro_pct, macro_names)
    bolum5_str = "💼 <b>BÖLÜM 5: RİSK PARAMETRELERİ</b>\\n"
    clean_risk = str(risk_warning).replace("⚠️ <b>RİSK VE MARUZİYET ANALİZİ</b>\\n", "").strip()
    bolum5_str += clean_risk + "\\n"

    try:
        with open("/Users/alimacpc/fon/last_model_portfoy.txt", "w", encoding="utf-8") as f:
            import json
            json.dump({
                "bolum_2": bolum2_str,
                "bolum_3": bolum3_str,
                "bolum_4": bolum4_str,
                "bolum_5": bolum5_str
            }, f, ensure_ascii=False)
    except Exception as e:
        print("Model portfoy yazilirken hata: ", e)

"""

new_text = text[:match.start()] + new_logic + text[match.end(2):]
with open('/Users/alimacpc/fon/etf_scanner_bot.py', 'w', encoding='utf-8') as f:
    f.write(new_text)

print("Patch applied to etf_scanner_bot.py")
