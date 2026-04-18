import re

file_paths = ['/Users/alimacpc/fon/telegram_bot.py', '/Users/alimacpc/fon/telegram_llm_bot.py']

for path in file_paths:
    with open(path, 'r') as f:
        content = f.read()

    # We want to replace the `izah` formatting:
    #                 if not reason_str.startswith("[") and "Haftalık delta" not in reason_str: # Prevent array leak bugs and irrelevant data
    #                     izah = reason_str
    
    # We will replace it with an aggressive regex strip to remove "[2] GMI | GMI (Serbest)" type tags.
    replacement = '''                # Aggressive strip for array leak bugs
                reason_clean = re.sub(r'^\\[\\d+\\][\\s\\S]*?\\|\\s*', '', reason_str).strip()
                if "Haftalık delta" not in reason_clean:
                    izah = reason_clean'''
                    
    content = re.sub(r'                if not reason_str.startswith\(\"\[\"\)[^\n]*\n\s*izah = reason_str', replacement, content)
    
    with open(path, 'w') as f:
        f.write(content)

print('Aksiyon patch applied!')
