import re

with open("scripts/optimizer.py", "r") as f:
    text = f.read()

single_opt = """
def optimize_single(ticker):
    logger.info(f"{ticker} Özel Olarak Optimize Ediliyor (İyileştirme)...")
    ticker_is = f"{ticker}.IS"
    bulk_15m = yf.download(ticker_is, period="60d", interval="15m", progress=False)
    bulk_1d = yf.download(ticker_is, period="60d", interval="1d", progress=False)
    
    if isinstance(bulk_15m.columns, pd.MultiIndex): bulk_15m.columns = bulk_15m.columns.droplevel(1)
    if isinstance(bulk_1d.columns, pd.MultiIndex): bulk_1d.columns = bulk_1d.columns.droplevel(1)
    
    df_15 = bulk_15m.dropna(subset=['Close'])
    df_d = bulk_1d.dropna(subset=['Close'])
    
    if df_15.empty: return None

    cutoff_date = pd.Timestamp.now() - pd.Timedelta(days=14)
    if hasattr(cutoff_date, 'tz_localize') and cutoff_date.tzinfo is not None:
        cutoff_date = cutoff_date.tz_localize(None)

    best_tf = None
    best_win_rate = -1
    best_pnl = -9999
    tf_metrics = {}

    for tf_label, pandas_rule in RESAMPLE_MAP.items():
        first_idx = df_15.index[0]
        custom_origin = first_idx.replace(hour=6, minute=30, second=0, microsecond=0)
        df_resampled = df_15.resample(pandas_rule, origin=custom_origin).agg({
            'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'
        }).dropna(subset=['Close'])
        
        if len(df_resampled) < 20: continue
        
        tt, wt, wr, tpnl, ltd = simulate_strategy(df_resampled)
        tf_metrics[tf_label] = {'trades': tt, 'win_rate': wr, 'pnl': tpnl, 'last_trade': ltd}
        
        ltd_naive = ltd.tz_localize(None) if (ltd and hasattr(ltd, 'tzinfo') and ltd.tzinfo is not None) else ltd
        if ltd_naive and ltd_naive > cutoff_date:
            if wr > best_win_rate or (wr == best_win_rate and tpnl > best_pnl):
                best_win_rate = wr
                best_pnl = tpnl
                best_tf = tf_label
                
    if len(df_d) >= 20:
        tt, wt, wr, tpnl, ltd = simulate_strategy(df_d)
        ltd_naive = ltd.tz_localize(None) if (ltd and hasattr(ltd, 'tzinfo') and ltd.tzinfo is not None) else ltd
        if ltd_naive and ltd_naive > cutoff_date:
            if wr > best_win_rate or (wr == best_win_rate and tpnl > best_pnl):
                best_win_rate = wr
                best_pnl = tpnl
                best_tf = '1d'

    if not best_tf:
        for tf, m in tf_metrics.items():
            if m['win_rate'] > best_win_rate or (m['win_rate'] == best_win_rate and m['pnl'] > best_pnl):
                best_win_rate = m['win_rate']
                best_pnl = m['pnl']
                best_tf = tf

    return best_tf

"""

if "def optimize_single" not in text:
    text += single_opt

with open("scripts/optimizer.py", "w") as f:
    f.write(text)
