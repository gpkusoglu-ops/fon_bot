import os
import requests
import json
from dotenv import load_dotenv

load_dotenv("/Users/alimacpc/fon/.env")
api_key = os.environ.get("ANTHROPIC_API_KEY")

headers = {
    "x-api-key": api_key,
    "anthropic-version": "2023-06-01",
    "content-type": "application/json"
}

data = {
    "model": "claude-3-5-sonnet-20241022",
    "max_tokens": 1024,
    "messages": [
        {"role": "user", "content": "Hello, world"}
    ]
}

response = requests.post("https://api.anthropic.com/v1/messages", headers=headers, json=data)

print(f"Status Code: {response.status_code}")
print(f"Response: {json.dumps(response.json(), indent=2)}")

