import math
from scipy.stats import norm

S = 315.25
D = 20.0
t_div = 5.0 / 365.0
r = 0.40
X = 310.0
T = 43.0 / 365.0
sigma = 0.49
carpan = 0.03

# PV of Dividend
PV_D = D * math.exp(-r * t_div)
S_adj = S - PV_D

d1 = (math.log(S_adj / X) + (r + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
d2 = d1 - sigma * math.sqrt(T)

theo_call = S_adj * norm.cdf(d1) - X * math.exp(-r * T) * norm.cdf(d2)
delta = norm.cdf(d1)
varant_fiyati = theo_call * carpan
# Effective leverage on the original spot price
eff_leverage = (S / theo_call) * delta

print(f"S_adj: {S_adj:.2f}")
print(f"Fiyat: {varant_fiyati:.3f} (Hedef 0.57)")
print(f"Delta: {delta*100:.2f}% (Hedef 51.28%)")
print(f"Kaldirac: {eff_leverage:.2f} (Hedef 8.8)")

