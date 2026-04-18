import time
import os
import requests
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager
from datetime import datetime, timedelta

load_dotenv("/Users/alimacpc/fon/.env")
email = os.environ.get("FINTABLES_EMAIL")
password = os.environ.get("FINTABLES_PASSWORD")

options = ChromeOptions()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1920,1080")
options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

try:
    print("Logging in...")
    driver.get("https://fintables.com/auth/login")
    time.sleep(3)
    driver.find_element(By.CSS_SELECTOR, "input[name='email'], input[type='email']").send_keys(email)
    driver.find_element(By.CSS_SELECTOR, "input[name='password'], input[type='password']").send_keys(password)
    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
    time.sleep(5)
    
    cookies = driver.get_cookies()
    session = requests.Session()
    for cookie in cookies:
        session.cookies.set(cookie['name'], cookie['value'], domain=cookie['domain'])
        
    print("Test direct JSON API fetch...")
    end_date = datetime.now()
    start_date = end_date - timedelta(days=14)
    start_str = start_date.strftime("%Y-%m-%d")
    end_str = end_date.strftime("%Y-%m-%d")
    
    # Try different param structures for custom dates
    urls_to_try = [
        f"https://api.fintables.com/funds/yield/?fund_type=mutual&start_date={start_str}&end_date={end_str}",
        f"https://api.fintables.com/funds/yield/?fund_type=mutual&start={start_str}&end={end_str}",
        f"https://api.fintables.com/funds/yield/?fund_type=mutual&filter=[%7B%22type%22%3A%22tefas%22%2C%22value%22%3A%221%22%7D]"
    ]
    
    for url in urls_to_try:
        print(f"\nGET {url}")
        res = session.get(url)
        print("Status:", res.status_code)
        if res.status_code == 200:
            data = res.json()
            if data:
                first = data[0] if isinstance(data, list) else data.get("data", [None])[0]
                print(f"First item keys: {list(first.keys()) if hasattr(first, 'keys') else 'Array'}")
                print({k:v for k,v in first.items() if 'getiri' in str(k).lower() or 'hafta' in str(k).lower() or 'ay' in str(k).lower() or 'custom' in str(k).lower() or 'return' in str(k).lower() or 'range' in str(k).lower() or 'selected' in str(k).lower()})

finally:
    driver.quit()
