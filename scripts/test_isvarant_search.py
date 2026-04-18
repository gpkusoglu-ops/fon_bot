import requests
from bs4 import BeautifulSoup

url = "https://www.isvarant.com/piyasa-analiz/varant-arama"

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

print("Testing direct varant-arama HTML fetch...")
try:
    res = requests.get(url, headers=headers, timeout=15)
    print("Status:", res.status_code)
    
    soup = BeautifulSoup(res.text, "html.parser")
    rows = soup.select("table tbody tr")
    print(f"Found {len(rows)} rows in HTML!")
    
    if rows:
        cells = rows[0].find_all("td")
        for i, c in enumerate(cells):
            print(f"[{i}]: {c.text.strip()}")
            
except Exception as e:
    print("Err:", e)
