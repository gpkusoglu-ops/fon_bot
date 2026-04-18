import math
from scipy.stats import norm

S = 294.75 
X = 290.0
T = 58.0 / 365.0
carpan = 0.03
sigma = 0.47
faiz = 0.40 # Risk Free
spotFaizi = 0.20 # Borrowing Cost

# Cost of Carry formula is usually b = r - q 
# where q is dividend yield OR borrowing rate
b_tests = [faiz - spotFaizi, faiz, spotFaizi, 0.25, 0.28, 0.30, 0.35, faiz - (spotFaizi / 2.0)]

for b in b_tests:
    d1 = (math.log(S / X) + (b + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    # the formula for b: S * e^((b-r)T)
    theo_call = S * math.exp((b - faiz)*T) * norm.cdf(d1) - X * math.exp(-faiz * T) * norm.cdf(d2)
    delta = math.exp((b - faiz)*T) * norm.cdf(d1)
    
    eff_leverage = (S / theo_call) * delta
    varant_fiyati = theo_call * carpan
    
    # Target Delta: 67.93%, Leverage: 6.2
    print(f"b: {b:>5.2f} | Fiyat: {varant_fiyati:.3f} | Delta: {delta*100:.2f}% | Kald: {eff_leverage:.2f}")

