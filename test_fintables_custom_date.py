import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from datetime import datetime, timedelta

def test_custom_date():
    options = webdriver.ChromeOptions()
    # Not headless to avoid Cloudflare block and allow visual verification
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    try:
        print("Fintables'a gidiliyor...")
        driver.get("https://fintables.com/fonlar/getiri")
        
        print("Lütfen bekleyin (Cloudflare veya sayfa yüklenmesi)...")
        time.sleep(10)
        
        # Click "Tüm Filtreler"
        try:
            filter_btn = WebDriverWait(driver, 20).until(
                EC.element_to_be_clickable((By.XPATH, "//*[contains(text(), 'Tüm Filtreler')]"))
            )
            filter_btn.click()
            print("Filtre paneli açıldı.")
            time.sleep(3)
            
            # Look for date inputs
            # Often they use inputs with placeholder or specific classes
            date_inputs = driver.find_elements(By.XPATH, "//input[@type='date' or contains(@placeholder, 'Tarih') or contains(@class, 'datepicker')]")
            print(f"Bulunan tarih inputu sayısı: {len(date_inputs)}")
            
            if date_inputs:
                for i, inp in enumerate(date_inputs):
                    print(f"Input {i}: placeholder='{inp.get_attribute('placeholder')}', value='{inp.get_attribute('value')}'")
            else:
                # Try finding by text labels like "Başlangıç"
                start_label = driver.find_elements(By.XPATH, "//*[contains(text(), 'Başlangıç')]")
                print(f"Başlangıç etiketi bulundu mu: {len(start_label) > 0}")
                
            # Take a screenshot of the filter panel
            driver.save_screenshot("fintables_filter_debug.png")
            print("Filtre paneli ekran görüntüsü kaydedildi: fintables_filter_debug.png")
            
        except Exception as e:
            print(f"Filtre butonu bulunamadı veya panel açılmadı: {e}")
            driver.save_screenshot("fintables_error.png")
            
    finally:
        print("10 saniye bekleyip kapatıyorum...")
        time.sleep(10)
        driver.quit()

if __name__ == "__main__":
    test_custom_date()
