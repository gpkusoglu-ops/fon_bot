import time
import os
import glob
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

download_dir = "/Users/alimacpc/fon"

options = ChromeOptions()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1920,1080")
options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

# Set download directory
prefs = {"download.default_directory": download_dir, 
         "download.prompt_for_download": False, 
         "directory_upgrade": True,
         "plugins.always_open_pdf_externally": True}
options.add_experimental_option("prefs", prefs)

service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

try:
    print("Navigating to login page...")
    driver.get("https://fintables.com/auth/login")
    time.sleep(4)
    email_input = driver.find_element(By.CSS_SELECTOR, "input[name='email'], input[type='email']")
    pass_input = driver.find_element(By.CSS_SELECTOR, "input[name='password'], input[type='password']")
    email_input.send_keys(email)
    pass_input.send_keys(password)
    submit = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
    submit.click()
    print("Clicked submit...")
    time.sleep(5)
    
    print("Going to fonlar/getiri...")
    driver.get("https://fintables.com/fonlar/getiri")
    time.sleep(5)
    
    # Try finding the Excel export button
    # It might be an a tag or button with text Excel, or an icon
    try:
        excel_btns = driver.execute_script("""
            return Array.from(document.querySelectorAll('button, a')).filter(el => {
                let text = (el.innerText || el.title || '').toLowerCase();
                let svg = el.querySelector('svg');
                return text.includes('excel');
            });
        """)
        
        script = """
            let btns = Array.from(document.querySelectorAll('button, a, div[role="button"]')).filter(el => (el.innerText || el.title || el.outerHTML).toLowerCase().includes('excel'));
            if(btns.length > 0) {
                btns[0].click();
                return "Clicked " + btns[0].tagName;
            }
            return "Excel button not found";
        """
        res = driver.execute_script(script)
        print("Export execute script:", res)
        
        # wait for download
        time.sleep(10)
        
        # list downloaded files
        list_of_files = glob.glob(os.path.join(download_dir, "fintables_mutual_yield*.xlsx"))
        print("Found matching excel files:", list_of_files)
    except Exception as e:
        print("Exception finding excel button:", e)
    
finally:
    driver.quit()
