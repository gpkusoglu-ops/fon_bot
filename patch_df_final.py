import re

file_paths = ['/Users/alimacpc/fon/telegram_bot.py']

for path in file_paths:
    with open(path, 'r') as f:
        content = f.read()

    # Bypass parse_gpt_final_selection entirely to return an empty dataframe
    # This forces the bot to fall back onto the mathematically pure df_all
    
    replacement = '''def parse_gpt_final_selection(txt_path):
    return pd.DataFrame()
    
def dummy_parse_gpt_final_selection(txt_path):'''
    
    content = content.replace('def parse_gpt_final_selection(txt_path):', replacement)
    
    with open(path, 'w') as f:
        f.write(content)

print('df_final patch applied!')
