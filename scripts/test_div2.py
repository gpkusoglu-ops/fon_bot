import math
from scipy.stats import norm

S = 315.25
X = 310.0
T = 42.0 / 365.0
carpan = 0.03
sigma = 0.49
faiz = 0.40
spotFaizi = 0.20
divStock = 20.0

# Using Is Varant's probable Cost of Carry Formula 
# SpotFaizi is the borrowing cost of the stock.
# faiz is the risk free rate.
# They might be using Cost of Carry (b) = faiz - spotFaizi
b = faiz - spotFaizi

q = 0.0 # continuous div yield
if divStock > 0:
    # Approx yield based on annualized?
    pass

# Or simpler:
S_adj = S - divStock
d1 = (math.log(S_adj / X) + (faiz + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
d2 = d1 - sigma * math.sqrt(T)

theo_call = S_adj * norm.cdf(d1) - X * math.exp(-faiz * T) * norm.cdf(d2)
delta = norm.cdf(d1)
varant_fiyati = theo_call * carpan
eff_leverage = (S / theo_call) * delta

print(f"Discrete Div -> Fiyat: {varant_fiyati:.3f} | Delta: {delta*100:.2f}% | Kald: {eff_leverage:.2f}")

# What if they use b = faiz - spotFaizi?
b = faiz - spotFaizi # 0.20
d1_b = (math.log(S / X) + (b + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
d2_b = d1_b - sigma * math.sqrt(T)
theo_call_b = S * math.exp((b - faiz)*T) * norm.cdf(d1_b) - X * math.exp(-faiz * T) * norm.cdf(d2_b)
delta_b = math.exp((b - faiz)*T) * norm.cdf(d1_b)
eff_leverage_b = (S / theo_call_b) * delta_b
print(f"Cost of Carry b=0.20 -> Fiyat: {theo_call_b*carpan:.3f} | Delta: {delta_b*100:.2f}% | Kald: {eff_leverage_b:.2f}")

