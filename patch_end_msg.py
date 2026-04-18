import re

with open('/Users/alimacpc/fon/etf_scanner_bot.py', 'r', encoding='utf-8') as f:
    text = f.read()

# find "except Exception as e:\n        print("Model portfoy yazilirken hata: ", e)"
target = r'        print\("Model portfoy yazilirken hata: ", e\)'

new_str = """        print("Model portfoy yazilirken hata: ", e)

    final_end_msg = "\\n\\n" + bolum2_str + "\\n" + bolum3_str + "\\n" + bolum4_str + "\\n" + bolum5_str + "\\n\\n"
"""

text = re.sub(target, new_str, text, count=1)
with open('/Users/alimacpc/fon/etf_scanner_bot.py', 'w', encoding='utf-8') as f:
    f.write(text)

