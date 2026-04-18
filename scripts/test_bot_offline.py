import asyncio
import logging

from varant_scraper import fetch_fintables_warrants
from varant_bot import process_warrants

logging.basicConfig(level=logging.INFO)

async def test_offline():
    print("--- BAŞLIYOR: OFFLINE VARANT TESTİ ---")
    
    import requests
    
    def mocked_post(url, json=None, **kwargs):
        print(f"\n[INTERCEPTED TELEGRAM POST TO {url}]")
        if json and 'text' in json:
            print("\n" + "="*80)
            print(json['text'])
            print("="*80 + "\n")
        class MockResponse:
            def json(self): return {}
        return MockResponse()
        
    requests.post = mocked_post
    
    # 1. Excel'den son varantları al
    df_all = await fetch_fintables_warrants()
    
    if df_all is not None:
        # 2. Varantları İşle (Yfinance entegrasyonu, matematik filtreleri vb.)
        await process_warrants(df_all, context=None, status_msg=None)
    else:
        print("Excel verisi çekilemedi!")
        
    print("--- BİTTİ ---")

if __name__ == "__main__":
    asyncio.run(test_offline())
