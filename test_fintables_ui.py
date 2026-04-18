import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager
import os

options = ChromeOptions()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1920,1080")
options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

try:
    print("Direct Fintables api test...")
    driver.get("https://fintables.com/fonlar/getiri")
    time.sleep(6)
    script_to_run = """
    return Array.from(document.querySelectorAll('script')).map(s => s.src).filter(s => s.includes('_next/data'));
    """
    data = driver.execute_script(script_to_run)
    print("API endpoints:", data)
except Exception as e:
    print("Error:", e)
finally:
    driver.quit()
