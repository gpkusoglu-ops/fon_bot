import pandas as pd
from tefas import Crawler
import datetime
yesterday = (datetime.datetime.now() - datetime.timedelta(days=2)).strftime("%Y-%m-%d")
crawler = Crawler()
res = crawler.fetch(start=yesterday, end=yesterday, name="AES")
print(res[['code', 'date', 'price', 'number_of_shares', 'market_cap']])
