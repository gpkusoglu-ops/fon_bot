import time
import os
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager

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
    time.sleep(4)
    driver.find_element(By.CSS_SELECTOR, "input[name='email'], input[type='email']").send_keys(email)
    driver.find_element(By.CSS_SELECTOR, "input[name='password'], input[type='password']").send_keys(password)
    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
    time.sleep(5)
    
    driver.get("https://fintables.com/fonlar/getiri")
    time.sleep(5)
    
    # Printe all buttons to see which one is Tarihsel Getiri
    script = """
    let els = Array.from(document.querySelectorAll('button, div[role="button"], div[role="tab"]'));
    return els.map(e => (e.innerText || e.textContent).trim()).filter(t => t.toLowerCase().includes('tarih'));
    """
    print("Tarih labels:", driver.execute_script(script))
    
    # Click Tarihsel Getiri
    script_click = """
    let els = Array.from(document.querySelectorAll('*'));
    let target = els.find(e => (e.innerText || e.textContent).trim() === 'Tarihsel Getiri');
    if(target) { target.click(); return "Clicked Tarihsel Getiri"; }
    return "Not found";
    """
    print(driver.execute_script(script_click))
    time.sleep(3)
    
    # Read inputs again
    res = driver.execute_script("""
    let inputs = Array.from(document.querySelectorAll('input'));
    return inputs.map(i => i.placeholder || i.name || i.id);
    """)
    print("Inputs after clicking:", res)
    
    print("Saving screenshot...")
    driver.save_screenshot("fintables_tarihsel_getiri.png")
    
finally:
    driver.quit()
