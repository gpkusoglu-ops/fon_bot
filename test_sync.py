import us_paper_trader
import json
target_weights = {
    "IONL": 20.7, "QBTX": 19.2, "CRDU": 17.1, "QPUX": 16.6, "QUBX": 14.3, "RGTU": 12.1
}
us_paper_trader.sync_paper_trade(target_weights)
print("SUCCESS")
