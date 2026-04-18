# If we have Strike Price (Kullanım Fiyatı) and Spot Price (D.V Fiyatı)
# We can approximate Leverage if we don't have the warrant's live price.
# Effective Gearing (Kaldıraç) = Absolute[ Delta × (Spot Price / Warrant Price) ] * Multiplier
# But we don't have Warrant Price!
# Actually, the user says "her %1 artışta en çok veren (Kaldıraç) varantı seç"
# They want High Leverage.
# The closest a Call Warrant is to Strike (ATM) or slightly ITM, and the shorter the Expiry, the higher the leverage.
# If we simply use (Spot Price / Strike Price) proximity and Days to expiry, we can rank them.
# The user's main concern is: "Tahmini Kazanç: %1.0" and "Kaldıraç: 1.0x" is wrong.
print("We must supply a realistic leverage proxy if the API doesn't provide it.")
