import asyncio
from playwright.async_api import async_playwright

async def run():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        print("Visiting varant-arama...")
        # Varant arama is a simpler page that might load data without complex RSC
        await page.goto("https://www.isvarant.com/piyasa-analiz/varant-arama", timeout=60000)
        await asyncio.sleep(5)
        
        # Look for e.g. EIIKA
        html = await page.content()
        if "EIIKA" in html:
            print("EIIKA found in HTML!")
            
            # extract some rows
            text_lines = await page.evaluate("""() => {
                const rows = Array.from(document.querySelectorAll('table tbody tr')).slice(0, 5);
                return rows.map(r => r.innerText);
            }""")
            for l in text_lines:
                print(l)
        else:
            print("EIIKA not found on varant-arama page.")
            
        await browser.close()

asyncio.run(run())
