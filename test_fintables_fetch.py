import requests

def test_api():
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)',
        'Accept': 'application/json, text/plain, */*'
    }
    
    # Try fetching date-specific data
    print("Testing API endpoints...")
    
    # Let's try to query the NextJS backend if any
    try:
        url = "https://fintables.com/_next/data/"
        # We need the build ID, but let's see if there's a generic API route
        api_url = "https://fintables.com/api/fund/yield"
        r = requests.get(api_url, headers=headers)
        print(f"Status: {r.status_code}")
        print(r.text[:200])
    except Exception as e:
        print(e)

if __name__ == "__main__":
    test_api()
