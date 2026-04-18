import os
import anthropic
import httpx
from dotenv import load_dotenv

load_dotenv("/Users/alimacpc/fon/.env")

# Force generic HTTP client without proxies to bypass LibreSSL/urllib hangups
http_client = httpx.Client(verify=False)

try:
    client = anthropic.Anthropic(
        api_key=os.environ.get("ANTHROPIC_API_KEY"),
        http_client=http_client
    )
    print("Testing claude-3-haiku-20240307...")
    res = client.messages.create(
        model="claude-3-haiku-20240307",
        max_tokens=10,
        messages=[{"role": "user", "content": "Hi"}]
    )
    print("Success Haiku:", res.content[0].text)
    
    print("Testing claude-3-5-sonnet-20241022...")
    res2 = client.messages.create(
        model="claude-3-5-sonnet-20241022",
        max_tokens=10,
        messages=[{"role": "user", "content": "Hi"}]
    )
    print("Success Sonnet:", res2.content[0].text)

except Exception as e:
    print(f"Error: {e}")

