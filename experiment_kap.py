
import requests
import json
import datetime

# Endpoint often used by their frontend for "Recent Disclosures"
# Try: https://www.kap.org.tr/tr/api/disclosures
# Or: https://www.kap.org.tr/tr/api/memberDisclosureQuery

def test_kap_api():
    url = "https://www.kap.org.tr/tr/api/disclosures"
    
    # Headers to mimic a browser
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.kap.org.tr/tr/bildirim-sorgu",
    }
    
    try:
        print(f"Fetching from {url}...")
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        print(f"Success! Retrieved {len(data)} items.")
        
        # Save sample to file for inspection
        with open("kap_sample.json", "w", encoding="utf-8") as f:
            json.dump(data[:5], f, indent=2, ensure_ascii=False)
            
        print("Saved first 5 items to kap_sample.json")
        
        # Print first item structure
        if data:
            print("--- First Item ---")
            print(json.dumps(data[0], indent=2, ensure_ascii=False))
            
    except Exception as e:
        print(f"Error fetching KAP data: {e}")
        # Try finding today's disclosures via query if the general one fails
        # query_url = "https://www.kap.org.tr/tr/api/memberDisclosureQuery"
        # payload = { ... }

if __name__ == "__main__":
    test_kap_api()
