import math
from scipy.stats import norm

S = 251.75
X = 250.0
T = 43.0 / 365.0
sigma = 0.61
r = 0.45 
carpan = 0.05

d1 = (math.log(S / X) + (r + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
d2 = d1 - sigma * math.sqrt(T)

theo_call = S * norm.cdf(d1) - X * math.exp(-r * T) * norm.cdf(d2)
delta = norm.cdf(d1)
varant_fiyati = theo_call * carpan
eff_leverage = (S / theo_call) * delta

print(f"Theo Call (Çarpansız): {theo_call:.4f}")
print(f"Varant Fiyatı: {varant_fiyati:.4f} (Hedef ~1.40)")
print(f"Delta: {delta*100:.2f}% (Hedef ~62.83%)")
print(f"Etkin Kaldıraç: {eff_leverage:.2f} (Hedef ~5.9)")
