import us_paper_trader
port = us_paper_trader.load_portfolio()
port["holdings"] = {
  "IONL": { "shares": 1000, "avg_cost": 18.4 },
  "HIMZ": { "shares": 800, "avg_cost": 21.0 },
  "QBTX": { "shares": 1048, "avg_cost": 16.28 },
  "NVTX": { "shares": 362, "avg_cost": 39.9 },
  "QPUX": { "shares": 447, "avg_cost": 30.1 },
  "ORCU": { "shares": 839, "avg_cost": 13.7 },
  "RKLX": { "shares": 252, "avg_cost": 41.3 }
}
port["daily_target_weights"] = {
    "2026-04-16": { "OPEG": 10, "BTFL": 10, "HIMZ": 10, "QBTX": 10, "ORCX": 10, "RKLX": 10 },
    "2026-04-17": { "IONL": 17.8, "HIMZ": 16.7, "QBTX": 16.5, "NVTX": 14.0, "QPUX": 13.1, "ORCU": 11.2, "RKLX": 10.1 }
}
us_paper_trader.save_portfolio(port)
