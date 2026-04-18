import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import pandas as pd

def test():
    options = webdriver.ChromeOptions()
    # options.add_argument('--headless')
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    driver.get("https://fintables.com/fonlar/getiri")
    time.sleep(5)
    print("Page loaded.")
    
    # Dump HTML to examine how the date picker works
    with open("fintables_date_debug.html", "w") as f:
        f.write(driver.page_source)
    print("HTML saved to fintables_date_debug.html")
    driver.quit()

if __name__ == "__main__":
    test()
