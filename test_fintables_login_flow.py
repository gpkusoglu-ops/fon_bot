import time
import os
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
options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

try:
    print("Navigating to login page...")
    driver.get("https://fintables.com/auth/login")
    time.sleep(5)
    
    # Try finding inputs
    email_input = driver.find_element(By.CSS_SELECTOR, "input[name='email'], input[type='email']")
    pass_input = driver.find_element(By.CSS_SELECTOR, "input[name='password'], input[type='password']")
    
    email_input.send_keys(email)
    pass_input.send_keys(password)
    
    submit = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
    submit.click()
    print("Clicked submit...")
    
    # Wait for login
    time.sleep(5)
    print("Post-login URL:", driver.current_url)
    
    print("Going to fonlar/getiri...")
    driver.get("https://fintables.com/fonlar/getiri")
    time.sleep(6)
    
    # Retrieve columns
    headers = driver.execute_script("return Array.from(document.querySelectorAll('th')).map(th => th.innerText.trim());")
    print("Getiri Kolonları:", headers)
    
finally:
    driver.quit()
