import os
import time
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

load_dotenv("/Users/alimacpc/fon/.env")
email = os.environ.get("FINTABLES_EMAIL")
password = os.environ.get("FINTABLES_PASSWORD")

options = Options()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1920,1080")
options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
service = Service(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

try:
    print("Logging into Fintables...")
    driver.get("https://fintables.com/giris")
    time.sleep(4)
    email_field = driver.find_element(By.CSS_SELECTOR, "input[type='email'], input[name='email']")
    email_field.send_keys(email)
    pass_field = driver.find_element(By.CSS_SELECTOR, "input[type='password'], input[name='password']")
    pass_field.send_keys(password)
    submit = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
    submit.click()
    
    time.sleep(5)
    print("Login current url:", driver.current_url)
    
    print("Checking Yield table...")
    driver.get("https://fintables.com/fonlar/getiri")
    time.sleep(5)
    
    headers = driver.execute_script("return Array.from(document.querySelectorAll('th')).map(th => th.innerText.trim());")
    print("Mevcut Kolonlar:", headers)
    
    try:
        data_script = """
        return Array.from(document.querySelectorAll('script')).map(s => s.src).filter(s => s.includes('_next/data'));
        """
        print("API Endpoints:", driver.execute_script(data_script))
    except Exception as e:
        pass
finally:
    driver.quit()
