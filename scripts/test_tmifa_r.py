import math
from scipy.stats import norm

S = 315.25 # Dayanak Varlik Spot (TOASO)
X = 310.0 # Kullanım Fiyatı
T = 43.0 / 365.0 # Vade
carpan = 0.03 # Çarpan
sigma = 0.49 # Oynaklik

for r_test in [0.0, 0.05, 0.10, 0.15, -0.05, -0.10, -0.20]:
    d1 = (math.log(S / X) + (r_test + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    theo_call = S * norm.cdf(d1) - X * math.exp(-r_test * T) * norm.cdf(d2)
    delta = norm.cdf(d1)
    eff_leverage = (S / theo_call) * delta
    varant_fiyati = theo_call * carpan
    
    # IsVarant Delta: 51.28%, Kaldıraç: 8.8, V.Fiyatı: 0.57
    diff_fiyat = abs(varant_fiyati - 0.57)
    diff_delta = abs(delta - 0.5128)
    diff_lev = abs(eff_leverage - 8.8)
    
    score = diff_fiyat * 10.0 + diff_delta + (diff_lev / 10.0)
    print(f"r: {r_test:.2f} | Fiyat: {varant_fiyati:.3f} | Delta: {delta*100:.2f}% | Kaldirac: {eff_leverage:.2f} | Error: {score:.3f}")

