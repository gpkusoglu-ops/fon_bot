with open("scripts/varant_bot.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if "from datetime import datetime" in line and "    from datetime" in line:
        continue
    if "import json" in line and "    import json" in line:
        continue
    if "import os" in line and "    import os" in line:
        continue
    if "import pytz" in line and "    import pytz" in line:
        continue
    new_lines.append(line)
        
with open("scripts/varant_bot.py", "w", encoding="utf-8") as f:
    f.writelines(new_lines)
