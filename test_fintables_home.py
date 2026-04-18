import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager

options = ChromeOptions()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--window-size=1920,1080")
options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

service = ChromeService(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

try:
    print("Navigating to homepage...")
    driver.get("https://fintables.com/")
    time.sleep(5)
    
    # Try logging out links containing 'giri' or 'Giriş' or 'login'
    links = driver.execute_script("""
    return Array.from(document.querySelectorAll('a, button')).filter(el => {
        let text = (el.innerText || '').toLowerCase();
        let href = (el.href || '').toLowerCase();
        return text.includes('giri') || text.includes('login') || href.includes('login') || href.includes('gir');
    }).map(el => ({ tag: el.tagName, text: el.innerText, href: el.href || null }));
    """)
    print("Login elements found:", links)
finally:
    driver.quit()
