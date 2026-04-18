import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from datetime import datetime, timedelta

def select_custom_date():
    options = webdriver.ChromeOptions()
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    try:
        driver.get("https://fintables.com/fonlar/getiri")
        time.sleep(5)
        
        # 1. Accept cookies
        try:
            cookie_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Tümünü Kabul Et')]")
            cookie_btn.click()
            print("Çerezler kabul edildi.")
            time.sleep(1)
        except:
            pass
            
        # 2. Click "Tarih Seç"
        try:
            date_dropdown = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//*[contains(text(), 'Tarih Seç')]"))
            )
            date_dropdown.click()
            print("'Tarih Seç' tıklandı.")
            time.sleep(2)
            
            # Look for "Özel" in the dropdown
            ozel_option = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//*[contains(text(), 'Özel')]"))
            )
            ozel_option.click()
            print("'Özel' seçeneği tıklandı.")
            time.sleep(2)
            
            # Now find the date inputs that appeared
            inputs = driver.find_elements(By.TAG_NAME, "input")
            print(f"Toplam input sayısı: {len(inputs)}")
            for inp in inputs:
                placeholder = inp.get_attribute("placeholder")
                type_attr = inp.get_attribute("type")
                if placeholder or type_attr == "date":
                    print(f"Input: placeholder='{placeholder}', type='{type_attr}', value='{inp.get_attribute('value')}'")
                    
            driver.save_screenshot("fintables_custom_date_inputs.png")
            print("Özel tarih inputları ekran görüntüsü kaydedildi.")
            
        except Exception as e:
            print(f"Hata: {e}")
            driver.save_screenshot("fintables_custom_date_error.png")
            
    finally:
        time.sleep(5)
        driver.quit()

if __name__ == "__main__":
    select_custom_date()
