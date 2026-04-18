import json
import os
import pandas as pd
from datetime import datetime, timedelta
import requests
import sqlite3

try:
    import yfinance as yf
except ImportError:
    yf = None

# Dosya yolları
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MACRO_STATE_FILE = os.path.join(BASE_DIR, "macro_state.json")
EXCEL_FILE = os.path.join(BASE_DIR, "all_funds_data.xlsx")
OUTPUT_FILE = os.path.join(BASE_DIR, "secilen_fonlar.json")

# Telegram Konfigürasyonu (Heikin Ashi Özel Botu)
# AliHeikinAshiBot
HEIKIN_ASHI_BOT_TOKEN = os.getenv("HEIKIN_ASHI_BOT_TOKEN", "8646677775:AAH8a8HDtN7zck6cumNdRILCf3lE6Roei20")
HEIKIN_ASHI_CHAT_ID = os.getenv("HEIKIN_ASHI_CHAT_ID", "-5110099919") # Varsayılan Chat ID

# Heikin Ashi sembollerinin Şemsiye Fon karşılıkları (Fintables İsimlerine Göre)
UMBRELLA_MAP = {
    "XU100.IS": ["Hisse Senedi", "Değişken", "Katılım"],
    "XU030.IS": ["Hisse Senedi", "Değişken", "Katılım"],
    "XBANK.IS": ["Hisse Senedi"],
    "XBLSM.IS": ["Hisse Senedi"],
    "XGMYO.IS": ["Hisse Senedi"],
    "NDX": ["Fon Sepeti", "Karma", "Değişken"],
    "SPX": ["Fon Sepeti", "Karma", "Değişken"],
    "GC=F": ["Kıymetli Madenler", "Karma", "Fon Sepeti"],
    "SI=F": ["Kıymetli Madenler", "Karma", "Fon Sepeti"],
    "BZ=F": ["Karma", "Fon Sepeti"],
    "CL=F": ["Karma", "Fon Sepeti"],
    "DBA": ["Karma", "Fon Sepeti", "Değişken"],
    "DBC": ["Karma", "Fon Sepeti", "Değişken"]
}

def load_json(filepath):
    """JSON dosyasını okur."""
    if not os.path.exists(filepath):
        return {}
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Hata ({filepath} okunamadı): {e}")
        return {}

import glob

def load_fund_data():
    """Tefas/Fintables verilerini barındıran en güncel Fintables raporunu okur."""
    try:
        fintables_files = glob.glob(os.path.join(BASE_DIR, "Fintables_Analiz_Raporu_*.xlsx"))
        if not fintables_files:
            # Fallback to older ones if needed
            print(f"Hata: Kapsamlı Fon veritabanı bulunamadı.")
            if os.path.exists(EXCEL_FILE):
                 mtime = os.path.getmtime(EXCEL_FILE)
                 age_hours = (datetime.now().timestamp() - mtime) / 3600.0
                 return pd.read_excel(EXCEL_FILE), age_hours, datetime.fromtimestamp(mtime).strftime("%d.%m.%Y %H:%M")
            return pd.DataFrame(), 999.0, "Bilinmeyen Tarih"
            
        latest_file = sorted(fintables_files)[-1]
        print(f"Veri Yükleniyor: {os.path.basename(latest_file)}")
        mtime = os.path.getmtime(latest_file)
        age_hours = (datetime.now().timestamp() - mtime) / 3600.0
        df = pd.read_excel(latest_file)
        return df, age_hours, datetime.fromtimestamp(mtime).strftime("%d.%m.%Y %H:%M")
    except Exception as e:
        print(f"Hata (Excel okunamadı): {e}")
        return pd.DataFrame(), 999.0, "Hata"

def get_scaled_value(val, is_percent=False):
    if pd.isna(val) or val == "": return 0.0
    try: val = float(val)
    except: return 0.0
    if abs(val) < 1.0 and abs(val) > 0: return val * 100.0
    return val

_macro_df_cache = None

def get_cached_macro_data(start_dt):
    global _macro_df_cache
    if _macro_df_cache is None:
        tickers = ["XU100.IS", "XBANK.IS", "XBLSM.IS", "XGMYO.IS", "XUSIN.IS", "XTCRT.IS", "GC=F", "SI=F", "BZ=F", "^IXIC", "^GSPC"]
        try:
            yf_data = yf.download(tickers, start=start_dt, progress=False)["Close"]
            if isinstance(yf_data.columns, pd.MultiIndex):
                pass
            yf_data = yf_data.ffill().bfill()
            yf_data.index = pd.to_datetime(yf_data.index).tz_localize(None)
            _macro_df_cache = yf_data
        except Exception as e:
            print(f"Global yfinance history indirilemedi: {e}")
            return None
    return _macro_df_cache

_macro_corr_cache = {}

def calculate_macro_correlation(fund_code, semsiye):
    """Fetches TEFAS history and matches it against all macro indices to find the highest 40-day correlation."""
    global _macro_corr_cache
    if yf is None: return None
    if fund_code in _macro_corr_cache:
        return _macro_corr_cache[fund_code]

    try:
        db_path = os.path.join(BASE_DIR, "tefas_history.db")
        if not os.path.exists(db_path): return None
        
        start_dt = (datetime.now() - timedelta(days=40)).strftime("%Y-%m-%d")
        
        conn = sqlite3.connect(db_path)
        q = f"SELECT date, price FROM fund_prices WHERE kod = '{fund_code}' AND date >= '{start_dt}' ORDER BY date ASC"
        df_fund = pd.read_sql_query(q, conn)
        conn.close()
        
        if df_fund.empty: return None
        df_fund["date"] = pd.to_datetime(df_fund["date"])
        df_fund = df_fund.set_index("date")
        
        macro_df = get_cached_macro_data(start_dt)
        if macro_df is None or macro_df.empty: return None

        # Merge by closest date (excluding weekends)
        merged = df_fund.join(macro_df, how="inner")
        if len(merged) < 10: return None
        
        rets = merged.pct_change().dropna()
        if len(rets) < 5: return None
        
        best_corr = 0.0
        best_sym = "XU100.IS"
        max_abs = 0.0
        
        fund_rets = rets.iloc[:, 0]
        
        # 🔥 T+1 Valör Hizalaması (TEFAS Fiyatları 1 iş günü geriye aittir!)
        # TEFAS verileri saat 08:30'da yayımlanır ve portföyün T-1 kapanışını yansıtır.
        # Yahoo Finance makro verisiyle günü gününe korelasyon kurmak için TEFAS verisini -1 gün kaydırıyoruz.
        fund_rets = fund_rets.shift(-1).dropna()
        
        # Olası kısıtlamalar (Mantıklı kıyas ataması)
        f_name = str(fund_code).upper()
        s_lower = str(semsiye).lower()
        logical_universe = list(macro_df.columns)
        
        def _read_wl_local(fname):
            p = os.path.join(BASE_DIR, fname)
            if os.path.exists(p):
                try: return pd.read_excel(p).iloc[:, 0].dropna().astype(str).str.strip().tolist()
                except: pass
            return []

        banka_wl = _read_wl_local("bankacılıkfonları.xlsx")
        tech_wl = _read_wl_local("teknolojifonları.xlsx")
        
        if f_name in banka_wl:
            logical_universe = ["XBANK.IS"]
        elif f_name in tech_wl or f_name in ["TTE", "TI3", "ICZ"]:
            logical_universe = ["XBLSM.IS"]
        elif "hisse" in s_lower or f_name in ["MAC", "IIH", "NNF"]:
            if "XBANK.IS" in logical_universe: logical_universe.remove("XBANK.IS") # Genel borsa fonu bankayla kıyaslanmasın
            if "XBLSM.IS" in logical_universe: logical_universe.remove("XBLSM.IS") # Genel borsa fonu teknolojiyle kıyaslanmasın
            logical_universe = [c for c in logical_universe if "IS" in c]
        elif "altın" in s_lower or "kıymetli" in s_lower:
            logical_universe = ["GC=F", "SI=F"]
        elif "petrol" in s_lower or f_name == "AES":
            logical_universe = ["BZ=F", "CL=F"]

        for col in logical_universe:
            if col in rets.columns:
                c = fund_rets.corr(rets[col])
                if pd.notna(c) and abs(c) > max_abs:
                    max_abs = abs(c)
                    best_corr = c
                    best_sym = col
                    
        _macro_corr_cache[fund_code] = (best_corr, best_sym)
        return (best_corr, best_sym)
    except Exception as e:
        print(f"Korelasyon hesabı hatası {fund_code}: {e}")
        _macro_corr_cache[fund_code] = None
        return None

def send_to_telegram(sepet_liste, nedenler_dict, df_all, macro_state, data_age_hours=0.0, data_date_str="Bilinmiyor"):
    """Seçilen fonları ana fon botuyla (AliFonAnalizBot) tamamen BİREBİR AYNI formatta gönderir."""
    
    def _read_wl(fname):
        p = os.path.join(BASE_DIR, fname)
        if os.path.exists(p):
            try: return pd.read_excel(p).iloc[:, 0].dropna().astype(str).str.strip().tolist()
            except: pass
        return []

    banka_wl = _read_wl("bankacılıkfonları.xlsx")
    tech_wl = _read_wl("teknolojifonları.xlsx")
    tarim_wl = _read_wl("tarımgıdafonları.xlsx")

    try:
        from alpha_rank_engine import execute_alpha_engine
        alpha_engine_df = execute_alpha_engine()
    except Exception:
        alpha_engine_df = pd.DataFrame()

    # Makro Durum Panosu Oluştur
    macro_board = ""
    # --- VERİ GÜNCELLİĞİ ÇIKIŞI ---
    veri_uyarisi = ""
    if data_age_hours > 24.0:
        gun_eski = int(data_age_hours // 24)
        saat_eski = int(data_age_hours % 24)
        zaman_uyarisi = f"{gun_eski} gün, {saat_eski} saat" if gun_eski > 0 else f"{int(data_age_hours)} saat"
        veri_uyarisi = f"⚠️ <b>DİKKAT: Veritabanı Yıllanmış!</b>\n<i>Analiz edilen Fintables dosyası ({data_date_str}) tarihli ve {zaman_uyarisi} eskidir. Kararlar gecikmeli veriye dayanabilir.</i>\n\n"
        macro_board += veri_uyarisi
        
    if macro_state:
        SYMBOL_NAMES = {
            "XU100.IS": "BİST100",
            "XU030.IS": "BİST30",
            "XBANK.IS": "BİST Banka",
            "XBLSM.IS": "BİST Teknoloji",
            "XGMYO.IS": "BİST GYO",
            "GC=F": "Altın",
            "SI=F": "Gümüş",
            "BZ=F": "Petrol (UK/Brent)",
            "CL=F": "Petrol (US/WTI)",
            "DBA": "Tarım (Global)",
            "DBC": "Emtia (Geniş)",
            "NDX": "Nasdaq",
            "SPX": "S&P500"
        }
        board_items = []
        watchlist_items = []
        
        SORT_ORDER = ["XU030.IS", "XU100.IS", "XGMYO.IS", "XBANK.IS", "XBLSM.IS", "DBC", "DBA", "BZ=F", "CL=F", "GC=F", "SI=F", "NDX", "SPX"]
        
        sorted_keys = sorted(macro_state.keys(), key=lambda x: SORT_ORDER.index(x) if x in SORT_ORDER else 999)

        bist_baseline_1g = -999.0
        bist_baseline_1h = -999.0

        for sym in sorted_keys:
            data = macro_state[sym]
            if sym in ["TUPRS.IS", "PETKM.IS"]:
                continue
            
            sinyal = data.get("sinyal", "SAT").upper()
            getiri_val = float(data.get("getiri", 0.0))
            getiri_1h_val = float(data.get("getiri_1h", 0.0))

            # Capture BIST100/BIST30 baselines
            if sym in ["XU100.IS", "XU030.IS"]:
                if getiri_val > bist_baseline_1g: bist_baseline_1g = getiri_val
                if getiri_1h_val > bist_baseline_1h: bist_baseline_1h = getiri_1h_val

            # Apply relative strength filter for BIST sub-sectors
            if sym in ["XBANK.IS", "XBLSM.IS", "XGMYO.IS"] and sinyal == "AL":
                if bist_baseline_1g != -999.0 and bist_baseline_1h != -999.0:
                    # If sector's both daily and weekly returns are below the main index, cancel "AL" signal
                    if getiri_val < bist_baseline_1g and getiri_1h_val < bist_baseline_1h:
                        sinyal = "BEKLE (Endeks Altı Getiri)"

            # Dinamik İzleme Listesi Üretimi (Fintables df_all Üzerinden)
            takip_str = ""
            if "BEKLE" in sinyal or "NÖTR" in sinyal or "NTR" in sinyal or "NEUTRAL" in sinyal:
                if df_all is not None and not df_all.empty:
                     try:
                         # Ensure the getiri column is numeric for sorting
                         def get_top_funds(df_sub, n=2):
                              if df_sub.empty: return []
                              
                              # Helper for displaying returns
                              def format_fund_str(row):
                                  kod = row["Kod"]
                                  try:
                                      getiri1g = 0.0
                                      if not alpha_engine_df.empty and "Kod" in alpha_engine_df.columns:
                                          a_row = alpha_engine_df[alpha_engine_df["Kod"] == kod]
                                          if not a_row.empty:
                                              getiri1g = float(a_row["1D_Ret"].iloc[0])
                                  except:
                                      getiri1g = 0.0
                                  try:
                                      getiri1h = float(row.get("1_hafta", 0)) * 100
                                  except:
                                      getiri1h = 0.0
                                  try:
                                      getiri1a = float(row.get("1_ay", 0)) * 100
                                  except:
                                      getiri1a = 0.0
                                      
                                  if getiri1g != 0.0 or getiri1h != 0.0 or getiri1a != 0.0:
                                      return f"{kod} (1G:%{getiri1g:+.1f} | 1H:%{getiri1h:+.1f} | 1A:%{getiri1a:+.1f})"
                                  return kod

                              # Priority 1: AliFonAnalizBot "Puan" Metric (rank_score_w1_m1) - LOWER IS BETTER
                              if "rank_score_w1_m1" in df_sub.columns:
                                   df_sub.loc[:, "rank_score_w1_m1"] = pd.to_numeric(df_sub["rank_score_w1_m1"], errors='coerce')
                                   # Puan'ı düzgün hesaplananları al (boş veya aşırı yüksek olmayan)
                                   valid_puan = df_sub[df_sub["rank_score_w1_m1"] > 0]
                                   if not valid_puan.empty:
                                        top_df = valid_puan.sort_values(by="rank_score_w1_m1", ascending=True).head(n)
                                        return top_df.apply(format_fund_str, axis=1).tolist()
                              
                              # Fallback Priority 2: 1_hafta (HIGHER IS BETTER)
                              sort_col = "1_hafta"
                              if sort_col in df_sub.columns:
                                   df_sub.loc[:, sort_col] = pd.to_numeric(df_sub[sort_col], errors='coerce')
                                   top_df = df_sub.sort_values(by=sort_col, ascending=False).head(n)
                                   return top_df.apply(format_fund_str, axis=1).tolist()
                              return []

                         if sym in ["XU030.IS", "XU100.IS"]:
                             # Hisse senedi şemsiyesindeki en iyi (eğer Z-Skor < 3.0 ise) - Değişken/Karma/Serbest dahil savunma fonları (PBR, TLY) yakalamak için
                             h_df = df_all[df_all["Şemsiye"].str.contains(r"Hisse|Değişken|Karma|Serbest", na=False, case=False, regex=True)]
                             h_df = h_df[~h_df["fon_adi"].str.contains(r"Altın|Gümüş|Kıymetli|Emtia|Petrol|Yabancı|Amerikan|Avrupa|Sürdürülebilirlik|Döviz|Eurobond|Para Piyasası", case=False, na=False)]
                             h_df = h_df[~h_df["Kod"].isin(["FPG", "GUM", "GTZ", "MJG", "KMG", "DMG", "FMG", "GMC", "GMI", "GUK", "IOG", "YZG", "AES", "OVD", "TGE", "OTJ", "GBG", "ZGD", "MGG", "TUA", "YFO", "ICA"])] 
                             if "zskor_1ay" in h_df.columns:
                                  h_df = h_df[pd.to_numeric(h_df["zskor_1ay"], errors='coerce') < 3.0]
                             top_hisse = get_top_funds(h_df, 2)
                             takip_str = " / ".join(top_hisse) if top_hisse else "Uygun Fon Bulunamadı"
                         elif sym == "XBANK.IS":
                             if banka_wl: b_df = df_all[df_all["Kod"].isin(banka_wl)]
                             else: b_df = df_all[df_all["fon_adi"].str.contains(r"Banka|Finans", na=False, case=False, regex=True)]
                             top_bnk = get_top_funds(b_df, 1)
                             takip_str = " / ".join(top_bnk) if top_bnk else "Banka Fonu Bulunamadı"
                         elif sym == "XBLSM.IS":
                             if tech_wl: t_df = df_all[df_all["Kod"].isin(tech_wl)]
                             else: t_df = df_all[df_all["fon_adi"].str.contains(r"Teknoloji|Bilişim", na=False, case=False, regex=True)]
                             top_tec = get_top_funds(t_df, 1)
                             takip_str = " / ".join(top_tec) if top_tec else "Teknoloji Fonu Bulunamadı"
                         elif sym == "XGMYO.IS":
                             gyo_df = df_all[df_all["Kod"].isin(["RYF", "RGD", "GZY", "KLY", "GZL", "YHI"])]
                             top_gyo = get_top_funds(gyo_df, 1)
                             takip_str = " / ".join(top_gyo) if top_gyo else "GYO Fonu Bulunamadı"
                         elif sym == "GC=F":
                             g_df = df_all[df_all["Şemsiye"].str.contains("Kıymetli", na=False, case=False)]
                             top_gold = get_top_funds(g_df, 2)
                             takip_str = " / ".join(top_gold) if top_gold else "Altın Fonu Bulunamadı"
                         elif sym == "SI=F":
                             if "Fon Adı" in df_all.columns:
                                 s_df = df_all[df_all["Fon Adı"].str.contains("Gümüş", na=False, case=False)]
                             else:
                                 s_df = df_all[df_all["Kod"].isin(["GUM", "GTZ", "MJG", "KMG", "GU1", "AUG"])]
                             top_sil = get_top_funds(s_df, 2)
                             takip_str = " / ".join(top_sil) if top_sil else "Gümüş Fonu Bulunamadı"
                         elif sym in ["NDX", "SPX"]:
                             y_df = df_all[df_all["Şemsiye"].str.contains("Yabancı", na=False, case=False)]
                             top_yab = get_top_funds(y_df, 2)
                             takip_str = " / ".join(top_yab) if top_yab else "Yabancı Fon Bulunamadı"
                         elif sym in ["BZ=F", "CL=F"]:
                             takip_str = "AES (Petrol Bağımlı)"
                         elif sym == "DBA":
                             if tarim_wl: dba_df = df_all[df_all["Kod"].isin(tarim_wl)]
                             else: dba_df = df_all[df_all["fon_adi"].str.contains(r"Tarım|Gıda", na=False, case=False, regex=True) | (df_all["Kod"] == "OVD")]
                             top_dba = get_top_funds(dba_df, 1)
                             takip_str = " / ".join(top_dba) if top_dba else "Tarım Fonu Bulunamadı"
                         elif sym == "DBC":
                             dbc_df = df_all[(df_all["fon_adi"].str.contains(r"Emtia", na=False, case=False, regex=True) | (df_all["Kod"] == "TGE")) & (~df_all["fon_adi"].str.contains(r"Altın|Gümüş", na=False, case=False, regex=True))]
                             top_dbc = get_top_funds(dbc_df, 1)
                             takip_str = " / ".join(top_dbc) if top_dbc else "Emtia Fonu Bulunamadı"
                     except Exception as e:
                         print(f"Dinamik Takip Hatası ({sym}): {e}")
                         takip_str = "Analiz Edilemedi"

            if sinyal in ["AL", "LONG", "BUY"]:
                icon = "AL 🟢"
            elif "BEKLE" in sinyal or "NÖTR" in sinyal or "NTR" in sinyal or "NEUTRAL" in sinyal:
                if takip_str:
                     readable_name = SYMBOL_NAMES.get(sym, sym)
                     # Avoid redundant "▪️ BİST30: TLY / PHE" and "▪️ BİST100: TLY / PHE"
                     found_match = False
                     for idx, w_item in enumerate(watchlist_items):
                         if w_item.endswith(f": {takip_str}"):
                             prev_name = w_item.split(":")[0].replace("▪️ ", "")
                             watchlist_items[idx] = f"▪️ {prev_name} / {readable_name}: {takip_str}"
                             found_match = True
                             break
                     if not found_match:
                         watchlist_items.append(f"▪️ {readable_name}: {takip_str}")
                icon = "BEKLE 🟡"
            else:
                icon = "SAT 🔴"
            
            # Mum renklerini al ve emojilere çevir
            ha_w = data.get("ha_weekly", "")
            ha_d1 = data.get("ha_daily_1", "")
            ha_d2 = data.get("ha_daily_2", "")
            
            w_box = "🟩" if ha_w == "Green" else ("🟥" if ha_w == "Red" else "")
            d1_box = "🟩" if ha_d1 == "Green" else ("🟥" if ha_d1 == "Red" else "")
            d2_box = "🟩" if ha_d2 == "Green" else ("🟥" if ha_d2 == "Red" else "")
            
            # Format: Örn: 🟩 (🟩🟩)
            boxes = f" {w_box}" if w_box else ""
            if d1_box or d2_box:
                boxes += f" ({d2_box}{d1_box})"
                
            readable_name = SYMBOL_NAMES.get(sym, sym)
            getiri_val = float(data.get("getiri", 0.0))
            getiri_1h_val = float(data.get("getiri_1h", 0.0))
            
            getiri_str = ""
            if pd.notna(getiri_val) or pd.notna(getiri_1h_val):
                getiri_str = f" (1H:%{getiri_1h_val:+.1f} | 1G:%{getiri_val:+.1f})"
            
            board_items.append(f"{readable_name}{getiri_str}{boxes}: {icon}")
        macro_board = "\n".join(board_items)
            
    try:
        dt_str = datetime.now().strftime('%d.%m.%Y %H:%M')
        # Determine exact data string
        veri_tarihi_str = data_date_str if data_date_str and data_date_str != "Bilinmiyor" else "Bilinmiyor"
        header_info = f"🕒 Analiz: {dt_str} | 📁 Veri: {veri_tarihi_str}"
        
        if not sepet_liste:
            msg = f"📉 <b>TEFAS ANALİZ (PİYASA)</b>\n\n⚠️ Piyasa koşulları veya veri eksikliği nedeniyle bugün sepete eklenecek uygun fon bulunamadı.\n\n"
        else:
            msg = f"🎯 <b>TEFAS ANALİZ (PİYASA)</b>\n\n"
            
        # --- İZOLE GETİRİ LİDERLERİ EKLENTİSİ ---
        if 'alpha_engine_df' in locals() and not alpha_engine_df.empty and "MTF_Alpha_Score" in alpha_engine_df.columns:
            liderler_df = alpha_engine_df[alpha_engine_df["MTF_Alpha_Score"] > 0].sort_values("MTF_Alpha_Score", ascending=True)
            
            if not liderler_df.empty:
                hedef_sayi = len(sepet_liste)
                bulunan = 0
                aday_list = []
                
                for idx, (_, r_lider) in enumerate(liderler_df.iterrows(), 1):
                    l_kod = str(r_lider.get("Kod", "N/A")).strip()
                    
                    if l_kod in sepet_liste:
                        bulunan += 1
                        
                    aday_list.append((idx, r_lider))
                    
                    if hedef_sayi > 0 and bulunan >= hedef_sayi:
                        break
                        
                limit_val = len(aday_list)
                msg += f"👑 <b>İZOLE GETİRİ SIRALAMASI LİDERLERİ (1G-5G) TOP {limit_val}</b>\nHer günün izole getiri sıralaması toplamına göre (Düşük Puan = Momentum Lideri)\n\n"
                
                for idx, r_lider in aday_list:
                    l_kod = str(r_lider.get("Kod", "N/A")).strip()
                    l_puan = int(r_lider.get("MTF_Alpha_Score", 0))
                    
                    l_semsiye = ""
                    l_w1 = 0.0
                    l_stopaj_tag = ""
                    try:
                        if 'df_all' in locals() and df_all is not None and not df_all.empty:
                            match_all = df_all[df_all["Kod"] == l_kod]
                            if not match_all.empty:
                                l_semsiye = str(match_all.iloc[0].get("Şemsiye", "")).replace(" Şemsiye Fonu", "").strip()
                                l_w1 = float(match_all.iloc[0].get("1_hafta", 0.0))
                                if abs(l_w1) < 2.0 and l_w1 != 0.0: l_w1 *= 100.0
                                
                                if match_all.iloc[0].get("stopaj_var"):
                                    l_stopaj_tag = " (💸 %17.5 Vergi)"
                    except:
                        pass
                    
                    # Ranks
                    r1 = int(r_lider.get("1D_Rank", 0))
                    r2 = int(r_lider.get("2D_Rank", 0))
                    r3 = int(r_lider.get("3D_Rank", 0))
                    r4 = int(r_lider.get("4D_Rank", 0))
                    r5 = int(r_lider.get("5D_Rank", 0))
                    
                    # Flow TL
                    f_tl = r_lider.get("5D_Flow_TL", 0.0)
                    if pd.notna(f_tl) and f_tl != 0:
                        if abs(f_tl) >= 1_000_000:
                            flow_tl_str = f"{f_tl / 1_000_000:+.1f} Mn ₺"
                        elif abs(f_tl) >= 1_000:
                            flow_tl_str = f"{f_tl / 1_000:+.1f} Bin ₺"
                        else:
                            flow_tl_str = f"{f_tl:+.0f} ₺"
                    else:
                        flow_tl_str = "0 ₺"
                    
                    # Status / Neden
                    icon_main = "🟢"
                    if l_kod in sepet_liste:
                        elendi_str = "✅ SEÇİLDİ: Model Portföye Alındı"
                    else:
                        icon_main = "🔴"
                        reason = nedenler_dict.get(l_kod, "")
                        
                        is_eli_dep = r_lider.get("Eliminated_By_Deposit")
                        if is_eli_dep == True:
                            reason = "Mevduat Altı Kalma / Stabilite Riski 🔴"
                        elif not reason:
                            reason = "Strateji Akışı / Likidite / Kota Sınırı"
                            
                        elendi_str = f"❌ Elendi: {reason}"
                        
                    msg += f"▪️ {icon_main} <b>{l_kod}</b> ({l_semsiye}){l_stopaj_tag} ➡️ Puan: {l_puan} | 1H: %{l_w1:+.1f} ⚡\n"
                    msg += f"   ㄴ 📉 İzole: 1G:({r1}.) | 2G:({r2}.) | 3G:({r3}.) | 4G:({r4}.) | 5G:({r5}.) | Flow: {flow_tl_str} | {elendi_str}\n\n"
                    
        # ----------------------------------------
              
        # --- KELLY CRITERION MODEL PORTFÖY ÖNERİSİ HESAPLAMASI ---
        vix_val = 15.0
        try:
            live_vix = yf.Ticker("^VIX").history(period="1d")["Close"].iloc[-1]
            if pd.notna(live_vix): vix_val = float(live_vix)
        except Exception:
            # Fallback to df_all if live fetch fails (Offline mode)
            if df_all is not None and not df_all.empty and "vix_level" in df_all.columns:
                valid_vix = df_all["vix_level"].dropna()
                if not valid_vix.empty:
                    try: vix_val = float(valid_vix.iloc[-1] if len(valid_vix) > 0 else 15.0)
                    except: pass
        
        kelly_results = []
        for s_kod in sepet_liste:
            fund_data = df_all[df_all["Kod"] == s_kod]
            if not fund_data.empty:
                f_row = fund_data.iloc[0]
                # 1-HAFTALIK (1-Week) Pürüzsüz Agresif Kelly Hesaplaması
                try:
                    ret_1w = float(f_row.get("1_hafta", 0))
                    if abs(ret_1w) > 0 and abs(ret_1w) < 2.0: ret_1w *= 100.0
                except: ret_1w = 0.0
                    
                try: mdd_1w_proxy = float(f_row.get("max_drawdown_1ay_pct", -2.0)) / 2.0
                except: mdd_1w_proxy = -1.0
                
                try: z_val_temp = float(f_row.get("zskor_1ay", 0.0))
                except: z_val_temp = 0.0
                
                try: beta = float(f_row.get("beta_bist100", f_row.get("beta", 1.0)))
                except: beta = 1.0
                
                # 1-Haftalık PUMA Alpha Engine (5D_Sharpe)
                sharpe_5d = None
                if 'alpha_engine_df' in locals() and hasattr(alpha_engine_df, 'empty') and not alpha_engine_df.empty and 'Kod' in alpha_engine_df.columns:
                    m_match = alpha_engine_df[alpha_engine_df['Kod'].astype(str).str.strip() == str(s_kod).strip()]
                    if not m_match.empty and "5D_Sharpe" in m_match.columns:
                        val = m_match.iloc[0].get("5D_Sharpe")
                        if pd.notna(val) and float(val) != 0.0:
                            sharpe_5d = float(val)
                
                # 2. PROBABILITY (P) - Dinamik Kazanma Olasılığı (1 Haftalık Momentum)
                # Keskin Ayrışma İçin: %10 baz + Getirinin %12'si
                p_base = 0.10 + (0.12 * ret_1w)
                if p_base < 0.20: p_base = 0.20
                
                # Z-Skor Etkisi (Isınma Cezası)
                p_base -= (z_val_temp * 0.03)
                
                # Beta ve VIX Etkisi
                if vix_val > 25: 
                    if beta > 1.2: p_base -= 0.10 
                    elif beta < 0.5: p_base += 0.05 
                elif vix_val < 15: 
                    if beta > 1.2: p_base += 0.05 
                    
                p = max(0.1, min(0.95, p_base))
                
                # 3. PAYOFF RATIO (B) - Ödül/Risk Oranı (1 Haftalık - 5D Sharpe)
                if sharpe_5d is not None:
                    b = sharpe_5d
                else:
                    risk_free_1w = 1.0 
                    excess_return = ret_1w - risk_free_1w
                    risk_proxy = abs(mdd_1w_proxy)
                    if risk_proxy < 0.5: risk_proxy = 0.5 
                    sharpe_1w_custom = excess_return / risk_proxy
                    b = sharpe_1w_custom if sharpe_1w_custom >= 0 else 0.1
                
                # GÜMÜŞ ÖZEL İSTİSNASI:
                fon_adi_lower = str(f_row.get("fon_adi", "")).lower()
                if "gümüş" in fon_adi_lower or "silver" in fon_adi_lower or s_kod in ["GUM", "GTZ", "MJG", "KMG", "DMG", "FMG", "FPG", "GMC", "GMI", "GUK", "IOG", "YZG"]:
                    b *= 1.5
                
                w_kelly = (p * (b + 1) - 1) / b
                
                if f_row.get("likidite_dusuk"):
                    w_kelly *= 0.5
                    if w_kelly > 0.15: w_kelly = 0.15
                
                z_raw = f_row.get("zskor_1ay", 0)
                z_val = float(z_raw) if pd.notna(z_raw) else 0.0
                
                # Emtia/Altın/Gümüş/Petrol fonları bir dayanak varlığa (fiziki) bağlı olduğu için 
                # hisse senetleri gibi "şişme / aşırı ısınma" yaşamazlar. Bu yüzden onlara Z-Skor cezası ÇOK daha hafif uygulanır.
                is_commodity = False
                tam_semsiye = str(f_row.get("Şemsiye", "")).lower()
                fon_adi = str(f_row.get("fon_adi", "")).lower()
                
                if "kıymetli" in tam_semsiye or "altın" in fon_adi or "gümüş" in fon_adi or "silver" in fon_adi or "emtia" in fon_adi or s_kod == "AES":
                    is_commodity = True

                if is_commodity:
                    if z_val > 3.0: w_kelly *= 0.9  # Çok hafif ceza
                    elif z_val > 2.5: w_kelly *= 0.95
                else:
                    if z_val > 3.0: w_kelly *= 0.5  # Hisse senetlerine ağır ceza (Borsa Şişmesi)
                    elif z_val > 2.5: w_kelly *= 0.8
                
                if w_kelly < 0.1: w_kelly = 0.1
                kelly_results.append((s_kod, w_kelly))
            else:
                kelly_results.append((s_kod, 0.3))

        # Kullanıcının Kesin Talebi: "Sadece Kelly Yap" (Limitsiz, Momentum Çarpansız - Saf Kelly)
        # Portföy ağırlıkları, Hedge fonların formül tuzağına rağmen 
        # SADECE ham Sharpe ve Z-Skor üzerinden hesaplanan Kelly oranına göre dağıtılır.
        
        total_kelly = sum([w for _, w in kelly_results])
        weights = {}
        
        if total_kelly > 0:
            for k, w in kelly_results:
                weights[k] = (w / total_kelly) * 100.0
        else:
            for k in sepet_liste:
                weights[k] = 100.0 / len(sepet_liste)
                
        # Store original weights before filtering so we can display them if eliminated
        original_weights = weights.copy()
                
        # "Sadece Kelly Yap" ama Kelly %10'un altında kalanları eleyip ağırlığını diğerlerine dağıt (Eğer sepet kalabalıksa):
        # Eğer sepette zaten çok az fon varsa (örneğin 4 tane), ve hepsi taktiksel olarak önemliyse 10% barajını %5'e çek. (KULLANICI TALEBİYLE İPTAL EDİLMİŞTİR, KESİN %10)
        min_weight_threshold = 10.0
        
        while True:
            # Sadece 0'dan büyük ama threshold'dan küçük olanları bul
            altinda_kalanlar = [k for k, w in weights.items() if 0 < w < min_weight_threshold]
            if not altinda_kalanlar:
                break # Tüm fonlar ya 0 ya da >= threshold oldu, döngüden çık
                
            # Altında kalanları sıfırla
            for k in altinda_kalanlar:
                weights[k] = 0.0
                
            # Kalan fonların yeni toplam Kelly yüzdesini bul (örn: eskiden %90 idi)
            kalan_total = sum(weights.values())
            
            # Kalanları 100'e tamamlayacak şekilde orantılı olarak büyüt
            if kalan_total > 0:
                for k in weights:
                    if weights[k] > 0:
                        weights[k] = (weights[k] / kalan_total) * 100.0
            else:
                break

        msg += "\n"
        
        elendiler_str_list = []
        weight_str_list = []
        
        for k in sorted(weights.keys(), key=lambda x: weights[x], reverse=True):
            puan_str = ""
            if alpha_engine_df is not None and not alpha_engine_df.empty:
                m_match = alpha_engine_df[alpha_engine_df['Kod'] == k]
                if not m_match.empty:
                     puan = int(m_match.iloc[0].get('MTF_Alpha_Score', 0))
                     puan_str = f" [🌟 Puan: {puan}"
            
            # 1 Haftalık Getiri
            haftalik_getiri = ""
            df_k = df_all[df_all["Kod"] == k]
            if not df_k.empty:
                val = df_k.iloc[0].get("1_hafta", 0)
                try:
                    val = float(val)
                except ValueError:
                    val = 0.0
                if abs(val) < 2.0 and val != 0.0: val *= 100
                haftalik_getiri = f" | 1H: %{val:.1f}"
                
            if puan_str:
                label = f"{k}{puan_str}{haftalik_getiri}]"
            else:
                label = f"{k}"

            # Kategoriyi (Şemsiye) ekle
            k_kisa = ""
            if not df_k.empty:
                tam_semsiye = str(df_k.iloc[0].get("Şemsiye", "")).replace(" Şemsiye Fonu", "").strip()
                if "Hisse Senedi" in tam_semsiye: k_kisa = "Hisse"
                elif "Değişken" in tam_semsiye: k_kisa = "Değişken"
                elif "Kıymetli" in tam_semsiye: k_kisa = "Altın"
                elif "Serbest" in tam_semsiye: k_kisa = "Serbest"
                elif "Borçlanma" in tam_semsiye: k_kisa = "Borçlanma"
                elif "Karma" in tam_semsiye: k_kisa = "Karma"
                elif "Fon Sepeti" in tam_semsiye: k_kisa = "Fon Sepeti"
                elif "Katılım" in tam_semsiye: k_kisa = "Katılım"
                elif tam_semsiye == "nan" or not tam_semsiye: k_kisa = ""
                else: k_kisa = tam_semsiye[:8]
            
            dayanak = nedenler_dict.get(k, "Bilinmiyor")
            dayanak_str = f"   ㄴ Dayanak: {dayanak}"
            if k_kisa:
                dayanak_str += f" ({k_kisa})"
            
            if weights[k] == 0.0:
                raw_w = original_weights.get(k, 0.0)
                elendiler_str_list.append(f"▪️ %{raw_w:.1f} {label}\n{dayanak_str}")
            else:
                weight_str_list.append(f"%{weights[k]:.1f} {label}\n{dayanak_str}")
                
        weight_str = "\n".join(weight_str_list)
        tahsisat_msg = f"<i>{header_info}</i>\n"
        tahsisat_msg += f"💼 <b>ALİ'NİN MODEL PORTFÖY TERCİHLERİ ({len([k for k, w in weights.items() if w > 0])} FON)</b>\n"
        tahsisat_msg += f"⚖️ <b>Ali'nin Tahsisat Planı (Hangi Fona % Kaç Eklenecek?):</b>\n"
        tahsisat_msg += f"<i>{weight_str}</i>\n"
        num_selected = len([k for k, w in weights.items() if w > 0])
        tahsisat_msg += f"\n📖 <b>Neden Sadece {num_selected} Fon?</b> Modern portföy teorisinde (ve Kelly Kriteri optimizasyonunda) piyasayı yenmenin ideali 3-4 odaklanmış fondur. 1-2 fon aşırı risk yaratırken, 5 ve üzeri fon aşırı çeşitlendirme ('diworsification') yaparak getiriyi törpüleyip sıradan bir endeks getirisine hapseder. PUMA Motoru, maksimum momentumu yakalamak için sermayeyi elit hedeflere odaklar.\n"
        
        if elendiler_str_list:
            tahsisat_msg += f"\n🚫 Kelly Analitiği Tarafından Ağırlığı Düşük Bulunup Elenenler (%10'dan az):\n" + "\n".join(elendiler_str_list) + "\n\n"
        else:
            tahsisat_msg += "\n"
            
        # Sadece ağırlığı 0'dan büyük olan, portföye seçilmiş fonları listede tut:
        sepet_liste = [k for k in sepet_liste if weights.get(k, 0) > 0]
        
        old_msg = msg
        msg = ""
            
        for i, kod in enumerate(sepet_liste):
            r = df_all[df_all["Kod"] == kod]
            if r.empty:
                continue
            r = r.iloc[0]
            
            semsiye = r.get("Şemsiye")
            ad = semsiye if pd.notna(semsiye) else "Bilinmiyor"
            stopaj_tag = " ⚡ Stopaj Hesaplanmış Getiri" if r.get("stopaj_var") else ""
            dt_str = datetime.now().strftime('%d.%m.%Y')
            dayanak_str = nedenler_dict.get(kod, "Bilinmiyor")
            
            stopaj_tag = " (💸 17.5% Vergi)" if r.get("stopaj_var") else ""
            msg += f"\n🔹 <b>{kod}</b> [{ad[:15].strip()} - {dayanak_str}] {stopaj_tag}\n"
            
            # Alpha Verileri ile Heikin Puanı ve 1G-5G Günlük Akışlar
            g_str = "Veri Yok"
            f_str = "Veri Yok"
            r_genel_str = "? / ?"
            r_tur_str = "? / ?"
            
            if not alpha_engine_df.empty:
                # Add safe stripping to guarantee matching
                safe_kod = str(kod).strip()
                m_row = alpha_engine_df[alpha_engine_df['Kod'].astype(str).str.strip() == safe_kod]
                
                if not m_row.empty:
                    a_1d = m_row.iloc[0].get('1D_Ret', 0.0)
                    a_2d = m_row.iloc[0].get('2D_Ret', 0.0)
                    a_3d = m_row.iloc[0].get('3D_Ret', 0.0)
                    a_4d = m_row.iloc[0].get('4D_Ret', 0.0)
                    a_5d = m_row.iloc[0].get('5D_Ret', 0.0)
                    a_val = m_row.iloc[0].get('MTF_Alpha_Score', 0.0)
                    a_ema = m_row.iloc[0].get('EMA_Dist', 0.0)
                    
                    f_1d = m_row.iloc[0].get('1D_Flow', 0.0)
                    f_2d = m_row.iloc[0].get('2D_Flow', 0.0)
                    f_3d = m_row.iloc[0].get('3D_Flow', 0.0)
                    f_4d = m_row.iloc[0].get('4D_Flow', 0.0)
                    f_5d = m_row.iloc[0].get('5D_Flow', 0.0)
                    
                    r_1d = int(m_row.iloc[0].get('1D_Rank', 0))
                    r_2d = int(m_row.iloc[0].get('2D_Rank', 0))
                    r_3d = int(m_row.iloc[0].get('3D_Rank', 0))
                    r_4d = int(m_row.iloc[0].get('4D_Rank', 0))
                    r_5d = int(m_row.iloc[0].get('5D_Rank', 0))
                    tot = int(m_row.iloc[0].get('Total_Funds', 982))
                    
                    fire = "🔥" if a_ema > 3.0 else "⚡" if a_ema > 0 else "❄️"
                    
                    # 1G-5G Getiri Formatı
                    g_str = f"1G: %{a_1d:.2f} | 2G: %{a_2d:.2f} | 3G: %{a_3d:.2f} | 4G: %{a_4d:.2f} | 5G: %{a_5d:.2f}"
                    
                    ema_puan_str = f"🔱 Puan: {int(a_val)} (İzole 1G'den 5G'ye Sıra Toplamı) {fire}"
                    
                    def fmt_flow_pct(val):
                        if pd.isna(val) or val == "–" or str(val).strip() == "": return "N/A"
                        try:
                            f = float(val)
                            return f"%{f:+.1f}"
                        except:
                            return "N/A"
                            
                    f1 = fmt_flow_pct(f_1d)
                    f2 = fmt_flow_pct(f_2d)
                    f3 = fmt_flow_pct(f_3d)
                    f4 = fmt_flow_pct(f_4d)
                    fw = fmt_flow_pct(f_5d)
                    
                    flow_parts = []
                    if f1 != "N/A": flow_parts.append(f"1G: {f1}")
                    if f2 != "N/A": flow_parts.append(f"2G: {f2}")
                    if f3 != "N/A": flow_parts.append(f"3G: {f3}")
                    if f4 != "N/A": flow_parts.append(f"4G: {f4}")
                    if fw != "N/A": flow_parts.append(f"5G: {fw}")
                    
                    if flow_parts:
                        f_str = " | ".join(flow_parts)
                    else:
                        f_str = "(Günlük veri klasörde yok, analiz salt getiri üzerinden yapıldı)"
                    
                    r_genel_str = f"1G: {r_1d}/{tot} | 2G: {r_2d}/{tot} | 3G: {r_3d}/{tot} | 4G: {r_4d}/{tot} | 5G: {r_5d}/{tot}" 
                else:
                    alt_score = r.get("rank_score_w1_m1", "N/A")
                    if pd.notna(alt_score) and alt_score != "N/A":
                        msg += f"🔱 Karma Oran Puanı: {float(alt_score):.2f} ⚡ (Makro Dışı)\n"
                    else:
                        ema_puan_str = f"🔱 Puan: Veri Yok (Makro Kıyas Dışı)"
                    
                    g1 = float(r.get("getiri_1g", 0.0) or 0.0)
                    gh = float(r.get("getiri_1h", 0.0) or 0.0)
                    ga = float(r.get("getiri_1a", 0.0) or 0.0)
                    g_str = f"1G:%{g1:+.1f} | 1H:%{gh:+.1f} | 1A:%{ga:+.1f}"
                    f_str = f"Kısa vadeli hacim izlenemedi (Tefas veri havuzu dışı)"
            else:
                alt_score = r.get("rank_score_w1_m1", "N/A")
                if pd.notna(alt_score) and alt_score != "N/A":
                    msg += f"🔱 Karma Oran Puanı: {float(alt_score):.2f} ⚡ (Makro Dışı)\n"
                else:
                    ema_puan_str = f"🔱 Puan: Veri Yok (Makro Kıyas Dışı)"
                
                g1 = float(r.get("getiri_1g", 0.0) or 0.0)
                gh = float(r.get("getiri_1h", 0.0) or 0.0)
                ga = float(r.get("getiri_1a", 0.0) or 0.0)
                g_str = f"1G:%{g1:+.1f} | 1H:%{gh:+.1f} | 1A:%{ga:+.1f}"
                f_str = f"Kısa vadeli hacim izlenemedi (Tefas veri havuzu dışı)"
            # YENİ SIRA: EMA Puanı ve Getiri Oranları tek satırda birleştirilecek, hemen altına Mevduat kıyası gelecek.
            # FlowRatio (Akıllı Para / Sermaye Akışı)
            flow = r.get("FlowRatio")
            if pd.notna(flow) and str(flow).strip() != "" and str(flow).lower() != "nan" and flow != "–":
                try:
                    f_val = float(flow)
                    if abs(f_val) < 0.05: f_val = 0.0 # Prevent '-0.0' formatting
                    if f_val > 5.0: flow_icon = "🟩 Güçlü Giriş"
                    elif f_val > 1.0: flow_icon = "🟢 Giriş"
                    elif f_val > -1.0: flow_icon = "🟡 Nötr"
                    elif f_val > -5.0: flow_icon = "🔴 Çıkış"
                    else: flow_icon = "🟥 Güçlü Çıkış"
                    flow_final_str = f"{flow_icon} %{f_val:+.1f}"
                except: flow_final_str = "🟡 N/A"
            else: flow_final_str = "🟡 N/A"

            puan_baslik = ema_puan_str if "ema_puan_str" in locals() else f"🔱 Puan: Veri Yok"
            msg += f"   ㄴ {puan_baslik} | 🖥 Flow: {flow_final_str}\n"
            
            # Genel Total & Tür Total Standardizasyonu (Format bozulmasını önlemek için sabitliyoruz)
            _genel_total = len(df_all)
            
            # Dinamik 'Kendi Türü' (Peer) Kümesi Hesaplama (Şemsiye Yanılgılarını Gidermesi İçin)
            _fon_adi_low = str(r.get("fon_adi", "")).lower()
            semsiye_str = str(semsiye)
            peer_mask = (df_all["Şemsiye"] == semsiye) # Default
            
            # Kullanıcının Excel listelerini oku
            def get_whitelist(filename):
                p = os.path.join(BASE_DIR, filename)
                if os.path.exists(p):
                    try: return pd.read_excel(p).iloc[:, 0].dropna().astype(str).str.strip().tolist()
                    except: pass
                return []
            
            a_list = get_whitelist("altınfonları.xlsx")
            g_list = get_whitelist("gümüşfonları.xlsx")
            e_list = get_whitelist("emtiafonları.xlsx")
            t_list = get_whitelist("tarımfonları.xlsx")
            
            if kod in a_list:
                peer_mask = df_all['Kod'].isin(a_list)
            elif kod in g_list:
                peer_mask = df_all['Kod'].isin(g_list)
            elif kod in e_list:
                peer_mask = df_all['Kod'].isin(e_list)
            elif kod in t_list:
                peer_mask = df_all['Kod'].isin(t_list)
            elif "altın" in _fon_adi_low or "gold" in _fon_adi_low or "kıymetli" in semsiye_str.lower():
                peer_mask = df_all['Şemsiye'].str.contains('Kıymetli Madenler', case=False, na=False) | df_all['fon_adi'].str.contains('Altın|Gold', case=False, na=False)
            elif "gümüş" in _fon_adi_low or "silver" in _fon_adi_low or kod in ["GUM", "GTZ", "MJG", "KMG", "DMG", "FMG", "FPG", "GMC", "GMI", "GUK", "IOG", "YZG"]:
                peer_mask = df_all['fon_adi'].str.contains('Gümüş|Silver', case=False, na=False)
            elif "emtia" in _fon_adi_low or kod == "AES":
                peer_mask = df_all['fon_adi'].str.contains('Emtia', case=False, na=False) | (df_all['Kod'] == 'AES')
            elif "tarım" in _fon_adi_low or "gıda" in _fon_adi_low or kod == "OVD":
                peer_mask = df_all['fon_adi'].str.contains('Tarım|Gıda', case=False, na=False) | (df_all['Kod'] == 'OVD')
            
            df_peer = df_all[peer_mask]
            _tur_total = len(df_peer)
            
            # Kendi Türünde (Peer) Günlük Sıraları Hesapla
            if not alpha_engine_df.empty and not df_peer.empty:
                peer_codes = df_peer["Kod"].tolist()
                df_alpha_peer = alpha_engine_df[alpha_engine_df["Kod"].isin(peer_codes)].copy()
                if not df_alpha_peer.empty and kod in df_alpha_peer["Kod"].values:
                    pTot = len(df_alpha_peer)
                    pr1 = int(df_alpha_peer["1D_Ret"].rank(ascending=False, method="min")[df_alpha_peer["Kod"] == kod].iloc[0])
                    pr2 = int(df_alpha_peer["2D_Ret"].rank(ascending=False, method="min")[df_alpha_peer["Kod"] == kod].iloc[0])
                    pr3 = int(df_alpha_peer["3D_Ret"].rank(ascending=False, method="min")[df_alpha_peer["Kod"] == kod].iloc[0])
                    pr4 = int(df_alpha_peer["4D_Ret"].rank(ascending=False, method="min")[df_alpha_peer["Kod"] == kod].iloc[0])
                    pr5 = int(df_alpha_peer["5D_Ret"].rank(ascending=False, method="min")[df_alpha_peer["Kod"] == kod].iloc[0])
                    r_tur_str = f"1G: {pr1}/{pTot} | 2G: {pr2}/{pTot} | 3G: {pr3}/{pTot} | 4G: {pr4}/{pTot} | 5G: {pr5}/{pTot}"

            msg += f"📈 <b>İzole Matrix:</b> {g_str}\n"
            msg += f"   ㄴ 🥇 Sıra (Genel): {r_genel_str}\n"
            msg += f"   ㄴ 🥇 Sıra (Türü):  {r_tur_str}\n"
            msg += f"   ㄴ 🌊 Para Akışı:   {f_str}\n"
            if "alfa_h" in locals(): msg += f"   ㄴ ⚖️ Kıyas (Haftalık %1.0): %{sign_h}{alfa_h:.2f} {a_icon_h}"
            if "alfa_a" in locals(): msg += f" | (Aylık %4.0): %{sign_a}{alfa_a:.2f} {a_icon_a}"
            msg += "\n"
            # Sharpe
            s_raw = r.get("sharpe_orani")
            sharpe_label_prefix = "Sharpe"
            
            if not alpha_engine_df.empty:
                safe_kod = str(kod).strip()
                m_row_alpha = alpha_engine_df[alpha_engine_df['Kod'].astype(str).str.strip() == safe_kod]
                if not m_row_alpha.empty and "5D_Sharpe" in m_row_alpha.columns:
                    val = m_row_alpha.iloc[0].get("5D_Sharpe")
                    if pd.notna(val) and float(val) != 0.0:
                        s_raw = float(val)
                        sharpe_label_prefix = "5G Sharpe"
            
            if pd.notna(s_raw) and str(s_raw) != "0.0":
                sharpe = float(s_raw)
                s_icon = "⚪"; s_label = "Zayıf Verim"
                if sharpe < 0: s_icon = "🔴"; s_label = "Kötü Verim"
                elif sharpe > 3.0: s_icon = "🔥"; s_label = "Muazzam Verim"
                elif sharpe > 2.0: s_icon = "🟢"; s_label = "Güçlü Verim"
                elif sharpe > 1.0: s_icon = "🔸"; s_label = "İyi Verim"
                sharpe_str = f"{sharpe:.2f} ({s_label}) {s_icon}"
            else:
                sharpe_str = "Veri Bekleniyor"

            # Beta
            b_raw = r.get("beta_bist100", r.get("beta"))
            is_hisse = "hisse" in str(r.get("Şemsiye", "")).lower()
            if pd.notna(b_raw) and str(b_raw) != "0.0":
                beta = float(b_raw)
                if beta > 1.2: b_label = "Agresif"
                elif beta > 0.8: b_label = "Piyasa Riski (Defansif Değil!)" if is_hisse else "Yüksek"
                elif beta > 0.3: b_label = "Defansif"
                elif beta > -0.2: b_label = "Nötr (Piyasadan Bağımsız)"
                else: b_label = "Ters Yön (Hedge Sinyali)"
                beta_str = f"{beta:.2f} ({b_label})"
            else:
                beta_str = "Hesaplanamadı"

            msg += f"📊 <b>Risk & Makro Analizi:</b>\n"
            
            # Makro Korelasyon (Dinamik Enjeksiyon)
            corr_data = calculate_macro_correlation(kod, r.get("Şemsiye", ""))
            if corr_data:
                corr_val, b_sym = corr_data
                b_name_map = {
                    "XU100.IS": "BİST100", "XBANK.IS": "BIST-Banka", 
                    "XBLSM.IS": "BIST-Bilişim", "XGMYO.IS": "BIST-GMYO",
                    "XUSIN.IS": "BIST-Sınai", "XTCRT.IS": "BIST-Ticaret",
                    "BZ=F": "Petrol(Brent)", "CL=F": "Petrol(WTI)", 
                    "GC=F": "Altın", "SI=F": "Gümüş", 
                    "DBC": "Emtia(Geniş)", "^IXIC": "Nasdaq", "^GSPC": "S&P500"
                }
                b_name = b_name_map.get(b_sym, str(b_sym).replace(".IS", ""))
                if pd.notna(corr_val) and not pd.isna(corr_val):
                    c_pct = corr_val * 100
                    c_icon = "🟢" if c_pct > 70 else ("🟡" if c_pct > 40 else "🔴 Zayıf/Zıt")
                    msg += f"   ㄴ 🎯 Uyum: %{c_pct:.1f} Korelasyon ({b_name} vs {kod}) {c_icon}\n"
                    
            msg += f"   ㄴ ⚖️ Verim: {sharpe_label_prefix}: {sharpe_str} | Beta: {beta_str}\n"

            # Max DD
            mdd = get_scaled_value(r.get("max_drawdown_1ay_pct", 0))
            if mdd < 0:
                risk_level = " 🔴 (Yüksek)" if mdd < -5.0 else " 🟡 (Orta)" if mdd < -2.5 else " 🟢 (Düşük)"
                mdd_str = f"| MaxDD: %{mdd:.2f}{risk_level}"
            else:
                mdd_str = ""

            # Fiyat & EMA
            fiyat = r.get("fiyat")
            ema5 = r.get("ema_5")
            if pd.notna(fiyat) and pd.notna(ema5):
                 f_float = float(fiyat)
                 e_float = float(ema5)
                 durum = "🟢 Üzerinde" if f_float >= e_float else "🔴 Altında - DİKKAT"
                 msg += f"▪️ Fiyat Analizi: Güncel {f_float:.4f} ₺ | EMA5 Sınırı {e_float:.4f} ₺ ({durum})\n"
            elif pd.notna(fiyat):
                 msg += f"▪️ Fiyat Analizi: Güncel {float(fiyat):.4f} ₺\n"

            # İzah / Neden
            izah = nedenler_dict.get(kod, "")
            
            # Fiyat Isınması Puanı (Z-Skor)
            z_raw = r.get("zskor_1ay")
            
            # Emtia / Altın kontrolü
            is_commodity = False
            tam_semsiye = str(r.get("Şemsiye", "")).lower()
            fon_adi = str(r.get("fon_adi", "")).lower()
            if "kıymetli" in tam_semsiye or "altın" in fon_adi or "gümüş" in fon_adi or "silver" in fon_adi or "emtia" in fon_adi or kod == "AES":
                is_commodity = True
                
            if pd.notna(z_raw) and str(z_raw) != "0.0":
                z_float = float(z_raw)
                if is_commodity:
                    z_icon = "🟢 Güçlü Trend (Fiziki Varlık)" if z_float > 2.5 else "🟡 Isınıyor" if z_float > 1.5 else "🟢 Normal/Soğuk"
                else:
                    z_icon = "🔴 Aşırı Isınmış (Şişkin)" if z_float > 2.5 else "🟡 Isınıyor" if z_float > 1.5 else "🟢 Normal/Soğuk"
                msg += f"   ㄴ 🌡 Isınma: Z-Skor {z_float:.2f} {z_icon} {mdd_str}\n"
            else:
                msg += f"   ㄴ 🌡 Isınma: (Hesaplanamadı) {mdd_str}\n"
            
            # Aksiyon Planı
            izah = ""
            raw_reason = r.get("karar_ozeti")
            if pd.notna(raw_reason) and str(raw_reason).lower() != "nan":
                 reason_str = str(raw_reason).strip()
                 if "Haftalık delta" not in reason_str:
                     if " | " in reason_str and reason_str.startswith("["):
                         reason_str = reason_str.split(" | ", 1)[-1]
                     izah = reason_str
                 if izah.startswith("ㄴ"): izah = izah[1:].strip()

            z_raw = r.get("zskor_1ay")
            z_float = float(z_raw) if pd.notna(z_raw) and str(z_raw) != "0.0" else 0.0

            if not is_commodity:
                if z_float > 2.7:
                     izah += " ⚠️ (Aşırı Isınma: Kâr Al Düşün)"
                elif z_float > 1.8 and flow != "–" and pd.notna(flow) and float(flow) < 0.80:
                     izah += " ⚠️ (Zayıf Giriş: Kademeli Al)"
            else:
                if z_float <= 2.5 and z_float > 1.8 and flow != "–" and pd.notna(flow) and float(flow) < 0.80:
                     izah += " ⚠️ (Zayıf Giriş: Kademeli Al)"

            if ", Z<2.5 &" in izah:
                 izah = izah.replace(", Z<2.5 &", " ve")
            elif "Z<2.5 &" in izah:
                 izah = izah.replace("Z<2.5 &", "ve")
            elif "Z<2.5" in izah:
                 izah = izah.replace("Z<2.5", "")

            aksiyon = izah.strip()
            if "take profit" not in aksiyon.lower() and "kar" not in aksiyon.lower():
                if z_float > 2.7 and not is_commodity:
                     aksiyon = f"🟡 KÂR AL (TAKE PROFIT): Fon 'Aşırı Isınma' bölgesinde. Kademeli kâr satışı mantıklıdır."
                     if z_float > 4.2:
                          aksiyon = f"🔴 KRİTİK ISINMA: Fiyat aşırı şişmiş durumda! Kâr realizasyonu (satış) zorunludur."
                elif z_float >= 2.5 and is_commodity:
                     aksiyon = f"🟢 GÜÇLÜ TREND: Dayanak varlık rallysi devam ediyor. Pozisyon korunabilir."

            if aksiyon:
                msg += f"▪️ Aksiyon Planı: {aksiyon}\n"
                
            if is_commodity:
                msg += f"⚠️ <b>ALİ'NİN NOTU:</b> Emtia fonları (WTI, Petrol vb.) bu dönemde yatırımdan uzaktır ve Ali tarafından çok önerilmemektedir. Bu cephedeki nakit/risk payı, şu aşamada Kripto tarafında işlem açılarak değerlendirilmektedir (Tüm yatırımcılara duyurulur).\n"
            
            # AES İçin Özel Petro-Hisse Eklentisi
            if kod == "AES" and macro_state:
                oil_stocks = []
                for s_id, s_name in [("TUPRS.IS", "Tüpraş"), ("PETKM.IS", "Petkim")]:
                    if s_id in macro_state:
                        dt = macro_state[s_id]
                        sy = "AL" if dt.get("sinyal", "SAT").upper() in ["AL", "LONG", "BUY"] else ("BEKLE 🟡" if "BEKLE" in dt.get("sinyal", "").upper() else "SAT")
                        wb = "🟩" if dt.get("ha_weekly") == "Green" else ("🟥" if dt.get("ha_weekly") == "Red" else "")
                        d1b = "🟩" if dt.get("ha_daily_1") == "Green" else ("🟥" if dt.get("ha_daily_1") == "Red" else "")
                        d2b = "🟩" if dt.get("ha_daily_2") == "Green" else ("🟥" if dt.get("ha_daily_2") == "Red" else "")
                        bx = f" {wb} ({d2b}{d1b})" if wb and d1b else ""
                        
                        getiri_1h = dt.get("getiri_1h", 0.0)
                        getiri_1g = dt.get("getiri", 0.0)
                        getiri_str = ""
                        if pd.notna(getiri_1h) and pd.notna(getiri_1g):
                            getiri_str = f" (1H:%{getiri_1h:+.1f} | 1G:%{getiri_1g:+.1f})"
                            
                        # Calculate short-term correlation with Oil (BZ=F)
                        corr_str = ""
                        try:
                            yf_stock = yf.download(s_id, period="1mo", progress=False)["Close"]
                            yf_oil = yf.download("BZ=F", period="1mo", progress=False)["Close"]
                            # handle multiindex for newer yfinance
                            if isinstance(yf_stock, pd.DataFrame): yf_stock = yf_stock.iloc[:, 0]
                            if isinstance(yf_oil, pd.DataFrame): yf_oil = yf_oil.iloc[:, 0]
                            
                            df_corr = pd.concat([yf_stock, yf_oil], axis=1).dropna().pct_change().dropna()
                            if len(df_corr) > 5:
                                corr = df_corr.iloc[:, 0].corr(df_corr.iloc[:, 1])
                                c_pct = corr * 100
                                c_icon = "🟢 (Güçlü)" if c_pct > 70 else ("🟡 (Orta)" if c_pct > 40 else "🔴 (Koptu)")
                                corr_str = f" | Petrol Uyum: %{c_pct:.1f} {c_icon}"
                        except:
                            pass
                            
                        oil_stocks.append(f"   • {s_name}{getiri_str}{bx}: {sy}{corr_str}")
                
                if oil_stocks:
                    msg += f"▪️ 🏭 Petro-Hisse Analizi (Heikin Ashi):\n" + "\n".join(oil_stocks)
            
            msg += "\n"
            
        secim_detay_msg = msg
        msg = old_msg
        

        # (Kullanıcı isteğiyle İZOLE GETİRİ / MTF ALPHA LİDERLERİ listesi ana rapordan kaldırıldı)
        
        # Sadece temiz bir VIX & Sentiment özeti ile bitir
        v_sentiment = "Sakin" if vix_val < 20 else ("Nötr / Kâr Satışı" if vix_val < 30 else "Panik / Korku")
        msg += "⚖️ Piyasa Radarı: " + str(vix_val)[:4] + " (ABD/Global) | " + v_sentiment + " (Not: BİST ayrışabilir)\n"
        
        if 'secim_detay_msg' in locals() and secim_detay_msg:
             msg += f"\n{secim_detay_msg}"
        if 'tahsisat_msg' in locals() and tahsisat_msg:
             msg += f"\n{tahsisat_msg}"

        # Son kısımdaki fazladan boşluğu al ve butonlu gönder
        msg = msg.strip()
        
    except Exception as e:
        print(f"Telegram mesajı oluşturulurken hata oluştu: {e}")
        return
        
    if HEIKIN_ASHI_BOT_TOKEN == "YENI_BOT_TOKEN_BURAYA_GELECEK":
        print("\n--- OLUŞTURULAN MESAJ (ÖNİZLEME) ---\n" + msg + "\n-------------------------------------\n")
        print("Telegram gönderimi İPTAL EDİLDİ: 'HEIKIN_ASHI_BOT_TOKEN' ayarlanmamış. Lütfen heikin_ashi_run.sh içine yeni tokenınızı girin.")
        return

    print("\n--- OLUŞTURULAN MESAJ (ÖNİZLEME) ---\n" + msg + "\n-------------------------------------\n")

    try:
        url = f"https://api.telegram.org/bot{HEIKIN_ASHI_BOT_TOKEN}/sendMessage"
        
        # Temp loading mesajını silme işlemi
        temp_file = os.path.join(os.path.dirname(__file__), "..", "temp_heikin_msg_id.txt")
        if os.path.exists(temp_file):
            try:
                with open(temp_file, "r") as f:
                    content = f.read().strip()
                if "," in content:
                    cid, mid = content.split(",", 1)
                    resp = requests.post(
                        f"https://api.telegram.org/bot{HEIKIN_ASHI_BOT_TOKEN}/deleteMessage",
                        json={"chat_id": cid, "message_id": int(mid)},
                        timeout=5
                    )
                    if resp.status_code != 200:
                        print(f"Loading mesajı silinemedi, API Yanıtı: {resp.text}")
                os.remove(temp_file)
            except Exception as e:
                import traceback
                print(f"Loading mesajı silinirken hata oluştu: {e}")
                traceback.print_exc()
        
        # Universal Telegram Message Splitter (Max 4000 chars per bubble)
        msgs = []
        if len(msg) <= 4000:
            msgs = [msg]
        else:
            # Belirli ayırıcılarla güvenli bölme (önce boş satırlar, sonra madde işaretleri)
            import re
            chunks = re.split(r'(?=\n\n|\n▪️)', msg)
            current_msg = ""
            for chunk in chunks:
                if len(current_msg) + len(chunk) < 4000:
                    current_msg += chunk
                else:
                    if current_msg:
                        msgs.append(current_msg.strip() + '\n\n. . .')
                    current_msg = '. . .\n\n' + chunk.lstrip('\n')
            if current_msg:
                msgs.append(current_msg.strip())
        
        for i, m in enumerate(msgs):
            try:
                print("\n=== TELEGRAM MESAJ_PARÇASI ===")
                try:
                    print(m)
                except UnicodeEncodeError:
                    print("[UNICODE ERROR] Bu parça yazdırılamadı ancak API'ye gönderiliyor.")
                print("==============================\n")
                
                payload = {
                    "chat_id": HEIKIN_ASHI_CHAT_ID,
                    "text": m,
                    "parse_mode": "HTML"
                }
            except Exception as e_inner:
                print(f"Parça {i} hazırlanırken hata: {e_inner}")
            
            # İsteğe bağlı inline buton kaldırıldı, kalıcı ReplyKeyboard kullanılacak
            pass
        
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code != 200:
                print(f"Telegram API Reddi ({resp.status_code}): {resp.text}")
            else:
                print("Telegram'a mesaj başarıyla gönderildi.")
            
    except Exception as e:
        print(f"Telegram Gönderim Hatası: {e}")
        print("Telegram gönderimi İPTAL EDİLDİ: 'HEIKIN_ASHI_BOT_TOKEN' ayarlanmamış. Lütfen heikin_ashi_run.sh içine yeni tokenınızı girin.")
        return

def select_top_funds():
    """
    Kıdemli Portföy Yöneticisi Mantığı ile Heikin Ashi onaylı TÜM güçlü fonları seçer.
    Local Heikin Ashi AL veren sektörleri MAKRO FİLTRE olarak kullanır.
    Gerisi tamamen telegram_bot'un orijinal Kripto/Akıllı Para/Z-Skor mantığıyla aynıdır.
    """
    # Loading ekranı için statü
    status_file = os.path.join(BASE_DIR, "temp_heikin_status.txt")
    try:
        with open(status_file, "w") as f: f.write("⏳ [%85] PUMA Filtre: Otonom Zeka Seçimleri Değerlendiriyor...")
    except: pass

    print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Fon Seçici Motoru Başlatıldı...")
    
    # 1. Macro state oku
    macro_state = load_json(MACRO_STATE_FILE)
    if not macro_state:
        print("Uyarı: macro_state.json boş. Yalnızca salt performansa göre seçim yapılacak.")
        
    allowed_umbrellas = []
    active_symbols = []
    
    # "AL" sinyali olanları bul
    for symbol, data in macro_state.items():
        if data.get("sinyal", "").upper() in ["AL", "LONG", "BUY"]:
            active_symbols.append(symbol)
            if symbol in UMBRELLA_MAP:
                allowed_umbrellas.extend(UMBRELLA_MAP[symbol])
                
    # EĞER HİÇ "AL" SİNYALİ YOKSA: "BEKLE" olan ama Haftalık Trendi Pozitif (Yeşil) olanları kurtarma filtresi yap
    if not allowed_umbrellas:
        for symbol, data in macro_state.items():
            sinyal_text = data.get("sinyal", "").upper()
            if ("BEKLE" in sinyal_text or "NÖTR" in sinyal_text) and data.get("ha_weekly", "") == "Green":
                active_symbols.append(symbol)
                if symbol in UMBRELLA_MAP:
                    allowed_umbrellas.extend(UMBRELLA_MAP[symbol])
                
    allowed_umbrellas = list(set(allowed_umbrellas))
    
    if allowed_umbrellas:
         print(f"✅ MAKRO TREND FİLTRESİ AKTİF: Piyasada {', '.join(active_symbols)} yönünde güç var. Bütçe bu varlık sınıflarına yönlendiriliyor.")
    else:
         print("🛡 MAKRO TREND FİLTRESİ: Tüm ana varlıklarda RİSK görünümü hakim. Savunma pozisyonu önerilir.")
         
    # 2. Excel Verisini Yükle
    fund_data_tuple = load_fund_data()
    if isinstance(fund_data_tuple, tuple) and len(fund_data_tuple) == 3:
        df, data_age_hours, data_date_str = fund_data_tuple
    else:
        df = fund_data_tuple
        data_age_hours = 0.0
        data_date_str = "Bilinmiyor"
        
    if df.empty:
        return
        
    # ------------------- GLOBAL EXCLUSION LIST -------------------
    # Para Piyasası / Sığ Serbest vb. sadece nakit parkı olan fonları TÜM
    # listelerden (Model, EMA Liderleri, Yakın Takip vs.) çıkarmak için:
    GLOBAL_EXCLUDES = ['ODN', 'IDO', 'FPZ', 'BIP', 'GSG', 'HNS', 'NSD', 'FTM', 'HDK', 'ZPA', 'BRZ', 'TJT', 'OJU', 'KNC', 'KKE', 'UAP', 'FS5', 'FDE', 'TLT', 'ZBJ', 'GUC', 'MPN', 'MPL', 'FJN', 'KPR', 'KBZ', 'DCV', 'GAV', 'YPL', 'MKL', 'PYB', 'IFD', 'HDV', 'GAG', 'ZPR', 'DUD', 'YVD', 'TP2', 'JUP', 'PTS', 'UHL', 'AES', 'ROD', 'HGC', 'ILH', 'SPP', 'IIN', 'LHP', 'OUN', 'ISR', 'PKR', 'RPS', 'AL7', 'YBH', 'DVI', 'GVD', 'ZLG', 'DCN', 'TB9', 'DA1', 'DOS', 'PUV', 'YOZ', 'PPT', 'GCI', 'YPN', 'YP2', 'NHT', 'KVA', 'IMT', 'GPM', 'YP4', 'RRA', 'DSD', 'IOV', 'DVC', 'PPE', 'EBS', 'SBS', 'RYU', 'KVR', 'IMG', 'ZCC', 'KDV', 'CJD', 'KRS', 'ZNF', 'ICN', 'IDL', 'IOP', 'PPG', 'ONB', 'GVC', 'NLC', 'CJH', 'AJK', 'KSK', 'DSV', 'YPU', 'NIS', 'ILP', 'DPI', 'YMD', 'HYU', 'DOL', 'LET', 'ZJH', 'GEZ', 'MT2', 'KDZ', 'DAS', 'IRE', 'GOP', 'TLU', 'SAP', 'FSP', 'ZK2', 'OGV', 'TMM', 'OUD', 'GFB', 'SKS', 'GBP', 'CGD', 'PTP', 'GPH', 'IMY', 'DP9', 'LPH', 'OFB', 'ZJT', 'AI1', 'ZTF', 'YOS', 'IAU', 'OBN', 'TDP', 'ICS', 'DDE', 'KKL', 'ONK', 'DAC', 'SER', 'ITV', 'NBZ', 'RBI', 'PAL', 'BCC', 'AL6', 'UFH', 'HAT', 'IV6', 'GCZ', 'GNP', 'PTL', 'OPJ', 'BFO', 'YVF', 'GPA', 'DNU', 'NRG', 'DKA', 'DAV', 'ZA2', 'CYD', 'KDS', 'AHN', 'PTE', 'FJM', 'LHM', 'DZP', 'GCA', 'KOZ', 'PRV', 'OND', 'MPI', 'PJP', 'NKL', 'DL2', 'DRD', 'OAB', 'FKV', 'INR', 'GPN', 'AC3', 'NVK', 'THO', 'CEY', 'DCP', 'DIP', 'DP2', 'BTY', 'DIM', 'MT1', 'IUZ', 'KNZ', 'GJD', 'HVV', 'KKB', 'URC', 'GAJ', 'URM', 'DP8', 'DPN', 'FSK', 'DPZ', 'YDL', 'HEH', 'DP5', 'FYH', 'TLV', 'YUD', 'AJE', 'GMP', 'DKP', 'BAL', 'ONF', 'DTV', 'FFF', 'BRG', 'GZD', 'MJE', 'PKT', 'PPJ', 'KIE', 'OJY', 'ZP7', 'FHZ', 'NTO', 'BTP', 'YZF', 'DNP', 'PLS', 'OUY', 'NOI', 'BTJ', 'IFV', 'SSN', 'OMC', 'YPD', 'SPA', 'IZE', 'CTV', 'KAV', 'YUK', 'GGN', 'CBN', 'BSD', 'PIP', 'ZKK', 'TNB', 'PAP', 'CVD', 'ZBZ', 'GDP', 'OTZ', 'AC4', 'PJL', 'TIP', 'YVO', 'SAR', 'AIR', 'PLR', 'KIH', 'CTF', 'HFV', 'IUA', 'DNL', 'IUN', 'RRP', 'HB2', 'YJA', 'CJG', 'KPI', 'HTF', 'AS1', 'AJN', 'UCP', 'DOD', 'ZDK', 'GNL', 'RCL', 'EES', 'TTS', 'KNT', 'NZT', 'ZAY', 'KLI', 'AJ1', 'NVB', 'AUV', 'SYR', 'FFO', 'GFY', 'HML', 'GFD', 'ZPH', 'UPP', 'KDL', 'BRC', 'IOL', 'IVS', 'OUR', 'PPI', 'DZM', 'GOF', 'URG', 'PAU', 'RYB', 'YSL', 'DCB', 'YPI', 'RPX', 'KVK', 'PTG', 'IZY', 'MPE', 'KPD', 'PBS', 'ZP1', 'SPN', 'GFI', 'KSV', 'DUT', 'MJL', 'PSE', 'GTN', 'IRB', 'DOC', 'AC6', 'GVZ', 'NSA', 'HAG', 'EPP', 'OFK', 'NRM', 'DCE', 'OBR', 'PRU', 'KSA', 'DGH', 'DP6', 'NKA', 'IJL', 'HII', 'ZCB', 'GMM', 'MSO', 'NCS', 'IUM', 'ZLB', 'DOV', 'TCI', 'JOT', 'DOR', 'NSH', 'FFD', 'BAS', 'GO6', 'TRU', 'ICG', 'PPZ', 'DKL', 'UPD', 'GVB', 'YOA', 'PRD', 'BIA', 'KSC', 'NSS', 'GJF', 'RS1', 'KMA', 'TSP', 'ENR', 'GPV', 'PIS', 'IRV', 'GAS', 'IPV', 'NZU', 'POD', 'RPK', 'FTL', 'HAE', 'DPG', 'ZAD', 'SYS', 'ZSB', 'FJZ', 'ONY', 'AIS', 'NSP', 'CFO', 'TGN', 'HDA', 'ANZ', 'KLS', 'GNK', 'DCD', 'DPL', 'KO4', 'KPK', 'TPL', 'HDE', 'SRE', 'EBI', 'GJE', 'BVF', 'MAV', 'DEI', 'ZP2', 'OJB', 'PPN', 'NUB', 'DK8', 'YUN', 'DDP', 'HPH', 'ZSK', 'EPT', 'DP4', 'OCM', 'KRO', 'KOP', 'OFO', 'GGD', 'YP1', 'ZUS', 'IOH', 'MPD', 'TP1', 'SJP', 'ULL', 'OCN', 'UAB', 'YBR', 'NLD', 'GGA', 'LTC', 'RO1', 'IJV', 'CKS', 'KYS', 'PYS', 'GKK', 'SPD', 'GYR', 'CJF', 'GPZ', 'KKT', 'DAI', 'GAU', 'KLM', 'GLP', 'DPC', 'KEU', 'AZV', 'ZPN', 'SSD', 'KDT', 'STS', 'CTP', 'HTS', 'ACN', 'YJU', 'OFA', 'TPJ', 'RPU', 'GDJ', 'GGR', 'DPE', 'YPT', 'FKE', 'YCG', 'ONT', 'DSC', 'IDF', 'TO8', 'GMN', 'DKY', 'PTC', 'RBP', 'DTO', 'GZU', 'HFY', 'IZL', 'IK2', 'YJY', 'YSA', 'FSF', 'ZFZ', 'KDK', 'KHU', 'OVR', 'EKL', 'KSP', 'KLL', 'IOT', 'IDV', 'GJO', 'DAZ', 'GPL', 'FDO', 'HVT', 'DVZ', 'YIK', 'ILC', 'DKS', 'GAC', 'AKE', 'YTJ', 'FUN', 'GP3', 'CSD', 'PRF', 'OMB', 'IJE', 'HME', 'YDZ', 'PUR', 'NCU', 'KTT', 'PPP', 'OLA', 'FSV', 'KNP', 'OKP', 'TTP', 'GPC', 'DMV', 'ODS', 'EPO', 'BOP', 'RKV', 'NME', 'KSL', 'DP7', 'KNI', 'FYG', 'SST', 'ZP6', 'DMR', 'HIP', 'IMZ', 'GEC', 'PRR', 'OCT', 'KAC', 'KRV', 'SPE', 'IKV', 'YNK', 'FHP', 'NYH', 'FPE', 'NVP', 'KKC', 'FLS', 'IBP', 'YVS', 'AL4', 'DNM', 'INV', 'PAB', 'MTF', 'IJK', 'HSP', 'PBK', 'RPP', 'ZMT', 'AC1', 'PUC', 'YVG', 'EZM', 'PKV', 'GKM', 'RTI', 'FUP', 'HIA', 'LKT', 'GFN', 'FUM', 'DP3', 'CRL', 'DMZ', 'FMS', 'GKH', 'KDI', 'YNL', 'RAN', 'AC5', 'HB1', 'BPZ', 'HIS', 'KVS', 'PDF', 'P1A', 'FS6', 'FUB', 'GSR', 'FYB', 'BRR', 'GRO', 'KNV', 'AP7', 'FJC', 'AVZ', 'BKY', 'VKI', 'YTY', 'DVN', 'GJA', 'EGP', 'YTO', 'ZP9', 'PCN', 'KDO', 'IBJ', 'THS', 'KSM', 'HKJ', 'DAL', 'NLK', 'GZO', 'YBJ', 'IUV', 'HGT', 'URD', 'DB2', 'KUP', 'GVL', 'KP3', 'YRZ', 'UZY', 'IGM', 'DVS', 'KKP', 'DK1', 'ZK1', 'ONS', 'NUG', 'AL5', 'YTC', 'FPI', 'PPK', 'ITD', 'DRS', 'IIF', 'INZ', 'IUF', 'AJL', 'ACU', 'GPJ', 'EUN', 'BVZ', 'TPE', 'EPA', 'FDY', 'VFK', 'ZP8', 'RSF', 'RDZ', 'SKL', 'GYG', 'PRH', 'GSE', 'YTR', 'GYN', 'COT', 'ENO', 'DPB', 'IOJ', 'HP3', 'TCC', 'ITZ', 'RIA', 'PVK', 'DYJ', 'AZZ', 'AII', 'KPP', 'KRT', 'DAT', 'HYV', 'NVZ', 'IGF', 'TOK', 'ORI', 'IOO', 'MOD', 'IUB', 'EUZ', 'FSR', 'SDA', 'FYM', 'FBI', 'ZP3', 'GJH', 'BDA', 'ZSN', 'PSD', 'PKP', 'KTE', 'ITA', 'PRY', 'KKO', 'FKH', 'IRY', 'ZAV', 'KLU', 'BJD', 'TLK', 'YBE', 'VPP', 'DPP', 'DBH', 'BGP', 'OVT', 'OTE', 'UP2', 'DPK', 'DFI']
    df = df[~df["Kod"].str.strip().isin(GLOBAL_EXCLUDES)].copy()
        
    # Altın fonları whitelist (Eğer altınfonları.xlsx varsa sadece o listedeki altın fonlarına izin ver)
    gold_whitelist_path = os.path.join(BASE_DIR, "altınfonları.xlsx")
    if os.path.exists(gold_whitelist_path):
        try:
            df_gold = pd.read_excel(gold_whitelist_path)
            altin_whitelist = df_gold.iloc[:, 0].dropna().astype(str).str.strip().tolist()
            if altin_whitelist:
                is_gold = df['Şemsiye'].str.contains('Kıymetli Madenler', case=False, na=False) | df['fon_adi'].str.contains('Altın|Gold', case=False, na=False)
                df = df[~is_gold | df['Kod'].isin(altin_whitelist)]
                print(f"🔒 ÖZEL FİLTRE: Ziyaretçi 'altınfonları.xlsx' yüklü. {len(altin_whitelist)} adet onaylı Altın fonuna izin verildi.")
        except Exception as e:
            print(f"Altın whitelist okuma hatası: {e}")
            
    # Gümüş fonları whitelist (Eğer gümüşfonları.xlsx varsa sadece o listedeki gümüş fonlarına izin ver)
    silver_whitelist_path = os.path.join(BASE_DIR, "gümüşfonları.xlsx")
    if os.path.exists(silver_whitelist_path):
        try:
            df_silver = pd.read_excel(silver_whitelist_path)
            gumus_whitelist = df_silver.iloc[:, 0].dropna().astype(str).str.strip().tolist()
            if gumus_whitelist:
                is_silver = df['fon_adi'].str.contains('Gümüş|Silver', case=False, na=False)
                df = df[~is_silver | df['Kod'].isin(gumus_whitelist)]
                print(f"🔒 ÖZEL FİLTRE: Ziyaretçi 'gümüşfonları.xlsx' yüklü. {len(gumus_whitelist)} adet onaylı Gümüş fonuna izin verildi.")
        except Exception as e:
            print(f"Gümüş whitelist okuma hatası: {e}")
            
    # Emtia fonları whitelist (Eğer emtiafonları.xlsx varsa sadece o listedeki emtia fonlarına izin ver)
    emtia_whitelist_path = os.path.join(BASE_DIR, "emtiafonları.xlsx")
    if os.path.exists(emtia_whitelist_path):
        try:
            df_emtia = pd.read_excel(emtia_whitelist_path)
            emtia_whitelist = df_emtia.iloc[:, 0].dropna().astype(str).str.strip().tolist()
            if emtia_whitelist:
                is_emtia = df['fon_adi'].str.contains('Emtia', case=False, na=False)
                df = df[~is_emtia | df['Kod'].isin(emtia_whitelist)]
                print(f"🔒 ÖZEL FİLTRE: Ziyaretçi 'emtiafonları.xlsx' yüklü. {len(emtia_whitelist)} adet onaylı Emtia fonuna izin verildi.")
        except Exception as e:
            print(f"Emtia whitelist okuma hatası: {e}")
        
    # Varsayılan değerler
    if "zskor_1ay" not in df.columns: df["zskor_1ay"] = 0.0
    if "FlowRatio" not in df.columns: df["FlowRatio"] = 1.0
    if "momentum_acceleration_score" not in df.columns: df["momentum_acceleration_score"] = 2.0
    if "1_hafta" not in df.columns: df["1_hafta"] = 0.0
    if "1_ay" not in df.columns: df["1_ay"] = 0.0
    if "smart_money_type" not in df.columns: df["smart_money_type"] = "normal"
    
    sepet = []
    secim_nedenleri = {}

    has_macro_filters = len(allowed_umbrellas) > 0
    pool = df.copy()

    # YENİ KURAL: Sığ Tahta (300 Milyon TL Altı) fonlar model portföyden elenir.
    # Tefas API üzerinden Market Cap (fon büyüklüğü) verisi çekilir
    try:
        from tefas import Crawler
        import datetime as local_dt
        crawler = Crawler()
        sig_oncesi = len(pool)
        
        # Sadece potansiyel adayların (tüm pool) market cap verisini tek istekte alarak performans artır
        codes_to_check = pool['Kod'].tolist()
        market_caps = {}
        found = False
        
        for d_back in [1, 2, 3, 4, 5]:
            check_dt = (local_dt.datetime.now() - local_dt.timedelta(days=d_back)).strftime("%Y-%m-%d")
            # Ask specifically for our codes so we bypass the 100 row TEFAS limit per API call
            res = pd.DataFrame()
            try:
                # tefas crawler accepts list of strings in latest versions
                res = crawler.fetch(start=check_dt, end=check_dt, name=codes_to_check, columns=["market_cap", "code"])
            except Exception:
                # Fallback: Request all if array fails, but this might hit the page limit
                res = crawler.fetch(start=check_dt, end=check_dt, columns=["market_cap", "code"])
                pass
            
            if not res.empty and not pd.isna(res['market_cap'].iloc[0]):
                for i, row in res.iterrows():
                    k_name = row['code']
                    if k_name in codes_to_check:
                        market_caps[k_name] = float(row['market_cap'])
                
                # Check if we found at least 70% of the funds, else try an older day
                if len(market_caps) >= (len(codes_to_check) * 0.70):
                    found = True
                    break
                
        if found:
            pool['fon_toplam_deger'] = pool['Kod'].map(market_caps).fillna(0)
            
            # Elenenleri özel mesaja ekle
            for _, prow in pool.iterrows():
                k_kod = prow['Kod']
                cap = prow['fon_toplam_deger']
                if 0 < cap < 300_000_000.0:
                    secim_nedenleri[k_kod] = "Sığ Tahta (300M ₺ Altı) ⚠️"
                    
            pool = pool[(pool['fon_toplam_deger'] >= 300_000_000.0) | (pool['fon_toplam_deger'] == 0)]
            print(f"🌊 SIĞ TAHTA FİLTRESİ: {sig_oncesi - len(pool)} adet 300M₺ altı fon havuzdan çıkarıldı.")
        else:
            print("🌊 SIĞ TAHTA FİLTRESİ: TEFAS bağlantısı kurulamadı. Filtre geçici olarak atlanıyor.")
            
    except Exception as e:
        print(f"🌊 SIĞ TAHTA FİLTRESİ Hata: {e}")
    try:
        from alpha_rank_engine import execute_alpha_engine
        m_alpha_df = execute_alpha_engine()
        if not m_alpha_df.empty and 'Kod' in m_alpha_df.columns and 'MTF_Alpha_Score' in m_alpha_df.columns:
            m_alpha_df['1D_Flow_TL'] = m_alpha_df.get('1D_Flow_TL', 0).fillna(0)
            m_alpha_df['5D_Flow_TL'] = m_alpha_df.get('5D_Flow_TL', 0).fillna(0)
            
            # --- AKILLI PARA KALKANI ---
            # Günlük veya Haftalık nakit akışından en az BİRİ pozitif olmalı (insanların kaçtığı fona girilmez)
            akilli_para_mask = (m_alpha_df['MTF_Alpha_Score'] >= 0) & ((m_alpha_df['1D_Flow_TL'] > 0) | (m_alpha_df['5D_Flow_TL'] > 0))
            m_valid_codes = m_alpha_df[akilli_para_mask]['Kod'].tolist()
            
            # Elenenleri belgele
            for kod in m_alpha_df[~akilli_para_mask]['Kod']:
                if kod not in secim_nedenleri:
                    secim_nedenleri[kod] = "Negatif Sermaye Akışı (Para Çıkışı Var) 🔴"
            
            # Kaybedilen fonların sayısını bul
            kacanlar = len(m_alpha_df[m_alpha_df['MTF_Alpha_Score'] >= 0]) - len(m_valid_codes)
            pool = pool[pool['Kod'].isin(m_valid_codes)]
            print(f"⚡ MTF FİLTRESİ: Puanı negatif olanlar ve Para Çıkışı olan {kacanlar} fon elendi.")
    except Exception as e:
        print(f"MTF Filtre hatası: {e}")

    def _get_ex_wl(fname):
        fp = os.path.join(BASE_DIR, fname)
        if os.path.exists(fp):
            try: return pd.read_excel(fp).iloc[:, 0].dropna().astype(str).str.strip().tolist()
            except: pass
        return []
        
    banka_wl = _get_ex_wl("bankacılıkfonları.xlsx")
    tech_wl = _get_ex_wl("teknolojifonları.xlsx")
    tarim_wl = _get_ex_wl("tarımgıdafonları.xlsx")
    genel_emtia_wl = _get_ex_wl("emtiafonlarıgenel.xlsx")

    # Eğer Makro Filtre varsa EN BÜYÜK KURAL: Havuzu sadece izin verilen Şemsiyelere (veya özel temalara) daralt!
    if has_macro_filters:
        mask = pd.Series(False, index=pool.index)
        
        # Kullanıcının Mutlak Getiri / Serbest Fon İstisnası (Hedge Fonlar)
        serbest_fonlar = []
        sf_path = os.path.join(BASE_DIR, "serbest_fonlar.xlsx")
        if os.path.exists(sf_path):
            try:
                df_sf = pd.read_excel(sf_path)
                serbest_fonlar = df_sf.iloc[:, 0].dropna().astype(str).str.strip().tolist()
                
                # AES'i her zaman "Mutlak Getiri / Kalkan Sığınağı" olarak serbest fon muafiyetine dahil et
                if "AES" not in serbest_fonlar:
                    serbest_fonlar.append("AES")
                
                if serbest_fonlar:
                    mask |= pool["Kod"].isin(serbest_fonlar)
                    print(f"🛡 MUTLAK GETİRİ İSTİSNASI: {len(serbest_fonlar)} adet Serbest/Hedge fon (AES dahil) Makro Filtreden muaf tutuldu.")
            except Exception as e:
                print(f"Serbest fon whitelist okuma hatası: {e}")
                
        # [KURAL 1] Serbest ve Değişken Fonlar endeksten bağımsız yönetildiği için Makro Filtreden muaf tutulur.
        mask |= pool["Şemsiye"].isin(["Değişken Şemsiye Fonu", "Değişken", "Serbest Şemsiye Fonu", "Serbest"])

        # [KURAL 2] İlk 5 Kuralı (Top 5 Alpha Kings Bypass): 
        # Borsa (XU100/XU030) "BEKLE" veya "SAT" verse bile, piyasayı yenen (1_hafta > 0) 
        # (Z-Skor gibi fiyat şişkinliği limitleri KULLANICI EMRİYLE kaldırıldı)
        hisse_pool = pool[pool["Şemsiye"].isin(["Hisse Senedi Şemsiye Fonu", "Hisse Senedi"])].copy()
        if not hisse_pool.empty:
             hisse_pool["1_hafta"] = pd.to_numeric(hisse_pool["1_hafta"], errors='coerce')
             top_hisse = hisse_pool[hisse_pool["1_hafta"] >= 0].sort_values(by="1_hafta", ascending=False).head(5)
             if not top_hisse.empty:
                 top5_kodlari = top_hisse["Kod"].tolist()
                 mask |= pool["Kod"].isin(top5_kodlari)
                 print(f"👑 ALPHA BYPASS: Borsa 'AL' vermese de piyasayı yenen İlk 5 Hisse Senedi fonu havuza alındı: {', '.join(top5_kodlari)}")

        # Normal XU100 ve XU030 (BİST) AL sinyali verirse TÜM Borsa şemsiyesini havuza ekle
        if "XU100.IS" in active_symbols or "XU030.IS" in active_symbols:
            mask |= (pool["Şemsiye"] == "Hisse Senedi Şemsiye Fonu") | (pool["Şemsiye"] == "Hisse Senedi")
                
        for sym in active_symbols:
            if sym == "XBANK.IS":
                if banka_wl: mask |= pool["Kod"].isin(banka_wl)
                else: mask |= ((pool["Şemsiye"] == "Hisse Senedi Şemsiye Fonu") | (pool["Şemsiye"] == "Hisse Senedi")) & pool["fon_adi"].str.contains(r"Banka|Finans", case=False, na=False)
            elif sym == "XBLSM.IS":
                if tech_wl: mask |= pool["Kod"].isin(tech_wl)
                else: mask |= ((pool["Şemsiye"] == "Hisse Senedi Şemsiye Fonu") | (pool["Şemsiye"] == "Hisse Senedi")) & pool["fon_adi"].str.contains(r"Teknoloji|Bilişim", case=False, na=False)
            elif sym == "XGMYO.IS":
                mask |= pool["Kod"].isin(["RYF", "RGD", "GZY", "KLY", "GZL", "YHI"])
            elif sym in ["XU100.IS", "XU030.IS"]:
                # This block is now redundant for general equity funds due to the CORE BORSA GUARANTEE above,
                # but it might still be useful if specific BIST indices imply other fund types.
                # For now, keeping it as is, as the guarantee covers the main intent.
                pass 
            elif sym in ["GC=F", "SI=F"]:
                mask |= (pool["Şemsiye"] == "Kıymetli Madenler Şemsiye Fonu") | (pool["Şemsiye"] == "Kıymetli Madenler")
            elif sym in ["NDX", "SPX"]:
                # Bilinen Yabancı/Teknoloji Fon Kodları
                mask |= pool["Kod"].isin(["AFA", "YAY", "AFT", "IPJ", "TFF", "GUH", "OJT", "IJV", "GSP", "IYZ", "GBU", "CPU", "DVN"])
            elif sym == "BZ=F":
                # Sadece doğrudan Petrol fonu olan AES
                mask |= pool["Kod"] == "AES"
            elif sym == "DBA":
                # Tarım ve Gıda fonları (Örn: OVD)
                if tarim_wl: mask |= pool["Kod"].isin(tarim_wl)
                else: mask |= pool["fon_adi"].str.contains(r"Tarım|Gıda", na=False, case=False, regex=True) | (pool["Kod"] == "OVD")
            elif sym == "DBC":
                # Geniş Emtia fonları (Örn: TGE)
                if genel_emtia_wl: mask |= pool["Kod"].isin(genel_emtia_wl)
                else: mask |= (pool["fon_adi"].str.contains(r"Emtia", na=False, case=False, regex=True) | (pool["Kod"] == "TGE")) & (~pool["fon_adi"].str.contains(r"Altın|Gümüş", na=False, case=False, regex=True))
        pool = pool[mask]

    try:
        from alpha_rank_engine import execute_alpha_engine
        alpha_engine_df = execute_alpha_engine()
        # Merge MTF_Alpha_Score into pool so we can easily sort by it
        if not alpha_engine_df.empty and "Kod" in alpha_engine_df.columns and "MTF_Alpha_Score" in alpha_engine_df.columns:
            m_scores = alpha_engine_df[["Kod", "MTF_Alpha_Score"]]
            pool = pool.merge(m_scores, on="Kod", how="left")
            pool["MTF_Alpha_Score"] = pool["MTF_Alpha_Score"].fillna(9999)
    except Exception:
        alpha_engine_df = pd.DataFrame()
        pool["MTF_Alpha_Score"] = 9999

    # 2. KULLANICI EMRİ: Sadece Sığ Tahta Filtresi Aktif (Aylık Mevduat Kuralı İPTAL)
    ideal_candidates = pool.copy()
    
    def get_macro_reason(fund_row, active_syms, sb_fonlar=None):
        k = fund_row["Kod"]
        s = fund_row.get("Şemsiye", "")
        fon_adi = str(fund_row.get("fon_adi", "")).lower()
        
        # Kullanıcı Kararı: Sistemin net 3 Varlık Sınıfı (Asset Class) olacak
        bucket = None
        
        # 1. BORSA (Hisse Senedi, Endeksler ve Piyasayı Yenen Serbest Fonlar)
        if sb_fonlar and k in sb_fonlar:
            bucket = "BORSA"
        elif any(sym in active_syms for sym in ["XU100.IS", "XU030.IS", "XBANK.IS", "XBLSM.IS", "XGMYO.IS", "NDX", "SPX"]):
            if s in ["Hisse Senedi Şemsiye Fonu", "Hisse Senedi", "Değişken Şemsiye Fonu", "Değişken"] and not ("altın" in fon_adi or "gümüş" in fon_adi or "petrol" in fon_adi or "kıymetli" in fon_adi):
                bucket = "BORSA"
                
        # 2. KIYMETLİ MADEN & EMTİA (Altın, Gümüş ve Geniş Emtia Fonları)
        if any(sym in active_syms for sym in ["GC=F", "SI=F", "DBC"]):
            if s in ["Kıymetli Madenler Şemsiye Fonu", "Kıymetli Madenler"] or "altın" in fon_adi or "gümüş" in fon_adi or "emtia" in fon_adi or k in genel_emtia_wl:
                bucket = "KIYMETLİ MADEN & EMTİA"
                
        # 3. PETROL (Enerji Koruma Fonları)
        if k == "AES" or "petrol" in fon_adi:
            bucket = "PETROL"
            
        if not bucket:
            # Sınıflandırılamayan fonları dışarıda bırakmak için Fallback
            if s in ["Kıymetli Madenler Şemsiye Fonu", "Kıymetli Madenler"]: bucket = "KIYMETLİ MADEN"
            elif k == "AES": bucket = "PETROL"
            else: bucket = "BORSA" # Aksi takdirde Borsa ana gövdesine at
            
        return bucket
    # 2A. Makro Filtreli Elit Seçim (Varlık Sınıfına Göre Çeşitlendirme Mimarisi)
    # Sistem SADECE 3 Ana Varlık Sınıfından (BORSA, KIYMETLİ MADEN, PETROL) EN İYİ (#1) 
        
    # 2A. Makro Filtreli Seçim (Kotalı Doğal Seleksiyon)
    # Sistem en güçlü fonları seçerken kullanıcı talebiyle şu kotaları uygular:
    # Borsa: Maksimum 3 Fon | Altın: Maksimum 1 Fon | Gümüş: Maksimum 1 Fon | Emtia: Maksimum 1 Fon
    core_funds_found = 0
    category_counts = {"BORSA": 0, "Altın": 0, "Gümüş": 0, "Emtia": 0}
    
    if has_macro_filters:
        # [YENİ] Dinamik Liyakat Motoru: 'AL' veren sektörleri Taze Momentumla (1 Hafta), 
        # 'BEKLE' veren genel piyasayı ise Kurumsal Stabiliteyle (1 Aylık Puan) sırala.
        
        ideal_candidates = ideal_candidates.copy()
        
        # [YENİ] Top-5 Borsa Kralları (Alpha Bypass) Filtresi
        # Endeks çökerken bile kâr edebilen standart Hisse fonlarını cezalandırmamak için en iyi 5 fonu tespit et.
        hisse_candidates = ideal_candidates[ideal_candidates["Şemsiye"].isin(["Hisse Senedi Şemsiye Fonu", "Hisse Senedi"])].copy()
        if not hisse_candidates.empty:
             hisse_candidates["1_hafta"] = pd.to_numeric(hisse_candidates["1_hafta"], errors='coerce')
             top5_bist_alpha_kings = hisse_candidates.sort_values(by="1_hafta", ascending=False).head(5)["Kod"].tolist()
        else:
             top5_bist_alpha_kings = []
             
        def calculate_dynamic_score(row):
            k = row["Kod"]
            s = str(row.get("Şemsiye", ""))
            fon_adi = str(row.get("fon_adi", "")).lower()
            
            # Fonun doğrudan bir "AL" sinyali (active_symbols) ile ateşlenip ateşlenmediğini kontrol et
            is_signaled = False
            
            if "XBANK.IS" in active_symbols and (k in banka_wl or "banka" in fon_adi or "finans" in fon_adi): is_signaled = True
            elif "XBLSM.IS" in active_symbols and (k in tech_wl or "teknoloji" in fon_adi or "bilişim" in fon_adi): is_signaled = True
            elif "XGMYO.IS" in active_symbols and k in ["RYF", "RGD", "GZY", "KLY", "GZL", "YHI"]: is_signaled = True
            elif ("XU100.IS" in active_symbols or "XU030.IS" in active_symbols) and (s in ["Hisse Senedi Şemsiye Fonu", "Hisse Senedi"]): is_signaled = True
            elif s in ["Değişken Şemsiye Fonu", "Değişken", "Serbest Şemsiye Fonu", "Serbest"] or k in top5_bist_alpha_kings: is_signaled = True
            elif ("GC=F" in active_symbols or "SI=F" in active_symbols) and ("altın" in fon_adi or "gümüş" in fon_adi or "kıymetli" in fon_adi): is_signaled = True
            elif "DBC" in active_symbols and ("emtia" in fon_adi or k in genel_emtia_wl): is_signaled = True
            elif "DBA" in active_symbols and ("tarım" in fon_adi or "gıda" in fon_adi or k == "OVD"): is_signaled = True
            elif ("NDX" in active_symbols or "SPX" in active_symbols) and k in ["AFA", "YAY", "AFT", "IPJ", "TFF", "GUH", "OJT", "IJV", "GSP", "IYZ", "GBU", "CPU", "DVN"]: is_signaled = True
            
            # Liyakat Kararı (MUTLAK GETİRİ ONAYLI MOTOR)
            # Mutlak Getiri botu kendine has (Heikin Ashi) MTF_Alpha_Score'u kullanır! Piyasa botundan bağımsızdır.
            alpha_score = 9999
            try:
                if pd.notna(row.get("MTF_Alpha_Score")):
                    alpha_score = float(row.get("MTF_Alpha_Score", 9999))
            except:
                pass
                    
            if is_signaled:
                return alpha_score
            else:
                return alpha_score + 10000
                
        ideal_candidates["dynamic_rank"] = ideal_candidates.apply(calculate_dynamic_score, axis=1)
        
        # Tüm onaylı adayları dinamik liyakat puanlarına göre harmanlayıp diz
        ideal_candidates = ideal_candidates.sort_values(by="dynamic_rank", ascending=True)
        
        core_count_limit = 4 # Sepet kapasitesi (Petrol hariç)
        
        for _, r in ideal_candidates.iterrows():
            if len(sepet) >= core_count_limit:
                break
                
            kod = r["Kod"]
            varlik_sinifi = get_macro_reason(r, active_symbols, serbest_fonlar)
            
            if varlik_sinifi == "PETROL":
                continue # Petrol AES özel kuralında eklenecek, burayı atla
                
            if kod not in sepet and varlik_sinifi is not None:
                s = r.get("Şemsiye", "").replace(" Şemsiye Fonu", "").replace(" Şemsiyesi", "")
                ek = f" ({s})" if s else ""
                fon_adi = str(r.get("fon_adi", "")).lower()
                
                # Sınırlama Kuralları
                is_altin = "altın" in fon_adi or "gold" in fon_adi or s in ["Kıymetli Madenler"]
                is_gumus = "gümüş" in fon_adi or "silver" in fon_adi or kod in ["GUM", "GTZ", "MJG", "KMG", "DMG", "FMG", "FPG", "GMC", "GMI", "GUK", "IOG", "YZG"]
                is_emtia = "emtia" in fon_adi and not is_altin and not is_gumus
                
                eklenebilir = True
                
                if varlik_sinifi == "BORSA":
                    if category_counts["BORSA"] >= 4: eklenebilir = False
                elif is_gumus:
                    if category_counts["Gümüş"] >= 1: eklenebilir = False
                elif is_altin:
                    if category_counts["Altın"] >= 1: eklenebilir = False
                elif is_emtia:
                    if category_counts["Emtia"] >= 1: eklenebilir = False
                elif varlik_sinifi == "KIYMETLİ MADEN & EMTİA": # Yakalanamayan diğer madenler vs
                    pass # Şimdilik serbest
                 
                if eklenebilir:
                    if varlik_sinifi == "BORSA": category_counts["BORSA"] += 1
                    if is_gumus: category_counts["Gümüş"] += 1
                    if is_altin: category_counts["Altın"] += 1
                    if is_emtia: category_counts["Emtia"] += 1
                    sepet.append(kod)
                else:
                    continue
                core_funds_found += 1
                
                s = r.get("Şemsiye", "").replace(" Şemsiye Fonu", "").replace(" Şemsiyesi", "")
                ek = f" ({s})" if s else ""
                
                alt_kategori = ""
                fon_adi = str(r.get("fon_adi", "")).lower()
                if varlik_sinifi == "BORSA":
                    if kod in banka_wl or "banka" in fon_adi or "finans" in fon_adi: alt_kategori = " - Banka"
                    elif kod in tech_wl or "teknoloji" in fon_adi or "bilişim" in fon_adi: alt_kategori = " - Teknoloji"
                    elif kod in ["RYF", "RGD", "GZY", "KLY", "GZL", "YHI"]: alt_kategori = " - GYO"
                    elif "XU030.IS" in active_symbols or "XU100.IS" in active_symbols: alt_kategori = " - BİST"
                else:
                    if is_gumus: alt_kategori = " - Gümüş"
                    elif is_altin: alt_kategori = " - Altın"
                    elif is_emtia: alt_kategori = " - Genel Emtia"
                
                secim_nedenleri[kod] = f"{varlik_sinifi}{alt_kategori} Sınıfı Üyesi{ek} Onaylı Taktik Seçim"
            
    # Eğer ideal filtre hiç fon döndürmediyse makro şemsiyesinden tüm fonları al (Z-skor ve Mevduat gibi limitler KULLANICI EMRİYLE iptal edildi)
    if core_funds_found == 0 and has_macro_filters:
         best_fallback = pool.sort_values("MTF_Alpha_Score", ascending=True)
         for _, r in best_fallback.iterrows():
              if len(sepet) >= core_count_limit: break
              
              kod = r["Kod"]
              varlik_sinifi = get_macro_reason(r, active_symbols, serbest_fonlar)
              
              if varlik_sinifi == "PETROL":
                  continue
              
              if kod not in sepet and varlik_sinifi is not None:
                  sepet.append(kod)
                  s = r.get("Şemsiye", "").replace(" Şemsiye Fonu", "").replace(" Şemsiyesi", "")
                  ek = f" ({s})" if s else ""
                  secim_nedenleri[kod] = f"{varlik_sinifi} Sınıfı Alternatifi{ek} (PUMA Motoru Puanıyla)"

    # ------ AES ÖZEL RALLİ KURALI (Şartlı Kalkan): ------
    # Eski sistemde AES (Petrol) her halükarda ekleniyordu. Yeni sistemde:
    # AES SADECE Brent Petrol (BZ=F) makro trendi net bir şekilde "AL" sinyali üretiyorsa eklenecek.
    # Eğer petrol "BEKLE" veya "SAT" modundaysa, gereksiz yere portföyü işgal etmeyecek.
    if "AES" not in sepet and not df[df["Kod"] == "AES"].empty:
        dt_oil = macro_state.get("BZ=F", {})
        if dt_oil.get("sinyal", "").upper() == "AL":
            r_aes = df[df["Kod"] == "AES"].iloc[0]
            if float(r_aes.get("1_hafta", 0)) > 0: # Ufak bir teyit
                sepet.append("AES")
                secim_nedenleri["AES"] = "🛢️ Petrol Trendi Güçlü: Taktiksel Kalkan (AL Sinyali)"
    # -------------------------------------------------------------------------

    # ------ KESİN ÇIKIŞ (SAT) KURALI ------
    dt_oil = macro_state.get("BZ=F", {})
    if dt_oil.get("sinyal", "").upper() == "SAT":
        if "AES" in sepet:
            sepet.remove("AES")
            if "AES" in secim_nedenleri:
                del secim_nedenleri["AES"]

    # Eğer hiç şemsiye al dememişse (hepsi SAT veya BEKLE) -> Sabit sepeti yükle, ama mantıklı etiketle
    if not has_macro_filters:
        for k in ["PIR", "IML", "BV1", "SLG", "IDL"]:
            if k not in sepet and not df[df["Kod"] == k].empty: 
                sepet.append(k)
                if k in ["IDL", "PIR"]:
                    secim_nedenleri[k] = "Defansif Koruma / Sabit Getirili (Piyasa Beklemede)"
                else:
                    secim_nedenleri[k] = "Piyasa Beklemede (Stratejik Sepet Fonu)"

    # Sepeti Günlük İzole Takitksel Puana (MTF_Alpha_Score) göre sırala (Düşük puan daha iyi)
    if sepet and not alpha_engine_df.empty:
        sepet.sort(key=lambda k: float(alpha_engine_df[alpha_engine_df["Kod"] == k]["MTF_Alpha_Score"].iloc[0]) if not alpha_engine_df[alpha_engine_df["Kod"] == k].empty else 999999)

    # Sonuçları Kaydet
    final_output = {
         "tarih": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
         "heikin_ashi_referansli_şemsiyeler": allowed_umbrellas,
         "secilen_fonlar": sepet,
         "nedenler": secim_nedenleri
    }
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
         json.dump(final_output, f, ensure_ascii=False, indent=4)
         
    print("\n====== PİYASA SEÇİLMİŞ FONLAR ======")
    if not sepet:
         print("❌ Hiç fon seçilemedi. Veritabanı ve piyasa koşulları yetersiz.")
    for i, kod in enumerate(sepet):
         ad = df[df["Kod"] == kod].iloc[0]["Şemsiye"] if df[df["Kod"] == kod].shape[0] > 0 else "Bilinmiyor"
         zskor = df[df["Kod"] == kod].iloc[0]["zskor_1ay"] if df[df["Kod"] == kod].shape[0] > 0 else 0
         aylik = df[df["Kod"] == kod].iloc[0]["1_ay"] if df[df["Kod"] == kod].shape[0] > 0 else 0
         print(f"{i+1}. {kod} ({ad}) - İzah: {secim_nedenleri.get(kod, '')} | Z-Skor: {zskor:.1f} | 1_Ay: {aylik:.1f}%")
    print("================================================\n")
    print(f"Sonuçlar {OUTPUT_FILE} dosyasına yazdırıldı.")
    
    # 5. Telegram'a Gönder
    if not df.empty:
        send_to_telegram(sepet, secim_nedenleri, df, macro_state, data_age_hours, data_date_str)
    else:
        print("Uyarı: df boş. Telegrama gönderilemedi.")
        
    try:
        with open(os.path.join(BASE_DIR, "temp_heikin_status.txt"), "w") as f:
            f.write("✅ İşlem Tamamlandı! Seçimler yapıldı.")
    except Exception as e:
        print(f"Status file write error: {e}")

if __name__ == "__main__":
    import sys
    is_manual = "--force" in sys.argv
    
    state_file = os.path.join(BASE_DIR, "bot_states.json")
    if os.path.exists(state_file) and not is_manual:
        try:
            with open(state_file, "r") as f:
                data = json.load(f)
                if not data.get("mutlak_getiri", True):
                    print("🛑 Otonom Analiz Motoru KAPALI (bot_states.json). Durduruluyor...")
                    try:
                        with open(os.path.join(BASE_DIR, "temp_heikin_status.txt"), "w") as f_status:
                            f_status.write("🛑 Bot şalteri kapalı. Otonom analiz iptal edildi.")
                    except:
                        pass
                    sys.exit(0)
        except Exception as e:
            print(f"State file error: {e}")
            
    try:
        select_top_funds()
    finally:
        print("Process finished. Forcing exit to prevent thread hang.")
        import os
        os._exit(0)
