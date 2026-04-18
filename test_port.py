import us_paper_trader
import json
port = us_paper_trader.load_portfolio()
print(json.dumps(port, indent=2))
