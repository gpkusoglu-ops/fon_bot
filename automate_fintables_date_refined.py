import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from datetime import datetime, timedelta

def select_custom_date_refined():
    options = webdriver.ChromeOptions()
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    try:
        driver.get("https://fintables.com/fonlar/getiri")
        time.sleep(10)
        
        # 1. Accept cookies (aggressive)
        try:
            cookie_btns = driver.find_elements(By.XPATH, "//button[contains(text(), 'Kabul Et')]")
            for btn in cookie_btns:
                if btn.is_displayed():
                    btn.click()
                    print(f"Çerez butonu tıklandı: {btn.text}")
                    time.sleep(2)
        except:
            pass
            
        # 2. Click "Tarih Seç"
        try:
            date_dropdown = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//*[contains(text(), 'Tarih Seç')]"))
            )
            date_dropdown.click()
            print("'Tarih Seç' tıklandı.")
            time.sleep(3)
            
            # Look for "Özel"
            ozel_option = WebDriverWait(driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//*[contains(text(), 'Özel')]"))
            )
            ozel_option.click()
            print("'Özel' seçeneği tıklandı.")
            time.sleep(5) # Give it more time to render inputs
            
            # Print page text to see if date keywords appear
            page_text = driver.find_element(By.TAG_NAME, "body").text
            if "Başlangıç" in page_text or "Bitiş" in page_text:
                print("Tarih etiketleri sayfada bulundu!")
            else:
                print("Tarih etiketleri henüz bulunamadı.")
                
            # Find ALL inputs again
            inputs = driver.find_elements(By.TAG_NAME, "input")
            print(f"Toplam input sayısı: {len(inputs)}")
            for inp in inputs:
                try:
                    placeholder = inp.get_attribute("placeholder")
                    type_attr = inp.get_attribute("type")
                    name = inp.get_attribute("name")
                    print(f"Input: name='{name}', placeholder='{placeholder}', type='{type_attr}', value='{inp.get_attribute('value')}'")
                except:
                    pass
                    
            driver.save_screenshot("fintables_custom_date_refined.png")
            
        except Exception as e:
            print(f"Hata: {e}")
            driver.save_screenshot("fintables_refined_error.png")
            
    finally:
        time.sleep(5)
        driver.quit()

if __name__ == "__main__":
    select_custom_date_refined()
