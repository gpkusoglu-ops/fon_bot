import re

with open('/Users/alimacpc/fon/etf_telegram_bot.py', 'r', encoding='utf-8') as f:
    text = f.read()

start_marker = r'    hedef_str = ""\n    risk_str = ""'
end_marker = r'    try:\n        import us_paper_trader'

match1 = re.search(f"({start_marker}.*?)({end_marker})", text, re.DOTALL)

start2 = r'        bolum_1 = paper.get\("bolum_1", paper.get\("kasa_blogu", ""\)\)'
end2 = r'        if not final_end_msg.strip\(\) or final_end_msg.strip\(\) == baslik.strip\(\):'

match2 = re.search(f"({start2}.*?)({end2})", text, re.DOTALL)

if not match1 or not match2:
    print("Could not find the block to replace!")
    exit(1)

new_logic1 = """    bolum_2 = ""
    bolum_3 = ""
    bolum_4 = ""
    bolum_5 = ""
    try:
        if os.path.exists("/Users/alimacpc/fon/last_model_portfoy.txt"):
            with open("/Users/alimacpc/fon/last_model_portfoy.txt", "r", encoding="utf-8") as f:
                d = json.load(f)
                bolum_2 = d.get("bolum_2", "")
                bolum_3 = d.get("bolum_3", "")
                bolum_4 = d.get("bolum_4", "")
                bolum_5 = d.get("bolum_5", "")
    except Exception as e:
        pass

    try:
        import us_paper_trader"""


new_logic2 = """        bolum_1 = paper.get("bolum_1", "")
        if bolum_1:
            final_end_msg += bolum_1 + "\\n───────────────\\n"

        if bolum_2:
            final_end_msg += bolum_2 + "\\n───────────────\\n"

        if bolum_3:
            final_end_msg += bolum_3 + "\\n───────────────\\n"

        if bolum_4:
            final_end_msg += bolum_4 + "\\n───────────────\\n"

        if bolum_5:
            final_end_msg += bolum_5 + "\\n───────────────\\n"

        if not final_end_msg.strip() or final_end_msg.strip() == baslik.strip():"""

new_text = text[:match1.start(1)] + new_logic1 + text[match1.end(1):match2.start(1)] + new_logic2 + text[match2.end(1):]

with open('/Users/alimacpc/fon/etf_telegram_bot.py', 'w', encoding='utf-8') as f:
    f.write(new_text)

print("Patch applied to etf_telegram_bot.py")
