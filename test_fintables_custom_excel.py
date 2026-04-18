import time
import os
import glob
from datetime import datetime, timedelta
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
download_dir = "/Users/alimacpc/fon/downloads_test"
os.makedirs(download_dir, exist_ok=True)

# Clear old
for f in glob.glob(os.path.join(download_dir, "*.xlsx")): os.remove(f)

options = ChromeOptions()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1920,1080")
options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
prefs = {"download.default_directory": download_dir, "download.prompt_for_download": False}
options.add_experimental_option("prefs", prefs)

service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

try:
    print("Logging in...")
    driver.get("https://fintables.com/auth/login")
    time.sleep(3)
    driver.find_element(By.CSS_SELECTOR, "input[name='email'], input[type='email']").send_keys(email)
    driver.find_element(By.CSS_SELECTOR, "input[name='password'], input[type='password']").send_keys(password)
    driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
    time.sleep(4)
    
    # 2 WEEKS
    driver.get("https://fintables.com/fonlar/getiri")
    time.sleep(5)
    
    # Click Tarihsel Getiri
    script_tarih_getiri = """
    let els = Array.from(document.querySelectorAll('*'));
    let target = els.find(e => (e.innerText || e.textContent).trim() === 'Tarihsel Getiri' && (e.tagName === 'BUTTON' || e.tagName === 'DIV'));
    if(target) target.click();
    """
    driver.execute_script(script_tarih_getiri)
    time.sleep(3)
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=14)
    start_str = start_date.strftime("%d.%m.%Y")
    end_str = end_date.strftime("%d.%m.%Y")
    
    print(f"Entering dates 2W: {start_str} to {end_str}")
    script_dates = f"""
    let inputs = Array.from(document.querySelectorAll('input'));
    let start_input = inputs.find(i => i.placeholder === 'Başlangıç');
    let end_input = inputs.find(i => i.placeholder === 'Bitiş');
    
    if(start_input && end_input) {{
        start_input.value = '{start_str}';
        start_input.dispatchEvent(new Event('input', {{ bubbles: true }}));
        start_input.dispatchEvent(new Event('change', {{ bubbles: true }}));
        
        end_input.value = '{end_str}';
        end_input.dispatchEvent(new Event('input', {{ bubbles: true }}));
        end_input.dispatchEvent(new Event('change', {{ bubbles: true }}));
        return "Dates set";
    }}
    return "Dates inputs not found";
    """
    print("JS Set:", driver.execute_script(script_dates))
    
    # Sometimes setting the value manually in React doesn't trigger state updates unless we simulate native typing
    # Or maybe there is an Apply / Sorgula button?
    script_sorgula = """
    let btns = Array.from(document.querySelectorAll('button'));
    let s = btns.find(b => b.innerText.includes('Uygula') || b.innerText.includes('Sorgu') || b.innerText.includes('Getir'));
    if(s) { s.click(); return "Clicked: " + s.innerText; }
    return "No apply button found";
    """
    print("Sorgula:", driver.execute_script(script_sorgula))
    time.sleep(5)
    
    script_export = """
    let btns = Array.from(document.querySelectorAll('button, a, div[role="button"]')).filter(el => (el.innerText || el.title || el.outerHTML).toLowerCase().includes('excel'));
    if(btns.length > 0) {
        btns[0].click();
        return "Clicked " + btns[0].tagName + " Excel";
    }
    return "Excel button not found";
    """
    print("Export 2W:", driver.execute_script(script_export))
    time.sleep(10)
    
    files = glob.glob(os.path.join(download_dir, "*.xlsx"))
    print("Downloaded file:", files)
    
    if files:
        import pandas as pd
        df = pd.read_excel(files[-1])
        print("COLUMNS 2W EXCEL:", df.columns.tolist())
        print(df.head(2))
        
finally:
    driver.quit()
