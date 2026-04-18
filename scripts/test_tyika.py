import math
from scipy.stats import norm

# Screenshot Target values for TYIKA.V
S = 294.75 
X = 290.0
T = 58.0 / 365.0
carpan = 0.03
sigma = 0.47
faiz = 0.40 # Default general risk free rate from Is Varant
divStock = 0 # Assume 0 for THYAO unless specified

# We test adjusting the effective 'r' rate to see what perfectly aligns THYAO to 6.2 leverage and 67.9% delta
for r_test in [faiz, 0.20, 0.10, 0.05, 0.0, -0.05, -0.10, -0.15, -0.20]:
    d1 = (math.log(S / X) + (r_test + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    theo_call = S * norm.cdf(d1) - X * math.exp(-r_test * T) * norm.cdf(d2)
    delta = norm.cdf(d1)
    
    eff_leverage = (S / theo_call) * delta
    varant_fiyati = theo_call * carpan
    
    # Hedefler: Fiyat: ~1.00 (veya resimde Alış/Satış yok ama yaklaşık 1.02?), Delta: 67.93%, Kaldıraç: 6.2
    diff_delta = abs(delta - 0.6793)
    diff_lev = abs(eff_leverage - 6.2)
    score = diff_delta*10 + diff_lev
    print(f"r: {r_test:>5.2f} | Fiyat: {varant_fiyati:.3f} | Delta: {delta*100:.2f}% | Kald: {eff_leverage:.2f} | Puan: {score:.3f}")

