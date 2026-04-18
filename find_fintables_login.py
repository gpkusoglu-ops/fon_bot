import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

def find_login_form():
    options = webdriver.ChromeOptions()
    options.add_argument('--headless')
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    try:
        print("Fintables giriş sayfasına gidiliyor...")
        driver.get("https://fintables.com/hesap/giris")
        time.sleep(5)
        
        driver.save_screenshot("fintables_login_page.png")
        
        inputs = driver.find_elements(By.TAG_NAME, "input")
        print("--- INPUTS ---")
        for inp in inputs:
            print(f"Name='{inp.get_attribute('name')}', Type='{inp.get_attribute('type')}', Placeholder='{inp.get_attribute('placeholder')}'")
            
        btns = driver.find_elements(By.TAG_NAME, "button")
        print("\n--- BUTTONS ---")
        for btn in btns:
            print(f"Text='{btn.text.strip()}'")
            
    finally:
        driver.quit()

if __name__ == "__main__":
    find_login_form()
