import re

with open("scripts/varant_bot.py", "r", encoding="utf-8") as f:
    content = f.read()
    
# We will just split by lines and fix lines that end with a broken string quote
lines = content.split('\n')
i = 0
while i < len(lines):
    if lines[i].endswith('(') or lines[i].startswith('msg') or "msg +=" in lines[i] or r'msg =' in lines[i]:
        # If line has an unclosed quote, it will cause SyntaxError
        # Let's just fix the specific blocks we inserted!
        pass
    i += 1

# Actually a targeted substitution:
content = content.replace('      msg += "🟢 <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\n"\n          for s in longs:', '        msg += "🟢 <b>AÇIKTA BEKLEYEN KÂRLI POZİSYONLAR (LONG)</b>\\n"\n        for s in longs:')

# Why bother? The exact block starts at `async def session_summary_job`
import ast
try:
    ast.parse(content)
except SyntaxError:
    # Let's do a harsh replace of characters
    content = content.replace('"\n', '\\n"\n')
    content = content.replace("'\n", "\\'\n")
