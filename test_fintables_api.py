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
options.set_capability("goog:loggingPrefs", {"performance": "ALL"})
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
    
    driver.execute_cdp_cmd('Network.enable', {})
    
    # Enable XHR logging in JS
    driver.execute_script("""
    window.logXHR = [];
    const open = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function() {
        this.addEventListener('load', function() {
            window.logXHR.push({url: this.responseURL, status: this.status});
        });
        open.apply(this, arguments);
    };
    
    // intercept fetch
    const origFetch = window.fetch;
    window.fetch = async (...args) => {
        const response = await origFetch(...args);
        window.logXHR.push({url: response.url, status: response.status});
        return response;
    };
    """)
    
    print("Going to fonlar/getiri...")
    driver.get("https://fintables.com/fonlar/getiri")
    time.sleep(5)
    
    # Look for the date inputs
    res = driver.execute_script("""
    let inputs = Array.from(document.querySelectorAll('input'));
    return inputs.map(i => i.placeholder || i.name || i.id);
    """)
    print("Inputs on page:", res)
    
    xhrs = driver.execute_script("return window.logXHR;")
    print("Network requests captured via JS:")
    for x in xhrs:
        print(" ->", x)
            
finally:
    driver.quit()
