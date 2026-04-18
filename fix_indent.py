with open("scripts/varant_bot.py", "r") as f:
    text = f.read()
text = text.replace("        from ta.momentum import RSIIndicator\nimport os\nimport json", "        from ta.momentum import RSIIndicator\n        import os\n        import json")
with open("scripts/varant_bot.py", "w") as f:
    f.write(text)
