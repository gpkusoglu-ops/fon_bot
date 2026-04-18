with open("scripts/optimizer.py", "r") as f:
    text = f.read()

old_str = "            if ltd and ltd > cutoff_date:"
new_str = "            ltd_naive = ltd.tz_localize(None) if (ltd and hasattr(ltd, 'tzinfo') and ltd.tzinfo is not None) else ltd\n            if ltd_naive and ltd_naive > cutoff_date:"
text = text.replace(old_str, new_str)

with open("scripts/optimizer.py", "w") as f:
    f.write(text)
