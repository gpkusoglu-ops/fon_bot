import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager

def list_elements():
    options = webdriver.ChromeOptions()
    options.add_argument('--headless')
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    
    try:
        driver.get("https://fintables.com/fonlar/getiri")
        time.sleep(5)
        
        buttons = driver.find_elements(By.TAG_NAME, "button")
        print("--- BUTTONS ---")
        for i, btn in enumerate(buttons):
            try:
                text = btn.text.strip()
                if text:
                    print(f"{i}: {text}")
            except:
                pass
                
        inputs = driver.find_elements(By.TAG_NAME, "input")
        print("\n--- INPUTS ---")
        for i, inp in enumerate(inputs):
            try:
                placeholder = inp.get_attribute("placeholder")
                val = inp.get_attribute("value")
                print(f"{i}: placeholder='{placeholder}', value='{val}'")
            except:
                pass
                
    finally:
        driver.quit()

if __name__ == "__main__":
    list_elements()
