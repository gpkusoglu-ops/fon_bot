from tefas import Crawler
import datetime
# Get data for yesterday
yesterday = (datetime.datetime.now() - datetime.timedelta(days=2)).strftime("%Y-%m-%d")
try:
    crawler = Crawler()
    res = crawler.fetch(start=yesterday, end=yesterday, name="AES", columns=["code", "portfolio_size"])
    if not res.empty:
        print("Portfolio Size Col found in tefas API directly:")
        print(res.columns)
    else:
        res2 = crawler.fetch(start=yesterday, end=yesterday, name="AES")
        print("All Columns in tefas API:")
        print(res2.columns.tolist())
except Exception as e:
    print(f"Error: {e}")
