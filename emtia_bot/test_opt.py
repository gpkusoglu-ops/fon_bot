import ccxt
import pandas as pd
from strategy_engine import optimize_and_analyze

exchange = ccxt.okx({'enableRateLimit': True})
exchange.load_markets()

symbols = ['GOLD-USDT-SWAP', 'SILVER-USDT-SWAP']

for s in symbols:
    print(f"\n--- {s} ---")
    for tf in ['1h', '4h']:
        try:
            ohlcv = exchange.fetch_ohlcv(s, tf, limit=200)
            df = pd.DataFrame(ohlcv, columns=['Timestamp', 'Open', 'High', 'Low', 'Close', 'Volume'])
            df['Timestamp'] = pd.to_datetime(df['Timestamp'], unit='ms')
            
            res = optimize_and_analyze(df)
            print(f"[{tf}] Sinyal: {res['signal']} | Opt Ayarı: (Sens={res['best_sensitivity']}, ATR={res['best_atr_period']}) | Fiyat: {res['close']:.4f}")
            print(f"       -> Tahmini Getiri: %{res['cumulative_return_est']*100:.2f} | En Uzun Aktif (Yenilmez) Long Serisi: {res['active_streak_est']} İşlem")
        except Exception as e:
            print(f"Hata: {e}")
