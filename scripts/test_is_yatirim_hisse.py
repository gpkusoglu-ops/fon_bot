import requests
from bs4 import BeautifulSoup

# Check if IsYatirim has a standard page for the warrant
url = "https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/default.aspx?hisse=EIIKA"
try:
    res = requests.get(url, timeout=10)
    print("Status:", res.status_code)
    
    # IsYatirim puts the last price in a specific span
    soup = BeautifulSoup(res.text, "html.parser")
    price_span = soup.select_one("span.text-2xl")
    if price_span:
        print("Price found:", price_span.text.strip())
    else:
        # let's dump a bit of the text containing EIIKA
        print("Looking for EIIKA in text...")
        import re
        matches = re.findall(r'.{0,30}EIIKA.{0,30}', res.text)
        print("Matches:", set(matches[:5]))
except Exception as e:
    print("Err:", e)
