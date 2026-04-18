import os
filepath = '/Users/alimacpc/fon/tum_fon_turleri.txt'

with open(filepath, 'r', encoding='utf-8') as f:
    lines = f.readlines()

out = []
for line in lines:
    if line.startswith('▪️ ') and '1H:' in line and '1G:' in line:
        if " 🟩 " in line:
            parts = line.split(" 🟩 ")
            right = "🟩 " + parts[1].strip()
            left = parts[0].replace('▪️ ', '').strip()
            out.append(f"▪️ {right} | {left}\n")
        elif " 🟥 " in line:
            parts = line.split(" 🟥 ")
            right = "🟥 " + parts[1].strip()
            left = parts[0].replace('▪️ ', '').strip()
            out.append(f"▪️ {right} | {left}\n")
        else:
            out.append(line)
    else:
        out.append(line)

with open(filepath, 'w', encoding='utf-8') as f:
    f.writelines(out)

print("Macro lines realigned successfully flush left!")
