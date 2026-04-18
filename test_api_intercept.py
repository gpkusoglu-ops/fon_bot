import time
import os
import json
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

load_dotenv("/Users/alimacpc/fon/.env")
email = os.environ.get("FINTABLES_EMAIL")
password = os.environ.get("FINTABLES_PASSWORD")

options = ChromeOptions()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1920,1080")
options.set_capability("goog:loggingPrefs", {"performance": "ALL", "browser": "ALL"})
options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

try:
    print("Logging in...")
    driver.get("https://fintables.com/auth/login")
    time.sleep(5)
    driver.find_element(By.CSS_SELECTOR, "input[name='email'], input[type='email']").send_keys(email)
    driver.find_element(By.CSS_SELECTOR, "input[name='password'], input[type='password']").send_keys(password)
    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
    time.sleep(5)
    
    driver.get("https://fintables.com/fonlar/getiri")
    time.sleep(5)
    
    # Click Tarihsel Getiri
    print("Clicking Tarihsel Getiri...")
    script_click = """
    let els = Array.from(document.querySelectorAll('*'));
    let target = els.find(e => (e.innerText || e.textContent).trim() === 'Tarihsel Getiri' && (e.tagName === 'BUTTON' || e.tagName === 'DIV'));
    if(target) { target.click(); return "Clicked Tarihsel Getiri"; }
    return "Not found";
    """
    driver.execute_script(script_click)
    time.sleep(4)
    
    # Get all logs
    print("Dumping performance logs...")
    logs = driver.get_log("performance")
    api_hits = []
    
    for entry in logs:
        try:
            msg = json.loads(entry["message"])["message"]
            if "Network.requestWillBeSent" in msg["method"]:
                url = msg["params"]["request"]["url"]
                if "api" in url or "json" in url or "data" in url:
                    api_hits.append(url)
        except Exception:
            pass
            
    api_hits = list(set([h for h in api_hits if "api.fintables.com" in h or ".json" in h]))
    for u in api_hits:
        print("API URL:", u)

finally:
    driver.quit()
