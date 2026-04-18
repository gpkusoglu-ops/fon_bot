import time
from tefas_util import fetch_tefas_returns_crawler

# test with 20 known funds
funds = ["MAC", "NNF", "TCD", "HKH", "IIH", "GMR", "YHZ", "NRC", "DVT", "IOG", 
         "AFA", "TCA", "RBH", "IPV", "KRC", "ZPE", "YAS", "YAY", "ST1", "ZSG"]

t0 = time.time()
print("Starting fetch...")
df = fetch_tefas_returns_crawler(funds)
t1 = time.time()
print(f"Fetch completed in {t1 - t0:.2f} seconds!")
if not df.empty:
    print(df.head())
