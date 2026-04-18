import yfinance as yf

# Warrants are listed on Borsa Istanbul (e.g. EIIKA.IS)
# Let's see if Yahoo Finance returns prices for these specific warrants!
ticker = yf.Ticker("EIIKA.IS")
info = ticker.history(period="1d")
print("EIIKA.IS History:")
print(info)

ticker2 = yf.Ticker("FRIMQ.IS")
info2 = ticker2.history(period="1d")
print("\nFRIMQ.IS History:")
print(info2)
