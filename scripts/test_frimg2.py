import math
from scipy.stats import norm

S = 107.9
X = 100.0
T = 58.0 / 365.0
carpan = 0.1
sigma = 0.48
divStock = 3.64

r = 0.35
S_adj = S
if divStock > 0:
    S_adj = max(S - divStock, 0.01)

d1 = (math.log(S_adj / X) + (r + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
d2 = d1 - sigma * math.sqrt(T)

theo_call = S_adj * norm.cdf(d1) - X * math.exp(-r * T) * norm.cdf(d2)
delta = norm.cdf(d1)
varant_fiyati = theo_call * carpan
eff_leverage = (S / theo_call) * delta

print(f"FRIMG (r=0.35) -> Fiyat: {varant_fiyati:.3f} (S: 1.62-1.66) | Delta: {delta*100:.2f}% (S: 78.01%) | Kald: {eff_leverage:.2f} (S: 5.3)")

# What if FAİZ AND SPOTFAİZ were extracted cleanly?
# faiz = 0.40, spotFaizi = 0.20
# Is Varant Cost of Carry -> b = faiz - spotFaizi = 0.20
faiz = 0.40
b = 0.20
d1_b = (math.log(S / X) + (b + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
d2_b = d1_b - sigma * math.sqrt(T)
theo_call_b = S * math.exp((b - faiz)*T) * norm.cdf(d1_b) - X * math.exp(-faiz * T) * norm.cdf(d2_b)
delta_b = math.exp((b - faiz)*T) * norm.cdf(d1_b)
eff_leverage_b = (S / theo_call_b) * delta_b
varant_fiyati_b = theo_call_b * carpan
print(f"Cost of Carry b=0.20 -> Fiyat: {varant_fiyati_b:.3f} | Delta: {delta_b*100:.2f}% | Kald: {eff_leverage_b:.2f}")

