import pandas as pd
import yfinance as yf

# For a call warrant (Alım):
# Etkin Kaldıraç (Effective Gearing) = (Delta * Spot Price) / (Warrant Price * Çarpan)
# Where Delta varies. For a quick approximation, delta for ATM is ~0.5. ITM approaches 1.0.
# We can just fetch the spot price. Since Warrant Price (Son Fiyat) is missing from Fintables, 
# how do we calculate the return? 
# The user wants "en çok veren". Etkin Kaldıracı hesaplamak için Varantın Fiyatına ihtiyacımız var!
# Aslında Fintables'ın kendi sayfasında varant detaylarında canlı veriler var, 
# ama tüm tablo için çekemiyoruz.

# Let's check if the Fintables HTML is giving us Son Fiyat natively
import requests
from bs4 import BeautifulSoup
res = requests.get("https://fintables.com/varantlar")
soup = BeautifulSoup(res.text, "html.parser")
# Check if there's any JSON island with the data.
for s in soup.find_all("script"):
    if "Son Fiyat" in s.text or "price" in s.text.lower():
        print("Found potentially relevant script tag:", s.text[:200])
