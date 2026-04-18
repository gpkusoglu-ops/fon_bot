import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

def extract_filter_html():
    options = webdriver.ChromeOptions()
    options.add_argument('--headless')
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    try:
        print("Fintables Getiri sayfasına gidiliyor...")
        driver.get("https://fintables.com/fonlar/getiri")
        time.sleep(5)
        
        # Click "Tüm Filtreler"
        try:
            filter_btn = driver.find_element(By.XPATH, "//*[contains(text(), 'Tüm Filtreler')]")
            filter_btn.click()
            print("Tüm Filtreler tıklandı.")
            time.sleep(3)
            
            with open("fintables_filter_panel.html", "w") as f:
                f.write(driver.page_source)
            print("Filter panel HTML saved.")
        except Exception as e:
            print(f"Hata: {e}")
            
    finally:
        driver.quit()

if __name__ == "__main__":
    extract_filter_html()
