import math
import yfinance as yf

def norm_cdf(x):
    return (1.0 + math.erf(x / math.sqrt(2.0))) / 2.0

def black_scholes_call(S, X, T, r, sigma):
    # S = spot, X = strike, T = time to exp (years), r = risk free rate, sigma = IV
    if T <= 0: return max(0.0, S - X)
    d1 = (math.log(S / X) + (r + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    price = S * norm_cdf(d1) - X * math.exp(-r * T) * norm_cdf(d2)
    delta = norm_cdf(d1)
    return price, delta

# Test with a dummy but realistic BIST Warrant
# e.g. TUPRS is ~160 TL. Strike is 170. Expiry is 60 days (60/365).
S = 160.0
X = 170.0
T = 60.0 / 365.0
r = 0.45 # Turkish risk free rate approx 45%?
sigma = 0.40 # 40% IV

price, delta = black_scholes_call(S, X, T, r, sigma)
print(f"Theo Call Price: {price:.4f}")
print(f"Delta: {delta:.4f}")

# Effective Leverage (Etkin Kaldirac) = (S / (Price * Multiplier)) * Multiplier * Delta  
# Wait! Multiplier cancels out in the partial leverage formula when multiplied by Çarpan?
# Kısmi Kaldıraç = Dayanak_Fiyat / (Varant_Fiyatı_Çarpansız) = Dayanak_Fiyat / (Price)
# Etkin Kaldıraç = Kısmi Kaldıraç * Delta = (S / Price) * Delta
# Is that true?
# Warrant Market Price = Theo Call Price * Multiplier.
# Let's say Multiplier = 0.1
# Market Warrant Price = 6.46 * 0.1 = 0.646 TL
# Kısmi Kaldıraç = 160.0 / (0.646 / 0.1) = 160.0 / 6.46 = 24.76
# Etkin Kaldıraç = 24.76 * Delta = 24.76 * 0.4913 = 12.16x
eff_leverage = (S / price) * delta
print(f"Theo Effective Leverage: {eff_leverage:.2f}x")
