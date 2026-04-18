import anthropic
client = anthropic.Anthropic(api_key="YOUR_API_KEY_HERE")
for model in ["claude-2.1", "claude-instant-1.2"]:
    try:
        resp = client.messages.create(
            model=model, max_tokens=10, messages=[{"role": "user", "content": "hello"}]
        )
        print(f"{model} Success:", resp.content[0].text)
    except Exception as e:
        print(f"{model} Error:", e)
