import math
from scipy.stats import norm

# Data from User Screenshot for TMIFA.V
S = 315.25 # Dayanak Varlik Spot (TOASO)
X = 310.0 # Kullanım Fiyatı
T = 43.0 / 365.0 # Vade
carpan = 0.03 # Çarpan
r = 0.45 # Risk free rate

# Try to back-calculate implied volatility that yields 8.8 leverage, or test the 49% IV to see the gap.
sigma = 0.49

d1 = (math.log(S / X) + (r + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
d2 = d1 - sigma * math.sqrt(T)

theo_call = S * norm.cdf(d1) - X * math.exp(-r * T) * norm.cdf(d2)
delta = norm.cdf(d1)
varant_fiyati = theo_call * carpan

eff_leverage = (S / theo_call) * delta

print(f"--- Python Black-Scholes Formula Check ---")
print(f"Theo Call (Çarpansız): {theo_call:.4f}")
print(f"Varant Fiyatı: {varant_fiyati:.4f} (Site: ~0.56 - 0.58)")
print(f"Delta: {delta*100:.2f}% (Site: 51.28%)")
print(f"Etkin Kaldıraç: {eff_leverage:.2f} (Site: 8.8)")

# What if risk-free rate is closer to 0% like Is Varant might use?
print("\n--- Try r = 0.0 for comparison ---")
r_zero = 0.0
d1_z = (math.log(S / X) + (r_zero + (sigma**2) / 2.0) * T) / (sigma * math.sqrt(T))
d2_z = d1_z - sigma * math.sqrt(T)
theo_call_z = S * norm.cdf(d1_z) - X * math.exp(-r_zero * T) * norm.cdf(d2_z)
delta_z = norm.cdf(d1_z)
varant_fiyati_z = theo_call_z * carpan
eff_leverage_z = (S / theo_call_z) * delta_z

print(f"Varant Fiyatı: {varant_fiyati_z:.4f}")
print(f"Delta: {delta_z*100:.2f}%")
print(f"Etkin Kaldıraç: {eff_leverage_z:.2f}")

