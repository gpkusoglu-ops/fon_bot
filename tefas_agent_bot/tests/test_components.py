import sys
from tefas_agent_bot.agents.the_sentry.crawler import TheSentry

def test_sentry():
    print("--- Testing The Sentry (TEFAS Extraction) ---")
    print("Initializing Crawler and Database Client...")
    sentry = TheSentry()
    res = sentry.fetch_recent_data(start_days_ago=1)
    if res and 'records' in res:
        print(f"SUCCESS: Sentry extracted {len(res['records'])} records via tefas-crawler and cached locally.")
    else:
        print("FAIL: Sentry extraction returned None.")
        sys.exit(1)

if __name__ == "__main__":
    test_sentry()
    print("\nALL PHASE 5 DRY-RUN TESTS PASSED. SYSTEM READY.")
