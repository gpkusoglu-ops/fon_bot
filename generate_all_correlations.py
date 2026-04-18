import json
import csv
import yfinance as yf
import pandas as pd
import warnings
warnings.filterwarnings('ignore')

db_path = "/Users/alimacpc/fon/mega_etf_database.json"
out_path = "/Users/alimacpc/fon/tum_fon_korelasyonlari.csv"

macro_tickers = [
    "SPY", "QQQ", "DIA", "IWM", "XLK", "SMH", "XBI", "XLF", 
    "XLV", "XLE", "XLI", "VNQ", "XLY", "DBC", "DBA", "USO", 
    "BNO", "GLD", "SLV", "VIXY"
]

macro_names = {
    "SPY": "S&P 500", "QQQ": "Nasdaq 100", "DIA": "Dow Jones", "IWM": "Russell 2000",
    "XLK": "Teknoloji", "SMH": "Yarı İletken", "XBI": "Biyoteknoloji", "XLF": "Banka/Finans",
    "XLV": "Sağlık", "XLE": "Enerji", "XLI": "Endüstri", "VNQ": "Gayrimenkul",
    "XLY": "Tüketim", "DBC": "Emtia (Geniş)", "DBA": "Tarım", "USO": "Petrol (WTI)",
    "BNO": "Petrol (Brent)", "GLD": "Altın", "SLV": "Gümüş", "VIXY": "VIX Korku"
}

print("Makro Endeksler indiriliyor (1 Aylık)...")
df_macro = yf.download(macro_tickers, period="1mo", progress=False, threads=False, auto_adjust=False)

if hasattr(df_macro.columns, 'levels'):
    macro_close = df_macro['Adj Close'] if 'Adj Close' in df_macro.columns else df_macro['Close']
else:
    macro_close = df_macro

macro_pct = macro_close.pct_change().dropna()

with open(db_path, "r", encoding="utf-8") as f:
    raw_data = json.load(f)
    data = raw_data.get("mega_universe", [])

all_tickers = [item.get("Kod") for item in data if item.get("Kod")]
print(f"Toplam {len(all_tickers)} ETF işlenecek...")

print("1 Aylık fiyatlar indiriliyor (500'lük chunklar halinde)...")
df_etf_list = []
chunk_size = 500
for i in range(0, len(all_tickers), chunk_size):
    chunk = all_tickers[i:i+chunk_size]
    print(f"[{i} Miktar] - Taranıyor...")
    try:
        df_raw = yf.download(chunk, period="1mo", progress=False, threads=False, auto_adjust=False)
        if hasattr(df_raw.columns, 'levels'):
            temp_df = df_raw['Adj Close'] if 'Adj Close' in df_raw.columns else df_raw['Close']
        else:
            temp_df = pd.DataFrame({chunk[0]: df_raw['Adj Close'] if 'Adj Close' in df_raw.columns else df_raw['Close']})
        df_etf_list.append(temp_df)
    except Exception as e:
        print(f"Chunk hatası: {e}")

if not df_etf_list:
    print("Veri indirilemedi!")
    exit(1)

print("Veriler birleştiriliyor...")
df_all_etf = pd.concat(df_etf_list, axis=1)
etf_pct = df_all_etf.pct_change().dropna()

print("Matris Korelasyonları hesaplanıyor...")
sonuclar = []

for item in data:
    kod = item.get("Kod")
    ad = item.get("Ad", "")
    
    korel_str = "Bağımsız (Özgün İvme)"
    korel_1 = "-"
    korel_2 = "-"
    
    try:
        if kod in etf_pct.columns:
            etf_series = etf_pct[kod].dropna()
            
            # Aynı DataFrame indeksine oturtmak için reindex
            aligned_macro = macro_pct.reindex(etf_series.index).dropna()
            aligned_etf = etf_series.reindex(aligned_macro.index)
            
            if len(aligned_etf) > 5:
                corr_series = aligned_macro.corrwith(aligned_etf).dropna().sort_values(ascending=False)
                top2 = corr_series.head(2)
                
                c_texts = []
                for m_t, c_val in top2.items():
                    if c_val > 0.35:
                        m_n = macro_names.get(m_t, m_t)
                        c_texts.append(f"{m_n} (%{c_val*100:.0f})")
                        if korel_1 == "-":
                            korel_1 = f"{m_n} (%{c_val*100:.0f})"
                        elif korel_2 == "-":
                            korel_2 = f"{m_n} (%{c_val*100:.0f})"
                            
                if c_texts:
                    korel_str = ' | '.join(c_texts)
    except Exception as e:
        pass
        
    sonuclar.append({
        "Ticker": kod,
        "Ad": ad,
        "Birincil Sürükleyici Dalga (>%35)": korel_1,
        "İkincil Sürükleyici Dalga (>%35)": korel_2,
        "Toplam Gözlem Metni": korel_str
    })

fieldnames = ["Ticker", "Ad", "Birincil Sürükleyici Dalga (>%35)", "İkincil Sürükleyici Dalga (>%35)", "Toplam Gözlem Metni"]
with open(out_path, mode="w", newline="", encoding="utf-8-sig") as csv_f:
    writer = csv.DictWriter(csv_f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(sonuclar)

print(f"Bitti! Dosya: {out_path}")
