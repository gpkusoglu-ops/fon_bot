from tefas import Crawler
c = Crawler()
df = c.fetch(start="2024-01-02", end="2024-01-02")
print(df.columns)
