from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager
import time

options = ChromeOptions()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--no-sandbox")
service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

driver.get("https://fintables.com/fonlar/PHE/akis")
time.sleep(5)

raw_cards = driver.execute_script("""
    return Array.from(document.querySelectorAll('a'))
        .filter(a => (a.href || '').includes('borsa-haber-akisi'))
        .map(a => {
            function getText(node) {
                if (node.nodeType === Node.TEXT_NODE) return node.textContent;
                if (node.nodeType === Node.ELEMENT_NODE) {
                    return Array.from(node.childNodes).map(getText).join(' ');
                }
                return '';
            }
            let text1 = a.innerText;
            let text2 = getText(a).replace(/\s+/g, ' ').trim();
            return {
                text1: text1,
                text2: text2
            };
        });
""")

for i, c in enumerate(raw_cards[:3]):
    print(f"Card {i} innerText: {c['text1'][:100]}")
    print(f"Card {i} getText  : {c['text2'][:100]}")
    print("---")

driver.quit()
