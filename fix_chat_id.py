with open("scripts/varant_bot.py", "r") as f:
    content = f.read()

# process_warrants fonksiyonunun başlangıcını bul
start_idx = content.find("async def process_warrants")
# process_warrants'ın sonunu (kabaca) yeni bir async def ile bulabiliriz
end_idx = content.find("async def start_command", start_idx)

process_body = content[start_idx:end_idx]
fixed_body = process_body.replace("CHAT_ID", "target_chat")
# İlk satırdaki CHAT_ID argümanın kalması için ufak bir düzeltme:
fixed_body = fixed_body.replace("target_chat = dynamic_chat_id if dynamic_chat_id else target_chat", "target_chat = dynamic_chat_id if dynamic_chat_id else CHAT_ID")
# return json fallbacks
fixed_body = fixed_body.replace('chat_id": target_chat', 'chat_id": target_chat')

content = content[:start_idx] + fixed_body + content[end_idx:]

with open("scripts/varant_bot.py", "w") as f:
    f.write(content)

