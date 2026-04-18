import time
import logging
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import json

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

def get_driver(headless=True):
    """Initializes and returns a Chrome driver."""
    options = ChromeOptions()
    if headless:
        options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    options.add_argument("--log-level=3")
    
    service = ChromeService(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver

def scrape_table_data(driver, url, table_type="yield"):
    """
    Scrapes the table data from the given Fintables URL using JS to handle virtualization.
    """
    log.info(f"Opening {url}...")
    driver.get(url)
    time.sleep(5) # Wait for load

    # Handle cookie banner if present
    try:
        cookie_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Kabul Et')]")
        cookie_btn.click()
        time.sleep(1)
    except:
        pass

    # JS script to extract data while scrolling
    js_script = """
    return (async () => {
        const tableType = arguments[0];
        const allData = new Map();
        const scrollable = document.querySelector('.native-scrollable.overflow-y-auto') || window;
        
        const extract = () => {
            const headers = Array.from(document.querySelectorAll('th')).map(th => th.innerText.trim());
            const findIdx = (text) => headers.findIndex(h => h.includes(text));
            
            const idxCode = findIdx('Fon'); 
            
            if (idxCode === -1) return;

            let cols = {};
            if (table_type === 'yield') {
                cols = {
                    '1_hafta': findIdx('1 Hafta'),
                    '1_ay': findIdx('1 Ay'),
                    '3_ay': findIdx('3 Ay'),
                    '6_ay': findIdx('6 Ay'),
                    '1_yil': findIdx('1 Yıl'),
                    'yilbasi': findIdx('Yılbaşı'),
                    'semsiye': findIdx('Şemsiye')
                };
            } else if (table_type === 'size') {
                cols = {
                    'portfoy_buyuklugu': findIdx('Portföy Büyüklüğü') !== -1 ? findIdx('Portföy Büyüklüğü') : findIdx('Portföy'),
                    'yatirimci_sayisi': findIdx('Yatırımcı'),
                    'pazar_payi': findIdx('Pazar Payı') !== -1 ? findIdx('Pazar Payı') : findIdx('Portföy (%)')
                };
            } else if (table_type === 'cashflow') {
                cols = {
                    'net_giris': findIdx('Net Giriş'),
                    'fon_toplam': findIdx('Fon Toplam'), 
                    'yatirimci_degisim': findIdx('Yatırımcı Sayısı (%)')
                };
            }

            const rows = Array.from(document.querySelectorAll('tr')).slice(1);
            rows.forEach(row => {
                const cells = Array.from(row.querySelectorAll('td'));
                if (cells.length < 2) return;
                
                const fundCell = cells[idxCode];
                if (!fundCell) return;
                
                const fundCode = fundCell.querySelector('strong')?.innerText || fundCell.innerText.trim().split('\\n')[0];
                if (!fundCode || fundCode.length > 8) return;

                const fundLink = fundCell.querySelector('a');
                const fundName = fundLink ? (fundLink.getAttribute('title') || '').replace(' Fon Analiz', '') : '';
                
                const getVal = (idx) => {
                    if (idx === -1 || !cells[idx]) return null;
                    return cells[idx].innerText.trim();
                };

                const item = { 'Kod': fundCode, 'fon_adi': fundName };
                for (const [key, idx] of Object.entries(cols)) {
                    if (idx !== -1) item[key] = getVal(idx);
                }
                allData.set(fundCode, item);
            });
        };

        const steps = 60; 
        for (let i = 0; i < steps; i++) {
            extract();
            if (scrollable === window) { window.scrollBy(0, 1000); }
            else { scrollable.scrollTop += 1000; }
            await new Promise(r => setTimeout(r, 400));
        }
        extract(); 
        return Array.from(allData.values());
    })(arguments[0]);
    """.replace('table_type', f"'{table_type}'") # Ensure table_type is passed correctly
    
    try:
        data = driver.execute_script(js_script)
        log.info(f"Extracted {len(data)} rows for {table_type}.")
        return pd.DataFrame(data)
    except Exception as e:
        log.error(f"JS Extraction failed for {table_type}: {e}")
        return pd.DataFrame()

def process_yield_df(df):
    if df.empty: return df
    numeric_cols = ["1_hafta", "1_ay", "3_ay", "6_ay", "1_yil", "yilbasi"]
    for col in numeric_cols:
        if col in df.columns:
            # Clean: 5,25% -> 0.0525
            val = df[col].astype(str).str.replace("%", "").str.replace(".", "").str.replace(",", ".").str.extract(r"([\d\.\-]+)")[0]
            df[col] = pd.to_numeric(val, errors="coerce") / 100.0
    if 'semsiye' in df.columns: df = df.rename(columns={'semsiye': 'Şemsiye'})
    return df

def process_size_df(df):
    if df.empty: return df
    rename_map = {"portfoy_buyuklugu": "Portföy Büyüklüğü", "yatirimci_sayisi": "Yatırımcı Sayısı", "pazar_payi": "Portföy (%)"}
    df = df.rename(columns=rename_map)
    for col in ["Portföy Büyüklüğü", "Yatırımcı Sayısı", "Portföy (%)"]:
        if col in df.columns:
            val = df[col].astype(str).str.replace("%", "").str.replace(".", "").str.replace(",", ".").str.extract(r"([\d\.\-]+)")[0]
            df[col] = pd.to_numeric(val, errors="coerce")
            if "%" in col or col == "Portföy (%)":
                df[col] = df[col] / 100.0
    return df

def process_cashflow_df(df):
    if df.empty: return df
    # Harmonized with run_fintables.py
    rename_map = {"net_giris": "Net Giriş / Çıkış", "fon_toplam": "Fon Toplam Değeri", "yatirimci_degisim": "Yatırımcı Sayısı (%)"}
    df = df.rename(columns=rename_map)
    for col in ["Net Giriş / Çıkış", "Fon Toplam Değeri", "Yatırımcı Sayısı (%)"]:
        if col in df.columns:
            val = df[col].astype(str).str.replace("%", "").str.replace(".", "").str.replace(",", ".").str.extract(r"([\d\.\-]+)")[0]
            df[col] = pd.to_numeric(val, errors="coerce")
            if "%" in col or col == "Yatırımcı Sayısı (%)":
                df[col] = df[col] / 100.0
    return df

def fetch_fintables_data():
    """Main function to fetch all required data."""
    print("PROGRESS:20:Fintables tarayıcı başlatılıyor (Ücretsiz Mod)...", flush=True)
    driver = get_driver(headless=True)
    results = {}
    try:
        # 1. Yield
        log.info("Fetching Yield data...")
        print("PROGRESS:25:Getiri verileri çekiliyor...", flush=True)
        raw_yield = scrape_table_data(driver, "https://fintables.com/fonlar/getiri", "yield")
        results['yield'] = process_yield_df(raw_yield)
        
        # 2. Size
        log.info("Fetching Size/Growth data...")
        print("PROGRESS:40:Büyüklük verileri çekiliyor...", flush=True)
        raw_size = scrape_table_data(driver, "https://fintables.com/fonlar/buyukluk", "size")
        results['growth'] = process_size_df(raw_size)
        
        # 3. Cashflow
        log.info("Fetching Cashflow data...")
        print("PROGRESS:50:Nakit girişi verileri çekiliyor...", flush=True)
        raw_cashflow = scrape_table_data(driver, "https://fintables.com/fonlar/nakit-giris-cikisi", "cashflow")
        results['cashflow'] = process_cashflow_df(raw_cashflow)
        print("PROGRESS:55:Tüm veriler Fintables'tan başarıyla çekildi.", flush=True)
        
    finally:
        driver.quit()
    return results

if __name__ == "__main__":
    data = fetch_fintables_data()
    print("Yield Rows:", len(data.get('yield', pd.DataFrame())))
    if not data['yield'].empty:
        print(data['yield'].head())
