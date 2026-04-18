import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup

options = ChromeOptions()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--no-sandbox")
service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

driver.get("https://www.ykyatirim.com.tr/hizmetler/arastirma")
time.sleep(5)

html = driver.page_source
soup = BeautifulSoup(html, 'html.parser')

for a in soup.find_all('a', href=True):
    href = a['href']
    if 'bulten' in href.lower() or 'rapor' in href.lower() or 'pdf' in href.lower():
        print(href, a.text.strip())

driver.quit()
