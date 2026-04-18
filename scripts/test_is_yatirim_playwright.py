import asyncio
from playwright.async_api import async_playwright
import re

async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        print("Visiting isyatirim detail page for EIIKA...")
        await page.goto("https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/default.aspx?hisse=EIIKA", timeout=60000)
        await asyncio.sleep(5)
        
        html = await page.content()
        # the price is usually in a div with id 'page-header' or 'hisse-fiyat' or simply a span next to the text
        price = await page.evaluate("""() => {
            // Is Yatirim specific selectors for stock price
            let el = document.querySelector('span.text-2xl');
            if(el) return el.innerText;
            el = document.querySelector('.value');
            if(el) return el.innerText;
            return null;
        }""")
        
        if price:
            print("Price found:", price)
        else:
            # Look for 0.00 type numbers in the page
            print("Price element not found. Dumping possible numbers...")
            # We can use regex on the raw text content to find patterns like "Son İşlem Fiyatı: 0.50"
            text = await page.evaluate("() => document.body.innerText")
            lines = text.split('\n')
            for i, line in enumerate(lines):
                if re.search(r'Fiyat|Değer|Son|EIIKA', line, re.IGNORECASE):
                    print(f"[{i}]: {line.strip()[:100]}")
            
        await browser.close()

asyncio.run(run())
