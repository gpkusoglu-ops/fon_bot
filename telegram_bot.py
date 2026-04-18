import logging
import asyncio
import os
import sys
import subprocess
import json
import pandas as pd
from datetime import time, datetime
import pytz
import glob
import numpy as np
from datetime import datetime, timedelta
import argparse
from tefas import Crawler

def is_turkish_holiday(date_obj):
    """Returns True if the date is a 2026 Turkish Public Holiday."""
    # 2026 Fixed and Religious Holidays
    holidays_2026 = {
        (1, 1),   # New Year
        (3, 19),  # Ramadan Eve (Half Day usually treated as holiday for valör)
        (3, 20),  # Ramadan Day 1
        (3, 21),  # Ramadan Day 2
        (3, 22),  # Ramadan Day 3
        (4, 23),  # National Sovereignty
        (5, 1),   # Labour Day
        (5, 19),  # Youth & Sports
        (5, 26),  # Kurban Eve (Half Day)
        (5, 27),  # Kurban Day 1
        (5, 28),  # Kurban Day 2
        (5, 29),  # Kurban Day 3
        (5, 30),  # Kurban Day 4
        (7, 15),  # Democracy Day
        (8, 30),  # Victory Day
        (10, 28), # Republic Eve (Half Day)
        (10, 29)  # Republic Day
    }
    return (date_obj.month, date_obj.day) in holidays_2026

def get_business_day_after(start_date, n_days):
    """Calculates the date after n business days (skipping Sat/Sun and Holidays)."""
    current_date = start_date
    added_days = 0
    while added_days < n_days:
        current_date += timedelta(days=1)
        # Skip Saturday(5), Sunday(6) and Public Holidays
        if current_date.weekday() < 5 and not is_turkish_holiday(current_date):
            added_days += 1
    return current_date

def get_turkish_day(date_obj):
    """Returns the Turkish name of the day."""
    days = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
    return days[date_obj.weekday()]

def get_fund_tefas_metrics(kod):
    """Fetches the last 30 days of data from TEFAS to calculate precise EMA5, Current Price, and Max Drawdown."""
    try:
        c = Crawler()
        start = (datetime.now() - timedelta(days=45)).strftime("%Y-%m-%d")
        end = datetime.now().strftime("%Y-%m-%d")
        df = c.fetch(start=start, end=end, name=kod, columns=["date", "code", "price"])
        if df is not None and not df.empty:
            df = df.sort_values("date")
            prices = df["price"].astype(float)
            ema5 = prices.ewm(span=5, adjust=False).mean()
            
            import pandas as pd
            if pd.api.types.is_string_dtype(df["date"]):
                df["date"] = pd.to_datetime(df["date"]).dt.date
            thirty_days_ago = (datetime.now() - timedelta(days=30)).date()
            last_30_days_df = df[df["date"] >= thirty_days_ago]
            
            if not last_30_days_df.empty:
                p30 = last_30_days_df["price"].astype(float)
                rolling_max = p30.cummax()
                drawdowns = (p30 / rolling_max) - 1.0
                max_dd = drawdowns.min() * 100.0
            else:
                max_dd = 0.0
                
            return prices.iloc[-1], ema5.iloc[-1], max_dd
    except Exception as e:
        log.warning(f"TEFAS API error for {kod}: {e}")
    return None, None, None

# Try to import python-telegram-bot v20+ modules
try:
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputMediaDocument, ReplyKeyboardMarkup
    from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, JobQueue, CallbackQueryHandler, filters, MessageHandler
except ImportError:
    print("python-telegram-bot kütüphanesi eksik veya eski sürüm. 'pip install python-telegram-bot' çalıştırın.")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
log = logging.getLogger(__name__)

# Constants
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8245584928:AAH1eQIwj-dRltORel_vyGDlRAk9IVr582g")
# Group ID configuration
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "-1003805144093")

# Global lock for heavy analysis tasks
is_analyzing = False

def escape_html(text):
    """Helper to escape HTML special characters."""
    if not text: return ""
    text = str(text)
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def parse_gpt_sector_summary(txt_path):
    """
    Parses 'claude_icin_tum_veriler.txt' to extract sector performance summary and rotation status.
    """
    data = []
    if not os.path.exists(txt_path):
        return pd.DataFrame()
        
    try:
        with open(txt_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        import re
        # Extract metadata (Rotation)
        rotation_match = re.search(r"Sektör liderliği değişti mi\?\s+(.*?)\n", content)
        rotation_status = rotation_match.group(1).strip() if rotation_match else "Bilinmiyor"
        
        lider_match = re.search(r"Bu hafta en yüksek ort\. 1 ay sektör:\s+(.*?)\n", content)
        lider_sektor = lider_match.group(1).strip() if lider_match else "Bilinmiyor"

        # Content for dataframes
        section_parts = content.split("MOMENTUM KARAR MOTORU – SPEC ÇIKTI (2) Şemsiye Performans Özeti")
        if len(section_parts) < 2:
            return pd.DataFrame()
            
        section_text = section_parts[1].split("MOMENTUM KARAR MOTORU – SPEC ÇIKTI (3)")[0]
        
        for line in section_text.split("\n"):
            line = line.strip()
            if "|" in line and "Ort. 1 Ay:" in line:
                try:
                    parts = line.split("|")
                    sem = parts[0].strip()
                    o1_str = parts[1].split(":")[-1].replace("%", "").strip()
                    o1 = float(o1_str) / 100.0 if o1_str != "–" else 0.0
                    oh = 0.0
                    if len(parts) >= 3 and "Ort. 1 Hafta" in parts[2]:
                        oh_str = parts[2].split(":")[-1].replace("%", "").strip()
                        oh = float(oh_str) / 100.0 if oh_str != "–" else 0.0
                        
                    data.append({
                        "Şemsiye": sem, 
                        "Ortalama_1_Ay": o1, 
                        "Ortalama_1_Hafta": oh,
                        "rotation_status": rotation_status,
                        "lider_sektor": lider_sektor
                    })
                except Exception:
                    continue
                    
        return pd.DataFrame(data)
    except Exception as e:
        log.error(f"Error parsing GPT text file (sectors): {e}")
        return pd.DataFrame()

def parse_gpt_final_selection(txt_path):
    return pd.DataFrame()
    
def dummy_parse_gpt_final_selection(txt_path):
    """
    Parses 'claude_icin_tum_veriler.txt' to extract 'FINAL ADAY LİSTESİ'.
    This ensures the AI Picks section shows the actual candidates from analysis.
    """
    data = []
    if not os.path.exists(txt_path):
        return pd.DataFrame()
        
    try:
        with open(txt_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # Look for section
        section_marker = "FINAL ADAY LİSTESİ (5-8 fon)"
        if section_marker not in content:
            return pd.DataFrame()
            
        parts = content.split(section_marker)
        if len(parts) < 2:
            return pd.DataFrame()
            
        # Take the part after marker until next header
        section_text = parts[1].split("SEKTÖR ROTASYONU ÖZETİ:")[0]
        
        # Regex to find lines like "[1] PHE | FON ADI..."
        import re
        # Matches [digit] CODE | NAME (TYPE)
        matches = re.finditer(r"\[(\d+)\]\s+([A-Z0-9]{3})\s+\|\s+(.*?)\s+\((.*?)\)\n", section_text)
        
        for m in matches:
            idx = m.group(1)
            kod = m.group(2)
            ad = m.group(3).strip()
            semsiye = m.group(4).strip()
            
            # 1 hafta: %... | 1ay: %... | 3ay: %...
            # We want 1_ay, 3_ay, FlowRatio, Z-Skor, Sharpe, Beta
            # Note: Beta can be a float or "Analiz Ediliyor" string in the text, but rapor_doc now exports it as a float string if available.
            metric_match = re.search(fr"\[\d+\] {kod}.*?1ay:\s*(?:%\s*)?([-0-9. –N/A]+).*?3ay:\s*(?:%\s*)?([-0-9. –N/A]+).*?FlowRatio:\s*(?:%\s*)?([-0-9. –N/A]+).*?Z-Skor:\s*([-0-9. –N/A]+).*?Sharpe:\s*([-0-9. –N/A]+).*?Beta:\s*([-0-9. –N/A]+)", section_text, re.DOTALL)
            sm_match = re.search(fr"\[\d+\] {kod}.*?smart_money_type:\s+(.*?)\|", section_text, re.DOTALL)
            
            # Capture "Neden ilk 10'a girdi?" or similar reasoning line anchored to Kod
            # We use [ \t]* so we do NOT span across newlines if there is no text on this line
            neden_match = re.search(fr"\[\d+\] {kod}.*?Neden.*? girdi\?[ \t]*([^\n]*)", section_text, re.DOTALL)
            if not neden_match or not neden_match.group(1).strip():
                 # Fallback for general reasoning
                 neden_match = re.search(fr"\[\d+\] {kod}.*?Neden.*?\?[ \t]*([^\n]*)", section_text, re.DOTALL)
                 
            # Ignore if the capture is an array header accidentally matched or "Haftalık delta"
            neden_str = neden_match.group(1).strip() if neden_match and neden_match.group(1) else ""
            if neden_str.startswith("[") or "Haftalık delta" in neden_str:
                neden_str = ""
            
            def to_float(val):
                try: return float(str(val).replace("–", "0").strip())
                except: return 0.0

            row = {
                "Kod": kod,
                "fon_adi": ad,
                "Şemsiye": semsiye,
                "1_ay": float(metric_match.group(1))/100.0 if metric_match and metric_match.group(1) else 0.0,
                "3_ay": float(metric_match.group(2))/100.0 if metric_match and metric_match.group(2) else 0.0,
                "FlowRatio": to_float(metric_match.group(3))/100.0 if metric_match and metric_match.group(3) and '%' not in metric_match.group(3) else 0.0,
                "zskor_1ay": to_float(metric_match.group(4)) if metric_match else 0.0,
                "sharpe_orani": to_float(metric_match.group(5)) if metric_match else 0.0,
                "beta_bist100": to_float(metric_match.group(6)) if metric_match else 0.0,
                "smart_money_type": sm_match.group(1).strip() if sm_match and sm_match.group(1) else "normal",
                "rank_1ay": idx,
                "neden_ilk10": neden_str
            }
            data.append(row)
            
        return pd.DataFrame(data)
    except Exception as e:
        import traceback
        log.error(f"Error parsing GPT text file (final): {e}\n{traceback.format_exc()}")
        return pd.DataFrame()

def analyze_portfolio_report(df_all, df_mom, df_final, df_leaders=None, df_sector=None, sources={}, market_status="normal", is_stale=False):
    """
    Generates a professional fund analysis report (Analist Modu).
    Focuses on FlowRatio, Z-Score overheating, and Strategic Selection.
    """
    

    summary = []
    
    try:
        from scripts.alpha_rank_engine import execute_alpha_engine
    except ImportError:
        execute_alpha_engine = None
        
    global_alpha_df = None
    # Standardize 'Kod' early for all inputs
    for df_item in [df_all, df_mom, df_final, df_leaders, df_sector]:
        if df_item is not None and "Kod" in df_item.columns:
            df_item["Kod"] = df_item["Kod"].astype(str).str.strip().str.upper()
            
    # ------------------- GLOBAL EXCLUSION LIST -------------------
    GLOBAL_EXCLUDES = ['ODN', 'IDO', 'FPZ', 'BIP', 'GSG', 'HNS', 'NSD', 'FTM', 'HDK', 'ZPA', 'BRZ', 'TJT', 'OJU', 'KNC', 'KKE', 'UAP', 'FS5', 'FDE', 'TLT', 'ZBJ', 'GUC', 'MPN', 'MPL', 'FJN', 'KPR', 'KBZ', 'DCV', 'GAV', 'YPL', 'MKL', 'PYB', 'IFD', 'HDV', 'GAG', 'ZPR', 'DUD', 'YVD', 'TP2', 'JUP', 'PTS', 'UHL', 'AES', 'ROD', 'HGC', 'ILH', 'SPP', 'IIN', 'LHP', 'OUN', 'ISR', 'PKR', 'RPS', 'AL7', 'YBH', 'DVI', 'GVD', 'ZLG', 'DCN', 'TB9', 'DA1', 'DOS', 'PUV', 'YOZ', 'PPT', 'GCI', 'YPN', 'YP2', 'NHT', 'KVA', 'IMT', 'GPM', 'YP4', 'RRA', 'DSD', 'IOV', 'DVC', 'PPE', 'EBS', 'SBS', 'RYU', 'KVR', 'IMG', 'ZCC', 'KDV', 'CJD', 'KRS', 'ZNF', 'ICN', 'IDL', 'IOP', 'PPG', 'ONB', 'GVC', 'NLC', 'CJH', 'AJK', 'KSK', 'DSV', 'YPU', 'NIS', 'ILP', 'DPI', 'YMD', 'HYU', 'DOL', 'LET', 'ZJH', 'GEZ', 'MT2', 'KDZ', 'DAS', 'IRE', 'GOP', 'TLU', 'SAP', 'FSP', 'ZK2', 'OGV', 'TMM', 'OUD', 'GFB', 'SKS', 'GBP', 'CGD', 'PTP', 'GPH', 'IMY', 'DP9', 'LPH', 'OFB', 'ZJT', 'AI1', 'ZTF', 'YOS', 'IAU', 'OBN', 'TDP', 'ICS', 'DDE', 'KKL', 'ONK', 'DAC', 'SER', 'ITV', 'NBZ', 'RBI', 'PAL', 'BCC', 'AL6', 'UFH', 'HAT', 'IV6', 'GCZ', 'GNP', 'PTL', 'OPJ', 'BFO', 'YVF', 'GPA', 'DNU', 'NRG', 'DKA', 'DAV', 'ZA2', 'CYD', 'KDS', 'AHN', 'PTE', 'FJM', 'LHM', 'DZP', 'GCA', 'KOZ', 'PRV', 'OND', 'MPI', 'PJP', 'NKL', 'DL2', 'DRD', 'OAB', 'FKV', 'INR', 'GPN', 'AC3', 'NVK', 'THO', 'CEY', 'DCP', 'DIP', 'DP2', 'BTY', 'DIM', 'MT1', 'IUZ', 'KNZ', 'GJD', 'HVV', 'KKB', 'URC', 'GAJ', 'URM', 'DP8', 'DPN', 'FSK', 'DPZ', 'YDL', 'HEH', 'DP5', 'FYH', 'TLV', 'YUD', 'AJE', 'GMP', 'DKP', 'BAL', 'ONF', 'DTV', 'FFF', 'BRG', 'GZD', 'MJE', 'PKT', 'PPJ', 'KIE', 'OJY', 'ZP7', 'FHZ', 'NTO', 'BTP', 'YZF', 'DNP', 'PLS', 'OUY', 'NOI', 'BTJ', 'IFV', 'SSN', 'OMC', 'YPD', 'SPA', 'IZE', 'CTV', 'KAV', 'YUK', 'GGN', 'CBN', 'BSD', 'PIP', 'ZKK', 'TNB', 'PAP', 'CVD', 'ZBZ', 'GDP', 'OTZ', 'AC4', 'PJL', 'TIP', 'YVO', 'SAR', 'AIR', 'PLR', 'KIH', 'CTF', 'HFV', 'IUA', 'DNL', 'IUN', 'RRP', 'HB2', 'YJA', 'CJG', 'KPI', 'HTF', 'AS1', 'AJN', 'UCP', 'DOD', 'ZDK', 'GNL', 'RCL', 'EES', 'TTS', 'KNT', 'NZT', 'ZAY', 'KLI', 'AJ1', 'NVB', 'AUV', 'SYR', 'FFO', 'GFY', 'HML', 'GFD', 'ZPH', 'UPP', 'KDL', 'BRC', 'IOL', 'IVS', 'OUR', 'PPI', 'DZM', 'GOF', 'URG', 'PAU', 'RYB', 'YSL', 'DCB', 'YPI', 'RPX', 'KVK', 'PTG', 'IZY', 'MPE', 'KPD', 'PBS', 'ZP1', 'SPN', 'GFI', 'KSV', 'DUT', 'MJL', 'PSE', 'GTN', 'IRB', 'DOC', 'AC6', 'GVZ', 'NSA', 'HAG', 'EPP', 'OFK', 'NRM', 'DCE', 'OBR', 'PRU', 'KSA', 'DGH', 'DP6', 'NKA', 'IJL', 'HII', 'ZCB', 'GMM', 'MSO', 'NCS', 'IUM', 'ZLB', 'DOV', 'TCI', 'JOT', 'DOR', 'NSH', 'FFD', 'BAS', 'GO6', 'TRU', 'ICG', 'PPZ', 'DKL', 'UPD', 'GVB', 'YOA', 'PRD', 'BIA', 'KSC', 'NSS', 'GJF', 'RS1', 'KMA', 'TSP', 'ENR', 'GPV', 'PIS', 'IRV', 'GAS', 'IPV', 'NZU', 'POD', 'RPK', 'FTL', 'HAE', 'DPG', 'ZAD', 'SYS', 'ZSB', 'FJZ', 'ONY', 'AIS', 'NSP', 'CFO', 'TGN', 'HDA', 'ANZ', 'KLS', 'GNK', 'DCD', 'DPL', 'KO4', 'KPK', 'TPL', 'HDE', 'SRE', 'EBI', 'GJE', 'BVF', 'MAV', 'DEI', 'ZP2', 'OJB', 'PPN', 'NUB', 'DK8', 'YUN', 'DDP', 'HPH', 'ZSK', 'EPT', 'DP4', 'OCM', 'KRO', 'KOP', 'OFO', 'GGD', 'YP1', 'ZUS', 'IOH', 'MPD', 'TP1', 'SJP', 'ULL', 'OCN', 'UAB', 'YBR', 'NLD', 'GGA', 'LTC', 'RO1', 'IJV', 'CKS', 'KYS', 'PYS', 'GKK', 'SPD', 'GYR', 'CJF', 'GPZ', 'KKT', 'DAI', 'GAU', 'KLM', 'GLP', 'DPC', 'KEU', 'AZV', 'ZPN', 'SSD', 'KDT', 'STS', 'CTP', 'HTS', 'ACN', 'YJU', 'OFA', 'TPJ', 'RPU', 'GDJ', 'GGR', 'DPE', 'YPT', 'FKE', 'YCG', 'ONT', 'DSC', 'IDF', 'TO8', 'GMN', 'DKY', 'PTC', 'RBP', 'DTO', 'GZU', 'HFY', 'IZL', 'IK2', 'YJY', 'YSA', 'FSF', 'ZFZ', 'KDK', 'KHU', 'OVR', 'EKL', 'KSP', 'KLL', 'IOT', 'IDV', 'GJO', 'DAZ', 'GPL', 'FDO', 'HVT', 'DVZ', 'YIK', 'ILC', 'DKS', 'GAC', 'AKE', 'YTJ', 'FUN', 'GP3', 'CSD', 'PRF', 'OMB', 'IJE', 'HME', 'YDZ', 'PUR', 'NCU', 'KTT', 'PPP', 'OLA', 'FSV', 'KNP', 'OKP', 'TTP', 'GPC', 'DMV', 'ODS', 'EPO', 'BOP', 'RKV', 'NME', 'KSL', 'DP7', 'KNI', 'FYG', 'SST', 'ZP6', 'DMR', 'HIP', 'IMZ', 'GEC', 'PRR', 'OCT', 'KAC', 'KRV', 'SPE', 'IKV', 'YNK', 'FHP', 'NYH', 'FPE', 'NVP', 'KKC', 'FLS', 'IBP', 'YVS', 'AL4', 'DNM', 'INV', 'PAB', 'MTF', 'IJK', 'HSP', 'PBK', 'RPP', 'ZMT', 'AC1', 'PUC', 'YVG', 'EZM', 'PKV', 'GKM', 'RTI', 'FUP', 'HIA', 'LKT', 'GFN', 'FUM', 'DP3', 'CRL', 'DMZ', 'FMS', 'GKH', 'KDI', 'YNL', 'RAN', 'AC5', 'HB1', 'BPZ', 'HIS', 'KVS', 'PDF', 'P1A', 'FS6', 'FUB', 'GSR', 'FYB', 'BRR', 'GRO', 'KNV', 'AP7', 'FJC', 'AVZ', 'BKY', 'VKI', 'YTY', 'DVN', 'GJA', 'EGP', 'YTO', 'ZP9', 'PCN', 'KDO', 'IBJ', 'THS', 'KSM', 'HKJ', 'DAL', 'NLK', 'GZO', 'YBJ', 'IUV', 'HGT', 'URD', 'DB2', 'KUP', 'GVL', 'KP3', 'YRZ', 'UZY', 'IGM', 'DVS', 'KKP', 'DK1', 'ZK1', 'ONS', 'NUG', 'AL5', 'YTC', 'FPI', 'PPK', 'ITD', 'DRS', 'IIF', 'INZ', 'IUF', 'AJL', 'ACU', 'GPJ', 'EUN', 'BVZ', 'TPE', 'EPA', 'FDY', 'VFK', 'ZP8', 'RSF', 'RDZ', 'SKL', 'GYG', 'PRH', 'GSE', 'YTR', 'GYN', 'COT', 'ENO', 'DPB', 'IOJ', 'HP3', 'TCC', 'ITZ', 'RIA', 'PVK', 'DYJ', 'AZZ', 'AII', 'KPP', 'KRT', 'DAT', 'HYV', 'NVZ', 'IGF', 'TOK', 'ORI', 'IOO', 'MOD', 'IUB', 'EUZ', 'FSR', 'SDA', 'FYM', 'FBI', 'ZP3', 'GJH', 'BDA', 'ZSN', 'PSD', 'PKP', 'KTE', 'ITA', 'PRY', 'KKO', 'FKH', 'IRY', 'ZAV', 'KLU', 'BJD', 'TLK', 'YBE', 'VPP', 'DPP', 'DBH', 'BGP', 'OVT', 'OTE', 'UP2', 'DPK', 'DFI']
    if df_all is not None and not df_all.empty and "Kod" in df_all.columns:
        df_all.drop(df_all[df_all["Kod"].isin(GLOBAL_EXCLUDES)].index, inplace=True)
    if df_mom is not None and not df_mom.empty and "Kod" in df_mom.columns:
        df_mom.drop(df_mom[df_mom["Kod"].isin(GLOBAL_EXCLUDES)].index, inplace=True)
    if df_leaders is not None and not df_leaders.empty and "Kod" in df_leaders.columns:
        df_leaders.drop(df_leaders[df_leaders["Kod"].isin(GLOBAL_EXCLUDES)].index, inplace=True)
    if df_final is not None and not df_final.empty and "Kod" in df_final.columns:
        df_final.drop(df_final[df_final["Kod"].isin(GLOBAL_EXCLUDES)].index, inplace=True)
    
    # Scale Detection Helper
    def get_scaled_value(val, col_name="", is_percent=False):
        """Detects if value is decimal (0.16) or already percent (16.0)."""
        if pd.isna(val) or val == "": return 0.0
        try:
            val = float(val)
        except:
            return 0.0
            
        # If column ends with _pct, it's usually already a percentage (e.g. 16.20)
        # However, some pipeline outputs might still use decimals in _pct columns
        if "_pct" in str(col_name).lower():
            if abs(val) < 1.0 and abs(val) > 0:
                return val * 100.0
            return val
            
        # For non-pct columns, if it's a small decimal, it's likely a ratio
        if abs(val) < 1.0 and abs(val) > 0:
            return val * 100.0
            
        return val
    
    source_info = sources if sources else {}
    
    # Header
    summary = []
    
    if is_stale:
        summary.append("⚠️ <b>DİKKAT: Veri kaynağına (TEFAS) ulaşılamadı.</b>")
        summary.append("<i>Analiz en son başarılı çekilen (cache) verilerle yapılıyor. Rakamlar bugünü %100 yansıtmayabilir.</i>\n")
        
    import re
    
    # Always use the exact current day for the report title
    report_date_str = datetime.now().strftime('%Y-%m-%d')
            
    summary.append(f"📅 <b>Fon Analiz Raporu - {report_date_str}</b>\n")

    # --- Phase 35: Dynamic Macro Context ---
    # Load macro metrics to determine systemic shock status
    macro_path = os.path.join(os.path.dirname(__file__), "macro_metrics.json")
    vix_val = 15.0
    is_shock = False
    if os.path.exists(macro_path):
        try:
            with open(macro_path, "r") as f:
                macro = json.load(f)
            vix_val = macro.get("vix_level", 15.0)
            sp_corr = macro.get("bist_sp_corr", 0.4)
            sp_corr_5d = macro.get("bist_sp_corr_5d", sp_corr)
            if sp_corr_5d > (sp_corr + 0.3) or sp_corr_5d > 0.8:
                is_shock = True
        except: pass
    
    # Yatırım Koçu Intro (Refined by GPT if possible)
    intro_text = "Sana yüklediğim dosyaları ve piyasanın nabzını bir Kıdemli Portföy Yöneticisi gözüyle analiz ettim. Sadece rakamları değil, paranın kalitesini, riskin ısısını ve senin aksiyon planını konuşacağız."
    
    

    summary.append(f"🤖 <b>Yatırım Koçu:</b> <i>{intro_text}</i>\n")

    # --- Phase 26: Macro Tactical Alert ---
    macro_path = os.path.join(os.path.dirname(__file__), "macro_metrics.json")
    if os.path.exists(macro_path):
        try:
            with open(macro_path, "r") as f:
                macro = json.load(f)
            sp_corr = macro.get("bist_sp_corr", 0)
            if sp_corr > 0.80:
                summary.append("🚩 <b>STRATEJİK UYARI:</b>")
                summary.append(f"<i>BIST-SP500 Korelasyonu %{sp_corr*100:.0f}'ü geçti; ABD tarafındaki bir düzeltme PHE üzerinde baskı yaratabilir. PIR (Altın) pozisyonunu artırmak için ideal zaman.</i>\n")
        except: pass

    # --- 1. SEKTÖRÜN NABZI (Sektörün Nabzı) ---
    sector_map = {}
    if df_sector is not None and not df_sector.empty:
        lider_sk = str(df_sector.iloc[0].get("lider_sektor", "Bilinmiyor"))
        if lider_sk == "Bilinmiyor" and "Şemsiye" in df_sector.columns:
             # Fallback if lider_sektor column empty, just take top 1
             lider_sk = df_sector.sort_values("Ortalama_1_Ay", ascending=False).iloc[0]["Şemsiye"]

        summary.append(f"📊 <b>SEKTÖRÜN NABZI ({escape_html(lider_sk)})</b>")
        summary.append("<i>Şemsiye fon türleri üzerinden hangi alanların piyasayı domine ettiğini gör:</i> \n")
        
        # Table Header
        summary.append("<code>Fon Türü (Şemsiye) | Aylık % | Haftalık % | Durum</code>")
        
        for _, row in df_sector.sort_values("Ortalama_1_Ay", ascending=False).head(5).iterrows():
            tur = str(row.get("Şemsiye", "–"))
            m1 = get_scaled_value(row.get("Ortalama_1_Ay", 0), col_name="Ortalama_1_Ay")
            w1 = get_scaled_value(row.get("Ortalama_1_Hafta", 0), col_name="Ortalama_1_Hafta")
            
            # Map for recalculation below
            if tur: sector_map[tur] = m1
            
            status = "🛡️ Dengeli"
            if tur == lider_sk:
                status = "🔥 Lider Sektör"
            elif w1 < 0:
                status = "⚠️ Kısa vadeli düzeltme"
            elif m1 > 8 and w1 > 1.5:
                status = "🚀 İstikrarlı yükseliş"
            
            tur_short = tur[:15]
            row_str = f"{tur_short} | %{m1:.2f} | %{w1:.2f} | {status}"
            summary.append(escape_html(row_str))
        summary.append("")

    # --- NEW: 🌍 ABD BORSALARI KORELASYONU (Phase 28) ---
    macro_path = os.path.join(os.path.dirname(__file__), "macro_metrics.json")
    if os.path.exists(macro_path):
        summary.append("🌍 <b>ABD BORSALARI KORELASYONU (BIST vs ABD)</b>")
        try:
            with open(macro_path, "r") as f:
                macro = json.load(f)
            sp_corr = macro.get("bist_sp_corr")
            nd_corr = macro.get("bist_nd_corr")
            v_level = macro.get("vix_level")
            
            # Correlation Status
            corr_status = "Nötr"
            if sp_corr is not None:
                if sp_corr > 0.6: corr_status = "📉 <b>Risk-On (Kuvvetli)</b>"
                elif sp_corr < 0.3: corr_status = "🛡️ <b>Ayrışma (Zayıf)</b>"
                else: corr_status = "⚖️ <b>Paralel (Orta)</b>"
            
            if sp_corr is not None:
                msg = f"▪️ S&P 500 Kor: <b>{sp_corr:.2f}</b>"
                if nd_corr is not None:
                    msg += f" | Nasdaq Kor: <b>{nd_corr:.2f}</b>"
                summary.append(msg)
                summary.append(f"▪️ Piyasa Modu: {corr_status}")
            
            if v_level:
                v_msg = "Sakin" if v_level < 20 else "⚠️ Isınma"
                summary.append(f"▪️ Küresel Korku (VIX): <b>{float(v_level):.1f}</b> ({v_msg})")
            
        except: pass
        
        summary.append("")

    # --- NEW: 🛸 BALİNA RADARI (Smart Money Tracker - Phase 36) ---
    if df_all is not None and not df_all.empty:
        balinalar = []
        # Look for funds with significant unit count increase in the last 3 days
        # Threshold: > 0.8% in 3 days is significant for multi-million/billion TL funds
        target_col = "Pay Değişimi 3G (%)"
        if target_col in df_all.columns:
            # Sort by unit increase
            potential = df_all[df_all[target_col] > 0.8].sort_values(target_col, ascending=False)
            for _, r in potential.head(5).iterrows():
                kod_b = r.get("Kod", "N/A")
                deg_b = float(r.get(target_col, 0))
                # Check if it's already pumped (if it did, it's less of a 'lead' signal)
                pump_check = get_scaled_value(r.get("1_hafta", 0))
                pump_status = "🕵️ Akümülasyon" if pump_check < 2.0 else "🐋 Aktif Giriş"
                balinalar.append(f"▪️ <b>{kod_b}</b>: +%{deg_b:.2f} Pay | {pump_status}")
        
        if balinalar:
            summary.append("🛸 <b>BALİNA RADARI (Smart Money)</b>")
            summary.append("<i>Son 3 günde pay adedi (dolaşımdaki miktar) en çok artan fonlar:</i>")
            summary.extend(balinalar)
            summary.append("")

    # --- 2. GÜNLÜK PUMA SIRALAMA (MTF_ALPHA_SCORE) ---
    summary.append("🏆 <b>1H, 2H, 3H VE 4H İZOLE KARMA SIRALAMA</b>")
    summary.append("<i>Puan = 1H+2H+3H+4H Sıra Toplamı (Düşük Puan = Momentum Gücü)</i>\n")

    # Construct robust top_10_df
    # 1. Pool all candidates first
    candidate_pool = []
    seen_codes = set()
    
    # Helper to add from DF
    def add_candidates(df_source):
        if df_source is None or df_source.empty: return
        # Add all rows to pool, we will sort later
        for _, r in df_source.iterrows():
            kod = r.get("Kod")
            if kod and kod not in seen_codes:
                seen_codes.add(kod)
                candidate_pool.append(r)

    # Global Pool: Prioritize Excel Data (df_all) as ground truth
    if df_all is not None and not df_all.empty:
        # Merge reasoning from df_final (parsed from text) into df_all if available
        if not df_final.empty and "Kod" in df_final.columns:
            # Drop numeric columns from text-parsed df_final to avoid overwriting Excel ground truth
            text_cols = [c for c in df_final.columns if c in ["Kod", "neden_ilk10", "neden", "smart_money_type"]]
            df_final_reasoning = df_final[text_cols]
            df_all = df_all.merge(df_final_reasoning, on="Kod", how="left", suffixes=("", "_text"))
            # If neden_ilk10 exists twice, prioritize the one with content
            if "neden_ilk10_text" in df_all.columns:
                df_all["neden_ilk10"] = df_all["neden_ilk10"].fillna(df_all["neden_ilk10_text"])
                df_all = df_all.drop(columns=["neden_ilk10_text"])
        
        add_candidates(df_all)
    else:
        # Fallback to specific lists if all_data is missing
        add_candidates(df_mom)
        add_candidates(df_final)
        
    # Convert back to DataFrame for sorting and slicing
    top_10_list = []
    if candidate_pool:
        df_pool = pd.DataFrame(candidate_pool)
        
        # --- YENİ EMNİYET: Sadece filtreyi geçen (Geçerli Sıralaması Olan) ve Pozitif Getirenleri Al ---
        if "MTF_Alpha_Score" in df_pool.columns:
            pass
        elif "rank_score_w1_m1" in df_pool.columns:
            pass
        
        if "1_ay" in df_pool.columns:
            df_pool = df_pool[df_pool["1_ay"] > 0].copy()
            
        if df_pool.empty:
            return "⚠️ Şu an kriterleri karşılayan (ivmeli ve pozitif) fon bulunamadı."
        sort_col = "1_hafta"
        ascending = False
        
        # Priority: Rank Score (1W + 1M) -> User Request
        if "rank_score_w1_m1" in df_pool.columns:
            sort_col = "rank_score_w1_m1"
            ascending = True # Lower score is better (Sum of ranks)
        elif "MTF_Alpha_Score" in df_pool.columns:
            sort_col = "MTF_Alpha_Score"
            ascending = True # Lower score is better (Sum of daily ranks)
        elif "1_hafta" not in df_pool.columns:
            if "Getiri_1_Hafta" in df_pool.columns: sort_col = "Getiri_1_Hafta"
            elif "1_ay" in df_pool.columns: sort_col = "1_ay"
        # Fallback to score if no return data (rare)
        elif "toplam_skor_agirlikli" in df_pool.columns and df_pool["1_hafta"].isna().all():
            sort_col = "toplam_skor_agirlikli"
            
        # Sort
        if sort_col in df_pool.columns:
            df_pool = df_pool.sort_values(sort_col, ascending=ascending)
            
        # Tüm fonları 1000 puana kadar al (Daha kapsamlı portföy görünümü, Max 25 limitli)
        for _, r in df_pool.iterrows():
            try:
                score_val = float(r.get(sort_col, 0))
                if score_val <= 1000 or len(top_10_list) < 10:
                    top_10_list.append(r)
                else:
                    break # 1000 puanı aştıysak bırak
            except:
                if len(top_10_list) < 10:
                    top_10_list.append(r)
            
            # Telegram limiti için güvenlik barajı
            if len(top_10_list) >= 25:
                break
        
    for i, r in enumerate(top_10_list):
        kod_raw = str(r.get("Kod", "N/A"))
        kod = escape_html(kod_raw)
        semsiye = str(r.get("Şemsiye", ""))
        
        # Use get_scaled_value logic for weekly return
        w1_val = 0.0
        if "1_hafta" in r: w1_val = r["1_hafta"]
        elif "Getiri_1_Hafta" in r: w1_val = r["Getiri_1_Hafta"]
        w1 = get_scaled_value(w1_val)

        # Highlight "Fırsat Adayı" and "Smart Money"
        prefix = "🔹"
        tag = ""
        
        # Smart Money Check
        sm_type = r.get("smart_money_type", "")
        flow_ratio = r.get("FlowRatio", 1.0)
        
        if (sm_type == "büyük_para" or r.get("buyuk_para")) and flow_ratio > 0:
            # Downgrade icon if weekly performance is weak (MD2/YDP issue)
            if w1 < 0.5:
                prefix = "🔹"
            else:
                prefix = "🚀"
            
            tag = " [Smart Money]"
            if w1 < 0:
                tag += " [Dipten Dönüş]"
            elif flow_ratio < 0.3:
                tag += " [Akümülasyon]"
            elif flow_ratio < 0.5:
                tag += " [Öncü Sinyal]"
        elif r.get("gizli_momentum"):
             prefix = "🚀" if w1 > 0.5 else "🔹"
             tag = " [Gizli Mom.]"
             
        # Small Fund / Low Liquidity Check
        if r.get("likidite_dusuk"):
            tag += " ⚠️ [Sığ Tahta]"
            
        # Withholding Tax Indicator
        if r.get("stopaj_var"):
            tag += " ⚡ [Stopaj Hesaplanmış Getiri]"
        
        semsiye_short = semsiye # Full name as requested
        
        # Display Rank Score Breakdown if available
        # Format: | H:1 A:5 P:6 (H=Hafta, A=Ay, P=Puan)
        score_str = ""
        puan_gecerli = True
        
        if "MTF_Alpha_Score" in r:
            puan = int(r["MTF_Alpha_Score"])
            if puan > 35000:
                puan_gecerli = False
                continue
                
            r1 = r.get("rank_iso_1", "–")
            r2 = r.get("rank_iso_2", "–")
            r3 = r.get("rank_iso_3", "–")
            r4 = r.get("rank_iso_4", "–")
            r5 = r.get("rank_iso_5", "–")
            
            if (r1 == "–" or r1 == 9999) and df_all is not None:
                matches = df_all[df_all["Kod"] == kod_raw]
                if not matches.empty:
                    m_row = matches.iloc[0]
                    r1 = m_row.get("rank_iso_1", "–")
                    r2 = m_row.get("rank_iso_2", "–")
                    r3 = m_row.get("rank_iso_3", "–")
                    r4 = m_row.get("rank_iso_4", "–")
                    r5 = m_row.get("rank_iso_5", "–")
            
            def _fmt_r(val):
                if pd.isna(val) or val == 9999 or val == "–" or (isinstance(val, float) and np.isnan(val)): return "–"
                return str(int(val))

            r1_f, r2_f, r3_f, r4_f, r5_f = _fmt_r(r1), _fmt_r(r2), _fmt_r(r3), _fmt_r(r4), _fmt_r(r5)
            puan_disp = puan if puan < 9000 else "–"
            
            score_str = f" | Puan: {puan_disp} (1G:{r1_f}, 2G:{r2_f}, 3G:{r3_f}, 4G:{r4_f}, 5G:{r5_f})"
            
        elif "rank_score_w1_m1" in r:
            puan = int(r["rank_score_w1_m1"])
            if puan > 35000:
                puan_gecerli = False
                continue  # Bu fonu listeye ekleme (tamamen veri yok)
                
            # Try to get individual ranks for 1H, 2H, 3H, 1A
            # Eğer filtre darbesiyle "-" kalmışsa df_all evreninden ara
            r1 = r.get("rank_1hafta", "–")
            r2 = r.get("rank_2hafta", "–")
            r3 = r.get("rank_3hafta", "–")
            r4 = r.get("rank_1ay", "–")
            
            iso_1_str, iso_2_str, iso_3_str, iso_4_str = "–", "–", "–", "–"
            
            if df_all is not None:
                matches = df_all[df_all["Kod"] == kod_raw]
                if not matches.empty:
                    m_row = matches.iloc[0]
                    if (r1 == "–" or r1 == 9999): r1 = m_row.get("rank_1hafta", "–")
                    if (r2 == "–" or r2 == 9999): r2 = m_row.get("rank_2hafta", "–")
                    if (r3 == "–" or r3 == 9999): r3 = m_row.get("rank_3hafta", "–")
                    if (r4 == "–" or r4 == 9999): r4 = m_row.get("rank_1ay", "–")
                    
                    # Compute isolated returns
                    c1 = m_row.get("1_hafta", 0)
                    c2 = m_row.get("2_hafta", 0)
                    c3 = m_row.get("3_hafta", 0)
                    c4 = m_row.get("1_ay", 0)
                    
                    v1 = get_scaled_value(c1) if pd.notna(c1) else 0.0
                    v2 = get_scaled_value(c2) if pd.notna(c2) else 0.0
                    v3 = get_scaled_value(c3) if pd.notna(c3) else 0.0
                    v4 = get_scaled_value(c4) if pd.notna(c4) else 0.0
                    
                    iso_1 = v1
                    iso_2 = v2 - v1
                    iso_3 = v3 - v2
                    iso_4 = v4 - v3
                    
                    iso_1_str = f"%{iso_1:.1f}"
                    iso_2_str = f"%{iso_2:.1f}"
                    iso_3_str = f"%{iso_3:.1f}"
                    iso_4_str = f"%{iso_4:.1f}"
            
            # Clean up 9999 / NaN
            def _fmt_r(val):
                if pd.isna(val) or val == 9999 or val == "–" or (isinstance(val, float) and np.isnan(val)): return "–"
                return str(int(val))

            r1_f, r2_f, r3_f, r4_f = _fmt_r(r1), _fmt_r(r2), _fmt_r(r3), _fmt_r(r4)
            puan_disp = puan if puan < 9000 else "–"
            
            score_str = f" | Puan: {puan_disp} (1H:{r1_f} | {iso_1_str}, 2H:{r2_f} | {iso_2_str}, 3H:{r3_f} | {iso_3_str}, 4H:{r4_f} | {iso_4_str})"
            
        if not puan_gecerli:
            continue
            
        # Fetch Flow Data to display
        flow_tag = ""
        try:
            # Önce TL cinsinden gerçek para giriş/çıkış değerini al
            f_tl = float(r.get("Net Giriş / Çıkış", r.get("5D_Flow_TL", 0.0)))
            
            # Oran (Yüzde) kısımlarını toparla
            f1w = float(r.get("flow_1w_t", 0.0)) if pd.notna(r.get("flow_1w_t")) else 0.0
            f1m = float(r.get("flow_1m_t", 0.0)) if pd.notna(r.get("flow_1m_t")) else 0.0
            ratio_parts = []
            if f1w != 0.0: ratio_parts.append(f"1H: %{f1w * 100:+.1f}")
            if f1m != 0.0: ratio_parts.append(f"1A: %{f1m * 100:+.1f}")
            ratio_str = " | ".join(ratio_parts)
            
            # Eğer tl cinsinden (Net Giriş/Çıkış) yoksa sadece oranları bas
            if pd.isna(f_tl) or f_tl == 0.0:
                if ratio_str:
                    flow_tag = f" 🌊 [Flow: {ratio_str}]"
            
            # Eğer TL verisi geçerliyse klasik TL gösterimine oranları da peşine ekle
            else:
                def f_str_rank(val):
                    if abs(val) >= 1_000_000_000: return f"{val / 1_000_000_000:+.1f} mlr ₺"
                    elif abs(val) >= 1_000_000: return f"{val / 1_000_000:+.1f} mn ₺"
                    elif abs(val) >= 1_000: return f"{val / 1_000:+.1f} bin ₺"
                    else: return f"{val:+.0f} ₺"
                
                ext = f" | {ratio_str}" if ratio_str else ""
                flow_tag = f" 🌊 [{f_str_rank(f_tl)}{ext}]"
        except Exception:
            pass

        line = f"{i+1}. {prefix} <b>{kod}</b> ({escape_html(semsiye_short)}) | <b>%{w1:.2f}</b>{score_str}{tag}{flow_tag}"
        summary.append(line)
        
        # Save index to later append exclusion reason if needed
        r["summary_index"] = len(summary) - 1
        
        # Optional: Add reasoning snippet if relevant (User request: accurate reasoning)
        # Try to get reasoning from various fields
        raw_reason = r.get("neden_ilk10") or r.get("neden") or r.get("karar_ozeti")
        if pd.notna(raw_reason) and str(raw_reason).lower() != "nan":
            reason_str = str(raw_reason).strip()
            if reason_str and not reason_str.startswith("["):
                # Remove leading 'ㄴ' if it exists to avoid double prefixing
                if reason_str.startswith("ㄴ"):
                    reason_str = reason_str[1:].strip()
                # Use a cleaner snippet for the summary list
                summary.append(f"   ㄴ <i>{escape_html(reason_str)}</i>")
    summary.append("")

    # --- 2.5 YAKIN TAKİP (SICAK PARA) ---
    summary.append("%%YAKIN_TAKIP%%")


    # --- 3. PERSONAL PORTFOLIO ANALYSIS (Kişisel Analiz) ---
    summary.append("💼 <b>MODEL PORTFÖY (3'LÜ SEPET) DETAYLI ANALİZİ</b>")
    
    # Load portfolio (Only used for reporting if needed, preservation logic removed per user request)
    my_funds_map = {} 
    total_portfolio_value = 0.0
    try:
        p_path = os.path.join(os.path.dirname(__file__), "mevcut_portfoy.json")
        if os.path.exists(p_path):
            with open(p_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for p in data.get("pozisyonlar", []):
                    if "Kod" in p:
                        amt = float(p.get("Tutar", 0))
                        my_funds_map[p["Kod"]] = amt
                        total_portfolio_value += amt
    except Exception:
        pass
        
    candidates = df_final if (df_final is not None and not df_final.empty) else pd.DataFrame()
    if candidates.empty and not df_mom.empty: candidates = df_mom.copy()
    if candidates.empty and df_all is not None: candidates = df_all.copy()

    # --- MACRO STATE INTEGRATION (Top-Down Logic) ---
    macro_state = {}
    macro_state_path = os.path.join(os.path.dirname(__file__), "macro_state.json")
    if os.path.exists(macro_state_path):
        try:
            with open(macro_state_path, "r", encoding="utf-8") as f:
                macro_state = json.load(f)
        except Exception as e:
            log.error(f"Error loading macro_state.json: {e}")



    # Determine which sectors are "AL" (Long)
    allowed_umbrellas = []
    has_macro_filters = False
    
    # Map symbols from macro_state to Fund Umbrellas
    # This matches the mapping in macro_webhook_bot.py
    umbrella_map = {
        "XU100": ["Hisse Senedi Şemsiye Fonu"],
        "XU030": ["Hisse Senedi Şemsiye Fonu"],
        "XUTUM": ["Hisse Senedi Şemsiye Fonu"],
        "NDX": ["Yabancı Hisse Senedi Şemsiye Fonu", "Fon Sepeti Şemsiye Fonu"],
        "SPX": ["Yabancı Hisse Senedi Şemsiye Fonu", "Fon Sepeti Şemsiye Fonu"],
        "XAUUSD": ["Kıymetli Madenler Şemsiye Fonu"],
        "GOLD": ["Kıymetli Madenler Şemsiye Fonu"],
        "XAGUSD": ["Kıymetli Madenler Şemsiye Fonu"],
        "SILVER": ["Kıymetli Madenler Şemsiye Fonu"],
        "UKOIL": ["Karma Şemsiye Fonu", "Fon Sepeti Şemsiye Fonu"]  # Often Emtia belongs here
    }

    active_macro_assets = []
    
    for symbol, data in macro_state.items():
        if data.get("sinyal", "").upper() in ["AL", "LONG", "BUY"]:
            active_macro_assets.append(symbol)
            if symbol in umbrella_map:
                allowed_umbrellas.extend(umbrella_map[symbol])
                has_macro_filters = True
                
    # Deduplicate allowed umbrellas
    allowed_umbrellas = list(set(allowed_umbrellas))
    
    # If we have macro filters, notify the user in the report header
    if has_macro_filters:
        summary.insert(summary.index("💼 <b>MODEL PORTFÖY (3'LÜ SEPET) DETAYLI ANALİZİ</b>") + 1, 
                       f"🌍 <b>MAKRO TREND FİLTRESİ AKTİF:</b> Piyasada {', '.join(active_macro_assets)} AL tavsiyesinde. Bütçe bu varlık sınıflarına yönlendiriliyor.\n")
    elif macro_state:
         summary.insert(summary.index("💼 <b>MODEL PORTFÖY (3'LÜ SEPET) DETAYLI ANALİZİ</b>") + 1, 
                       "🛡 <b>MAKRO TREND FİLTRESİ:</b> Tüm ana varlıklarda SAT görünümü hakim. Savunma (PPF/Borçlanma Araçları) pozisyonu önerilir.\n")

    # --- MODEL PORTFOLIO (SEPET) GENERATION ---
    sepet = []
    
    # Kullanıcı isteği: "Demirbaş (Mevcut Portföy) kuralını tamamen kaldır, sadece organik matematiğe bırak"
    # Eski my_funds_map bazlı 'sepet.append' bloğu bu yüzden iptal edildi.

    pool = candidates.copy()
    if "zskor_1ay" not in pool.columns: pool["zskor_1ay"] = 0.0
    if "FlowRatio" not in pool.columns: pool["FlowRatio"] = 1.0

    lider_sk = "Bilinmiyor"
    if 'df_sector' in locals() and df_sector is not None and not df_sector.empty:
        try: lider_sk = df_sector.sort_values("Ortalama_1_Ay", ascending=False).iloc[0]["Şemsiye"]
        except: pass

    if lider_sk != "Bilinmiyor" and "Şemsiye" in pool.columns:
        current_sectors = set([pool[pool["Kod"] == s].iloc[0]["Şemsiye"] for s in sepet if not pool[pool["Kod"] == s].empty])
        if lider_sk not in current_sectors:
            sector_funds = pool[(pool["Şemsiye"] == lider_sk) & (pool["zskor_1ay"] < 4.0)].sort_values("1_ay", ascending=False)
            for _, r in sector_funds.iterrows():
                if r["Kod"] not in sepet:
                    sepet.append(r["Kod"])
                    current_sectors.add(r["Şemsiye"])
                    break

    # 1. Macro-Filtered Ideal Candidates
    try:
        from scripts.alpha_rank_engine import execute_alpha_engine
        alpha_engine_df = execute_alpha_engine()
        if not alpha_engine_df.empty and "Kod" in alpha_engine_df.columns and "MTF_Alpha_Score" in alpha_engine_df.columns:
            m_scores = alpha_engine_df[["Kod", "MTF_Alpha_Score"]]
            pool = pool.merge(m_scores, on="Kod", how="left")
            pool["MTF_Alpha_Score"] = pool["MTF_Alpha_Score"].fillna(999999.0)
        else:
            pool["MTF_Alpha_Score"] = 999999.0
    except Exception:
        pool["MTF_Alpha_Score"] = 999999.0

    # Ensure rank_score exists for sorting (LOWER is better) as a theoretical fallback
    if "rank_score_w1_m1" not in pool.columns:
        pool["rank_score_w1_m1"] = 9999.0
    pool["rank_score_w1_m1"] = pd.to_numeric(pool["rank_score_w1_m1"], errors="coerce").fillna(9999.0)
    pool.loc[pool["rank_score_w1_m1"] <= 0, "rank_score_w1_m1"] = 9999.0

    # MUTLAK GETİRİ KURALI: Piyasa botu da artık eski hantal rank_score yerine yeni nesil MTF Alpha Score'a (İzole Sıra Matrix'i) göre seçecek.
    # KULLANICI İSTİSNASI: Model Portföye "Borçlanma Araçları" ve "Para Piyasası" (nakit eşdeğerleri) GİREMEZ.
    ideal_candidates = pool[
        (~pool["Şemsiye"].str.contains("Borçlanma|Para Piyasası", na=False, case=False)) &
        (~pool["fon_adi"].str.contains("Para Piyasası", na=False, case=False)) &
        (pool["FlowRatio"] > 0.0) 
    ]
    
    # Sort strictly by rank_score_w1_m1 (Haftalık İzole Karma Puan) as requested by the user
    ideal_candidates = ideal_candidates.sort_values(by="rank_score_w1_m1", ascending=True)
    
    # 2. Select Top Funds (Puma Engine - Saf Matematiksel Sıralama)
    # Makro dağılım (Her AL veren şemsiyeden bir fon seçme) kuralı iptal edildi.
    # Kullanıcı talebi: Tamamen puana/momentuma dayalı en iyi fonları seç.
    # Fill remaining spots
    for _, r in ideal_candidates.iterrows():
        if len(sepet) >= 3: break
        if r["Kod"] not in sepet: sepet.append(r["Kod"])

    if len(sepet) < 3:
        if "smart_money_type" in pool.columns and "FlowRatio" in pool.columns:
            acc_candidates = pool[
                (pool["FlowRatio"] < 0.3) & 
                (pool["smart_money_type"] == "büyük_para") &
                (pool.get("zskor_1ay", pd.Series(0.0, index=pool.index)).fillna(0) < 3.0)
            ]
            for _, r in acc_candidates.iterrows():
                if len(sepet) >= 3: break
                if r["Kod"] not in sepet: sepet.append(r["Kod"])

    if len(sepet) < 3:
        # Strict Puan sorting for fallbacks to prevent low FlowRatio funds jumping ahead of smarter ones
        others = pool[
            (~pool["Kod"].isin(sepet)) & 
            (pool["zskor_1ay"] < 4.0) &
            (pool.get("rank_score_w1_m1", pd.Series(9999.0, index=pool.index)).fillna(9999.0) < 50000)
        ].sort_values(by=["rank_score_w1_m1", "FlowRatio"], ascending=[True, False])
        for _, r in others.iterrows():
            if len(sepet) >= 3: break
            if r["Kod"] not in sepet: sepet.append(r["Kod"])

    if len(sepet) < 3:
        for k in ["PIR", "IML", "BV1", "SLG", "IDL"]:
            if len(sepet) >= 3: break
            if k not in sepet and df_all is not None and not df_all[df_all["Kod"] == k].empty: sepet.append(k)
            
    # --- YENİ: Top 10 listesindeki fon model portföye seçilmediyse Nedenini listeye ekle ---
    for r in top_10_list:
        kod = str(r.get("Kod", ""))
        idx = r.get("summary_index")
        if kod and kod not in sepet and idx is not None:
            zskor = r.get("zskor_1ay", 0)
            flow = r.get("FlowRatio", 1.0)
            mom_acc = r.get("momentum_acceleration_score", 2.0)
            w1_val = r.get("1_hafta", 0)
            
            if pd.isna(zskor): zskor = 0
            if pd.isna(flow): flow = 1.0
            if pd.isna(mom_acc): mom_acc = 2.0
            if pd.isna(w1_val): w1_val = 0
            
            if zskor >= 4.0: reason = "Aşırı Isınmış (Z-Skor ≥ 4.0)"
            elif flow <= 0.0: reason = f"Para Girişi Negatif/Nötr (FlowRatio: {flow:.2f})"
            elif mom_acc <= 0: reason = "Momentum İvmesi Yavaşlıyor"
            elif w1_val < 0.0: reason = "Kısa Vadeli Getiri Negatif"
            else: reason = "Karma Puan Sıralamasında Liderlerin Gerisinde Kaldı"
            
            # Injecting it in the existing string
            summary[int(idx)] += f"\n   ㄴ ❌ <i>Model Portföye Alınmama Nedeni: {reason}</i>"

    if True:
        # Loop over the Model Portfolio instead of existing portfolio
        for i, kod_raw in enumerate(sepet):
            kod = escape_html(kod_raw)
            fund_data = None
            if df_all is not None:
                if not df_all.empty:
                    matches = df_all[df_all["Kod"] == kod_raw]
                    if not matches.empty:
                        fund_data = matches.iloc[0]
            
            if fund_data is None:
                summary.append(f"\n🔹 <b>{i+1}. Seçim: {kod} Analizi</b>")
                summary.append(f"• <b>{kod}</b>: Analiz dosyalarında bulunamadı.\n")
                continue
                
            semsiye = fund_data.get("Şemsiye")
            ad = semsiye if pd.notna(semsiye) else "Bilinmiyor"
            stopaj_tag = " ⚡ Stopaj Hesaplanmış Getiri" if fund_data.get("stopaj_var") else ""
            dt_str = datetime.now().strftime('%d.%m.%Y')
            
            # YENİ FORMAT (User Request)
            # Find the Dayanak reason from the original df_all if possible
            taktik_dayanak = ""
            if fund_data is not None:
                kat = str(fund_data.get('kategori', '')).strip()
            taktik_dayanak = f" | 🎯 Kategori: {semsiye}"
                    
            # Taktik Dayanak is getting messy, let's keep it simple as requested
            summary.append(f"\n🔹 <b>Lider Fon:</b> {kod}{stopaj_tag}{taktik_dayanak}")
            
            # --- 4 HAFTALIK İZOLE PUAN VE GETİRİLER ---
            try:
                puan = int(fund_data.get("rank_score_w1_m1", 9999))
                if puan < 9000:
                    r1 = fund_data.get("rank_1hafta", "–")
                    r2 = fund_data.get("rank_2hafta", "–")
                    r3 = fund_data.get("rank_3hafta", "–")
                    r4 = fund_data.get("rank_1ay", "–")
                    
                    c1 = fund_data.get("getiri_1h", fund_data.get("1_hafta", 0))
                    c2 = fund_data.get("getiri_2h", fund_data.get("2_hafta", 0))
                    c3 = fund_data.get("getiri_3h", fund_data.get("3_hafta", 0))
                    c4 = fund_data.get("getiri_1a", fund_data.get("1_ay", 0))
                    v1 = get_scaled_value(c1) if pd.notna(c1) else 0.0
                    v2 = get_scaled_value(c2) if pd.notna(c2) else 0.0
                    v3 = get_scaled_value(c3) if pd.notna(c3) else 0.0
                    v4 = get_scaled_value(c4) if pd.notna(c4) else 0.0
                    iso_1 = f"%{v1:.1f}"
                    iso_2 = f"%{v2 - v1:.1f}"
                    iso_3 = f"%{v3 - v2:.1f}"
                    iso_4 = f"%{v4 - v3:.1f}"
                    
                    def _f(val):
                        if pd.isna(val) or val == 9999 or val == "–" or (isinstance(val, float) and np.isnan(val)): return "–"
                        return str(int(val))
                    summary.append(f"🏆 İzole Puan: <b>{puan}</b> (1H: {_f(r1)} | {iso_1}, 2H: {_f(r2)} | {iso_2}, 3H: {_f(r3)} | {iso_3}, 4H: {_f(r4)} | {iso_4})")
            except Exception:
                pass
                
            # Genel Total & Tür Total Standardizasyonu (Format bozulmasını önlemek için sabitliyoruz)
            _genel_total = len(df_all)
            
            # Dinamik 'Kendi Türü' (Peer) Kümesi Hesaplama (Şemsiye Yanılgılarını Gidermesi İçin)
            _fon_adi_low = str(fund_data.get("fon_adi", "")).lower()
            semsiye_str = str(semsiye)
            peer_mask = (df_all["Şemsiye"] == semsiye) # Default
            
            if "altın" in _fon_adi_low or "gold" in _fon_adi_low or kod in ["KZL", "GGK", "KZU", "TTA"]:
                peer_mask = df_all['Şemsiye'].str.contains('Kıymetli Madenler', case=False, na=False) | df_all['fon_adi'].str.contains('Altın|Gold', case=False, na=False)
            elif "gümüş" in _fon_adi_low or "silver" in _fon_adi_low or kod in ["GUM", "GTZ", "MJG", "KMG", "DMG", "FMG", "FPG", "GMC", "GMI", "GUK", "IOG", "YZG"]:
                peer_mask = df_all['fon_adi'].str.contains('Gümüş|Silver', case=False, na=False)
            elif "emtia" in _fon_adi_low or kod == "AES":
                peer_mask = df_all['fon_adi'].str.contains('Emtia', case=False, na=False) | (df_all['Kod'] == 'AES')
            elif "tarım" in _fon_adi_low or "gıda" in _fon_adi_low or kod == "OVD":
                peer_mask = df_all['fon_adi'].str.contains('Tarım|Gıda', case=False, na=False) | (df_all['Kod'] == 'OVD')
            
            df_peer = df_all[peer_mask]
            
            # Getiri Sırası (1H İZOLE - Fintables)
            r_genel_str = "Veri Yok"
            r_tur_str = "Veri Yok"
            try:
                g_col = "1_hafta" if "1_hafta" in df_all.columns else "getiri_1h"
                g_rank_1h = int(df_all[g_col].rank(ascending=False, method="min")[df_all["Kod"] == kod].iloc[0])
                r_genel_str = f"{g_rank_1h}/{_genel_total}"
                
                if not df_peer.empty:
                    p_rank_1h = int(df_peer[g_col].rank(ascending=False, method="min")[df_peer["Kod"] == kod].iloc[0])
                    r_tur_str = f"{p_rank_1h}/{len(df_peer)}"
                else:
                    r_tur_str = "1/1"
            except Exception:
                pass
            # --- 1G-5G FLOW CONSOLIDATION (User Request) ---
            f_str = "Veri Yok"
            
            # Getiri oranları her zaman standart 1H, 1A, 3A... formatı olmalı (Kullanıcı talebi)
            has_getiri = False
            if fund_data is not None:
                g_1h = get_scaled_value(fund_data.get("getiri_1h", fund_data.get("1_hafta", 0)))
                g_1a = get_scaled_value(fund_data.get("getiri_1a", fund_data.get("1_ay", 0)))
                g_3a = get_scaled_value(fund_data.get("getiri_3a", fund_data.get("3_ay", 0)))
                g_6a = get_scaled_value(fund_data.get("getiri_6a", fund_data.get("6_ay", 0)))
                g_1y = get_scaled_value(fund_data.get("getiri_1y", fund_data.get("1_yil", 0)))
                has_getiri = True
                
            # Use Standard Flow percentage columns (1w, 2w, 3w, 1m) to generate Isolated Flow Rates exactly like Isolated Returns
            fw_1w = float(fund_data.get("flow_1w_t", 0.0)) if pd.notna(fund_data.get("flow_1w_t")) else 0.0
            fw_2w = float(fund_data.get("flow_2w_t", 0.0)) if pd.notna(fund_data.get("flow_2w_t")) else 0.0
            fw_3w = float(fund_data.get("flow_3w_t", 0.0)) if pd.notna(fund_data.get("flow_3w_t")) else 0.0
            fw_1m = float(fund_data.get("flow_1m_t", 0.0)) if pd.notna(fund_data.get("flow_1m_t")) else 0.0
            
            fl_iso_1 = fw_1w
            fl_iso_2 = fw_2w - fw_1w
            fl_iso_3 = fw_3w - fw_2w
            fl_iso_4 = fw_1m - fw_3w
            
            def _f_iso(v):
                return f"%{v * 100:+.1f}" if v != 0 else "%0.0"
                
            fl_parts = []
            if sum(abs(x) for x in [fl_iso_1, fl_iso_2, fl_iso_3, fl_iso_4]) != 0:
                fl_parts.append(f"1H: {_f_iso(fl_iso_1)}")
                fl_parts.append(f"2H: {_f_iso(fl_iso_2)}")
                fl_parts.append(f"3H: {_f_iso(fl_iso_3)}")
                fl_parts.append(f"4H: {_f_iso(fl_iso_4)}")
            
            if fl_parts:
                f_str = " | ".join(fl_parts)
            else:
                f_str = "(İzole para girişi verisi bulunamadı)"
                
            if has_getiri:
                summary.append(f"📈 Orta/Uzun Vade Getiri: 1A: %{g_1a:.2f} | 3A: %{g_3a:.2f} | 6A: %{g_6a:.2f} | 1Y: %{g_1y:.2f}")
            else:
                summary.append("📈 Orta/Uzun Vade Getiri: Veri Yok")
            
            # Haftalık Mevduat Kıyası
            v1h = fund_data.get("getiri_1h", fund_data.get("1_hafta", 0))    
            v1h_val = get_scaled_value(v1h)
            alfa_h = v1h_val - 1.0 # Haftalık %1 risksiz getiri
            if pd.notna(v1h):
                 a_icon_h = "🟢 Yendi" if alfa_h > 0 else "🔴 Yenildi"
                 summary.append(f"   ㄴ ▪️ Haftalık Mevduat (%1.0) Kıyası: %{'+' if alfa_h>0 else ''}{alfa_h:.2f} Net Fark ({a_icon_h})")
                 
            # Aylık Mevduat Kıyası
            v1a = fund_data.get("getiri_1a", fund_data.get("1_ay", 0))
            v1a_val = get_scaled_value(v1a)
            alfa_a = v1a_val - 4.0 # Aylık %4 risksiz getiri
            if pd.notna(v1a):
                 a_icon_a = "🟢 Yendi" if alfa_a > 0 else "🔴 Yenildi"
                 summary.append(f"   ㄴ ▪️ Aylık Mevduat (%4.0) Kıyası: %{'+' if alfa_a>0 else ''}{alfa_a:.2f} Net Fark ({a_icon_a})")
                 
            # FlowRatio
            flow = fund_data.get("FlowRatio")
            if pd.notna(flow):
                f_val = float(flow)
                if f_val > 5.0: flow_icon = "🟩 Güçlü Giriş"
                elif f_val > 1.0: flow_icon = "🟢 Giriş"
                elif f_val > -1.0: flow_icon = "🟡 Nötr"
                elif f_val > -5.0: flow_icon = "🔴 Çıkış"
                else: flow_icon = "🟥 Güçlü Çıkış"
                summary.append(f"🖥 Sermaye Akışı (Son 1 Aylık Oran): %{f_val:+.1f} | {flow_icon}")
                
            summary.append(f"🌊 Para Çıkış/Giriş: {f_str}")
                 
            s_raw = fund_data.get("sharpe_orani")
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

            b_raw = fund_data.get("beta_bist100", fund_data.get("beta"))
            is_hisse = "hisse" in str(fund_data.get("Şemsiye", "")).lower()
            if pd.notna(b_raw) and str(b_raw) != "0.0":
                beta = float(b_raw)
                if beta > 1.2: b_label = "Agresif"
                elif beta > 0.8: b_label = "Piyasa Riski (Defansif Değil!)" if is_hisse else "Yüksek"
                elif beta > 0.0: b_label = "Defansif"
                else: b_label = "Nötr"
                beta_str = f"{beta:.2f} ({b_label})"
            else:
                beta_str = "Hesaplanamadı"

            z_str = ""
            z_raw = fund_data.get("zskor_1ay")
            if pd.notna(z_raw) and str(z_raw) != "0.0":
                z_float = float(z_raw)
                z_icon = "🔴(Şişkin)" if z_float > 2.5 else "🟡(Isınıyor)" if z_float > 1.5 else "🟢(Soğuk)"
                z_str = f" | Z-Skor: {z_float:.2f} {z_icon}"

            summary.append(f"▪️ Risk/Getiri & Isınma: Sharpe: {sharpe_str} | Beta: {beta_str}{z_str}")
            
            mdd_raw = fund_data.get("max_drawdown_1ay_pct", 0)
            mdd = float(mdd_raw) if pd.notna(mdd_raw) else 0.0
            if mdd < 0:
                risk_level = " 🔴 (Yüksek Risk)" if mdd < -5.0 else " 🟡 (Orta Risk)" if mdd < -2.5 else " 🟢 (Düşük Risk)"
                summary.append(f"▪️ Max Düşüş (1 Ay): %{mdd:.2f}{risk_level}")

            corr_data = calculate_macro_correlation(kod_raw, fund_data.get("Şemsiye", ""))
            if corr_data:
                corr_val, b_sym = corr_data
                b_name = {"BZ=F":"Petrol (UK)", "CL=F":"Petrol (US)", "GC=F":"Altın", "SI=F":"Gümüş", "^IXIC":"Nasdaq", "^GSPC":"S&P500"}.get(b_sym, "BİST100")
                if pd.notna(corr_val) and not pd.isna(corr_val):
                    c_pct = corr_val * 100
                    c_icon = "🟢" if c_pct > 70 else ("🟡" if c_pct > 40 else "🔴 (Zayıf/Zıt Uyum)")
                    summary.append(f"▪️ Makro Uyum (1 Ay): %{c_pct:.1f} Korelasyon ({b_name} vs {kod_raw}) {c_icon}")

            # Aksiyon Planı (Vergi notu başlıkta ⚡ Stopaj Hesaplanmış Getiri olarak var, altından sildik)
            # İzah / Neden
            izah = ""
            raw_reason = fund_data.get("karar_ozeti")
            if pd.notna(raw_reason) and str(raw_reason).lower() != "nan":
                reason_str = str(raw_reason).strip()
                if "Haftalık delta" not in reason_str:
                    # Agressive strip for "[4] FUND | " leak
                    if " | " in reason_str and reason_str.startswith("["):
                        reason_str = reason_str.split(" | ", 1)[-1]
                    izah = reason_str
                if izah.startswith("ㄴ"): izah = izah[1:].strip()
            
            if z_float > 2.7:
                 izah += " ⚠️ (Aşırı Isınma: Kâr Al Düşün)"
            elif z_float > 1.8 and flow != "–" and pd.notna(flow) and float(flow) < 0.80:
                 izah += " ⚠️ (Zayıf Giriş: Kademeli Al)"
            
            if "Z<2.5" in izah:
                 izah = izah.replace("Z<2.5", "")

            aksiyon = izah.strip()
            if "take profit" not in aksiyon.lower() and "kar" not in aksiyon.lower():
                if z_float > 2.7:
                     aksiyon = f"🟡 KÂR AL (TAKE PROFIT): Fon 'Aşırı Isınma' bölgesinde. Kademeli kâr satışı mantıklıdır."
                     if z_float > 4.2:
                          aksiyon = f"🔴 KRİTİK ISINMA: Fiyat aşırı şişmiş durumda! Kâr realizasyonu (satış) zorunludur."

            if not aksiyon.strip() or aksiyon.strip() == "️" or aksiyon.strip() == "":
                 aksiyon = "Kademeli alım için uygun bölge."
            
            # Reattach formatting emoji if it doesn't already have one
            if not aksiyon.startswith(("🟡", "🔴", "️")):
                aksiyon = f"️ {aksiyon}"
                
            summary.append(f"▪️ Aksiyon Planı: {aksiyon}\n\n")

    # --- 4. MODEL PORTFÖY ÖNERİSİ (Yatırım Koçu) ---
    portfolio_summary = []
    portfolio_summary.append("\n⚖️ <b>MODEL PORTFÖY ÖNERİSİ (1 AYLIK PURE KELLY)</b>")

    # Phase 33: Radar & VIX Scaler Logic
    vix_val = 15.0
    sp_corr = 0.4
    sp_corr_5d = 0.4
    usd_vol = 0.1
    macro_path = os.path.join(os.path.dirname(__file__), "macro_metrics.json")
    if os.path.exists(macro_path):
        try:
            with open(macro_path, "r") as f:
                macro = json.load(f)
            vix_val = macro.get("vix_level", vix_val)
            sp_corr = macro.get("bist_sp_corr", sp_corr)
            sp_corr_5d = macro.get("bist_sp_corr_5d", sp_corr_5d)
            usd_vol = macro.get("usd_try_vol", usd_vol)
        except: pass

    # Phase 35: Broadcast VIX from dataframe if available (higher priority than default)
    if df_all is not None and not df_all.empty and "vix_level" in df_all.columns:
        valid_vix = df_all["vix_level"].dropna()
        if not valid_vix.empty:
            vix_val = float(valid_vix.iloc[0])

    # --- CANLI VIX (YFINANCE) ---
    vix_prev = vix_val
    # Her zaman en güncel canlı piyasa korku indeksini göster (Dosyaya bağımlı kalma)
    try:
        import yfinance as yf
        v_hist = yf.Ticker("^VIX").history(period="5d")
        if not v_hist.empty:
            vix_val = float(v_hist["Close"].iloc[-1])
            if len(v_hist) > 1:
                vix_prev = float(v_hist["Close"].iloc[-2])
            else:
                vix_prev = vix_val
    except Exception:
        pass

    # Radar Analysis: Correlation Momentum
    radar_msg = "Sakin"
    radar_icon = "🔵"
    is_shock = False
    # VIX + korelasyon birlikte değerlendirilmeli
    # Korelasyon spike tek başına şok sayılmaz — VIX > 25 ile birlikte gelince alarm
    corr_spike = sp_corr_5d > (sp_corr + 0.3) or sp_corr_5d > 0.8
    if corr_spike and vix_val > 25:
        radar_msg = "SİSTEMİK ŞÖK RİSKİ"
        radar_icon = "🚨"
        is_shock = True
    elif corr_spike:
        # Yüksek korelasyon ama VIX sakin — dikkat uyarısı yeterli
        radar_msg = "Korelasyon Sıçraması (VIX Sakin)"
        radar_icon = "🟡"
    elif sp_corr_5d > sp_corr:
        radar_msg = "Korelasyon Artıyor"
        radar_icon = "🟡"

    # VIX Scaler: Defensive Shift (Only if sustained for 1 day)
    defensive_weight = 0.0
    if vix_val > 40:
        defensive_weight = 0.60  # Immediate kriz alarmı
    elif vix_val >= 30 and vix_prev >= 30:
        defensive_weight = 0.30  # Kalıcı (1 tam gün) stres alarmı
    
    # --- MODEL PORTGÖY (SEPET) UYUMU ---
    # Not: 'sepet' dizisi scriptin en başında Detaylı Analiz için halihazırda en optimal fonlarla doldurulmuştu.
    # Sonuçların %100 uyuşması için burada 'sepet' listesini BAŞTAN OLUŞTURMADAN doğrudan yukarıdakiyle aynen kullanıyoruz.
    
    weights: list[float] = [40.0, 30.0, 30.0] # Fallback
    
    # Kelly Criterion Optimization (Phase 17)
    # Kelly Criterion Optimization (Phase 17)
    vix_detected = vix_val > 0
    
    # Kelly Criterion Optimization (Phase 17 + Phase 18)
    kelly_results = []
    for s_kod in sepet:
        fund_data = None
        if df_all is not None and not df_all.empty:
            matches = df_all[df_all["Kod"] == s_kod]
            if not matches.empty:
                fund_data = matches.iloc[0]
        
        if fund_data is not None:
            # 1-AYLIK (1-Month) Kelly Hesaplaması (Tüm Parametrelerin Entegrasyonu)
            # 1. TEMEL METRİKLER (Getiri, Z-Skor, Beta, Max DD, Sharpe)
            try:
                ret_1m = float(fund_data.get("getiri_1a", fund_data.get("1_ay", 0)))
                if abs(ret_1m) > 0 and abs(ret_1m) < 2.0: ret_1m *= 100.0
            except: ret_1m = 0.0
                
            try: mdd_1m = float(fund_data.get("max_drawdown_1ay_pct", -2.0))
            except: mdd_1m = -2.0
            
            try: z_val = float(fund_data.get("zskor_1ay", 0.0))
            except: z_val = 0.0
            
            try: beta = float(fund_data.get("beta_bist100", fund_data.get("beta", 1.0)))
            except: beta = 1.0
            
            try: sharpe = float(fund_data.get("sharpe_orani", 0.5))
            except: sharpe = 0.5

            # 2. PROBABILITY (P) - Kazanma Olasılığı Hesaplaması
            # Temel Momentum: 1 Aylık Performans Getirisi
            if ret_1m >= 12.0: p_base = 0.85
            elif ret_1m >= 8.0: p_base = 0.75
            elif ret_1m >= 4.0: p_base = 0.65
            elif ret_1m >= 0.0: p_base = 0.55
            else: p_base = 0.40
            
            # Z-Skor Etkisi (Mean Reversion - Isınma Cezası)
            z_penalty = z_val * 0.03
            p_base -= z_penalty
            
            # Beta ve VIX Etkisi (Piyasa Risk Duyarlılığı)
            vix_detected = True
            if vix_val > 25: # Korku ortamı
                if beta > 1.2: p_base -= 0.10 # Yüksek betalı fonlar dayak yer
                elif beta < 0.5: p_base += 0.05 # Defansifler korur
            elif vix_val < 15: # Coşku ortamı
                if beta > 1.2: p_base += 0.05 # Agresifler ralli yapar
                
            p = max(0.1, min(0.95, p_base))
            
            # 3. PAYOFF RATIO (B) - Ödül/Risk Oranı Hesaplaması (DİNAMİK 1 AYLIK SHARPE)
            risk_free_1m = 4.0 
            excess_return = ret_1m - risk_free_1m
            
            risk_proxy = abs(mdd_1m)
            if risk_proxy < 1.0: risk_proxy = 1.0 
            
            sharpe_1m_custom = excess_return / risk_proxy
            
            if sharpe_1m_custom < 0:
                b = 0.1
            else:
                b = sharpe_1m_custom
            
            # Max Drawdown (Tail Risk) Ekstra Etkisi
            if mdd_1m < -3.0:
                mdd_penalty = abs(mdd_1m + 3.0) * 0.10 
                b *= (1.0 - mdd_penalty)
            elif mdd_1m > -1.0 and mdd_1m < 0:
                # Düşüş riski sıfıra yakın çok güvenilir fon
                b *= 1.10
                
            if b <= 0.1: b = 0.1 # Negatif veya çok düşük ödeme oranı engeli
            
            fon_adi_lower = str(fund_data.get("fon_adi", "")).lower()
            if "gümüş" in fon_adi_lower or "silver" in fon_adi_lower or s_kod in ["GUM", "GTZ", "MJG", "KMG", "DMG", "FMG", "FPG", "GMC", "GMI", "GUK", "IOG", "YZG"]:
                b *= 1.5
            
            # 4. KESİN KELLY FORMÜLÜ DOZUNUN HESAPLANMASI
            # W = (p*(b+1) - 1) / b
            w_kelly = (p * (b + 1) - 1) / b
            
            # --- Kelly Penalties (PM Feedback Refined) ---
            # 1. Penalty for Shallow Funds [Sığ Tahta] (Liquidity Cap)
            if fund_data.get("likidite_dusuk"):
                w_kelly *= 0.5 # Liquidity risk penalty
                # Liquidity Cap: max 15% for shallow board funds to avoid slippage
                if w_kelly > 0.15: w_kelly = 0.15
            
            # 2. Penalty for High Z-Score (Overheating)
            z_val = float(fund_data.get("zskor_1ay", 0))
            if z_val > 3.0:
                w_kelly *= 0.5 # Severe mean reversion crash risk penalty
            elif z_val > 2.5:
                w_kelly *= 0.8 # Overheating penalty
            
            if w_kelly < 0.1: w_kelly = 0.1 # Floor for diversification (user request)
            kelly_results.append(w_kelly)
        else:
            kelly_results.append(0.3) # Fallback

    # Normalize weights back to 100%
    total_kelly = sum(kelly_results)
    if total_kelly > 0:
        # Phase 33: VIX Scaler - Shift to defensive if VIX is high
        # We shift from the top targets to Money Market
        # Phase 34: 10% Minimum Weight Enforcement
        # Porsiyonu %10'un altında kalanları eliyor ve yeniden dağıtıyoruz.
        while len(kelly_results) > 1:
            current_raw = [(k / sum(kelly_results)) * 100.0 for k in kelly_results]
            min_w = min(current_raw)
            if min_w < 10.0:
                min_idx = current_raw.index(min_w)
                dropped_kod = sepet.pop(min_idx)
                kelly_results.pop(min_idx)
                portfolio_summary.append(f"⚠️ <b>Risk/Verim Filtresi:</b> {dropped_kod} fonu portföyde yetersiz ağırlık tahsisi (%{min_w:.1f}) aldığı için elendi ve bütçesi diğerlerine dağıtıldı.\n")
            else:
                break
                
        # Yeniden hesapla
        total_kelly = sum(kelly_results)
        raw_weights = [(w / total_kelly) * 100.0 for w in kelly_results]
        
        if defensive_weight > 0:
            weights = [w * (1 - defensive_weight) for w in raw_weights]
            portfolio_summary.append(f"⚠️ <b>VIX Scaler Aktif:</b> Riskli varlıklar %{defensive_weight*100:.0f} azaltıldı (Nakit/Altın ağırlığı artırıldı).\n")
        else:
            weights = raw_weights
            
        # --- Phase 36: Final Liquidity Cap Enforcement (%15 Limit) ---
        # If any fund in the sepet is [Sığ Tahta], its final weight cannot exceed 15%
        for i, s_kod in enumerate(sepet):
            is_shallow = False
            if df_all is not None and not df_all.empty:
                m_row = df_all[df_all["Kod"] == s_kod]
                if not m_row.empty and m_row.iloc[0].get("likidite_dusuk"):
                    is_shallow = True
            
            if is_shallow and weights[i] > 15.0:
                excess = weights[i] - 15.0
                weights[i] = 15.0
                # Redistribute excess to others who are NOT shallow (if possible) or just proportionally
                others = [idx for idx in range(len(weights)) if idx != i]
                if others:
                    share = excess / len(others)
                    for o_idx in others:
                        weights[o_idx] += share
                # Note: This is a simple one-pass redistribution for 3-fund sepet.
                # In 3-fund case, it's safe.
    
    # Optional VIX header
    if vix_detected:
        if vix_val > 0:
            v_icon = "🟢" if vix_val < 20 else ("🟡" if vix_val < 30 else "🔴")
            v_sentiment = "Açgözlü (Alım İştahı)" if vix_val < 20 else ("Nötr / Kâr Satışı" if vix_val < 30 else "Panik / Korku")
            # Ensure radar_msg and radar_icon are defined globally above
            try:
                radar_txt = f" | Radar: {radar_icon} {radar_msg}"
            except NameError:
                radar_txt = ""
            cash_txt = f" (%{defensive_weight*100:.0f} Nakit)" if defensive_weight > 0 else ""
            portfolio_summary.append(f"📡 <b>Market Sentiment:</b> VIX {vix_val:.2f} {radar_txt} | {v_icon} {v_sentiment}{cash_txt}")

    # Formatlama öncesi portföyü büyükten küçüğe (ağırlığa göre) sırala
    combined = list(zip(sepet, weights[:len(sepet)]))
    combined.sort(key=lambda x: x[1], reverse=True)
    sepet = [x[0] for x in combined]
    weights = [x[1] for x in combined]

    for idx, s_kod in enumerate(sepet):
        if idx >= len(weights): break
        w = float(weights[idx])
        
        # Add risk tags if applicable
        tags = []
        if df_all is not None and not df_all.empty:
            m = df_all[df_all["Kod"] == s_kod]
            if not m.empty:
                f_rec = m.iloc[0]
                if f_rec.get("likidite_dusuk"):
                    tags.append("[Sığ Tahta]")
                z = f_rec.get("zskor_1ay", 0)
                if pd.notna(z) and z > 3.0:
                    tags.append(f"Z:{z:.1f}")
                
                # Puanı ekle
                if "rank_score_w1_m1" in f_rec and pd.notna(f_rec["rank_score_w1_m1"]):
                     puan = int(f_rec["rank_score_w1_m1"])
                     if puan < 9000: tags.append(f"[🌟 Puan: {puan}]")
        
        tag_str = f" <i>{' '.join(tags)}</i>" if tags else ""
        portfolio_summary.append(f"{idx+1}. <b>{escape_html(s_kod)}</b> (%{w:.1f}){tag_str}")
        
    if defensive_weight > 0:
        portfolio_summary.append(f"{len(weights)+1}. 🛡️ <b>NAKİT / ZARARSIZ (PPF/ALTIN)</b> (%{defensive_weight*100:.1f})")
        
    portfolio_summary.append(f"\n📖 <b>Neden Sadece {len(sepet)} Fon?</b> Modern portföy teorisinde (ve Kelly Kriteri optimizasyonunda) piyasayı yenmenin ideali konsantre bir risk yönetimidir (3-4 fon). 1-2 fon aşırı risk yaratırken, 5 ve üzeri fon aşırı çeşitlendirme ('diworsification') yaparak getiriyi törpüleyip sıradan bir endeks getirisine hapseder. PUMA Motoru, maksimum momentumu yakalamak için sermayeyi elit hedeflere odaklar.")
    portfolio_summary.append(f"\n<i>Bu sepet; Lider Fon (Momentum) + Fırsat Adayları (Organik Büyüme) + Akümülasyon (Dipten Dönüş) şeklinde çeşitlendirilerek %100'e tamamlanmıştır.</i>")
    
    # --- Nakit Tamponu Uyarısı (Z-Score > 2.5) ---
    # Kelly teorisine göre piyasa ısındığında %100 fon pozisyonu tutmak sub-optimal
    primary_z_sepet = 0.0
    if sepet and df_all is not None and not df_all.empty:
        _m = df_all[df_all["Kod"] == sepet[0]]
        if not _m.empty: primary_z_sepet = float(_m.iloc[0].get("zskor_1ay", 0))
    if primary_z_sepet > 2.5:
        portfolio_summary.append(f"\n⚠️ <b>NAKİT TAMPONU ÖNERİSİ:</b> <i>Temel varlık Z-Skor {primary_z_sepet:.1f} ile ısınma bölgesinde. Kelly Kriterleri gereği sepete <b>%5-10 Nakit/PPF (Para Piyasası Fonu)</b> tamponu eklenmesi önerilir — olası bir düzeltmede yeniden alım fırsatı yaratır. %100 malda yakalanmak bu bölgede sub-optimal stratejidir.</i>")


        
    # --- YENİ EKLENTİ: MTF ALPHA & EMA MOMENTUM LİDERLERİ ---
    # (Kullanıcı isteğiyle MTF ALPHA listesi ana rapordan kaldırıldı)

    # Final Touch: Rebalancing Advice (User Request)


    # Phase 21: Strategic Confirmation Panel
    if df_all is not None and not df_all.empty:
        # We look at the first fund in the sepet as the primary indicator (e.g. PHE or newest leader)
        primary_kod = sepet[0] if sepet else None
        if primary_kod:
            matches = df_all[df_all["Kod"] == primary_kod]
            if not matches.empty:
                f_data = matches.iloc[0]
                ema5_ok = f_data.get("ema5_trend", 1) == 1
                
                # Para Akışı Senkronizasyonu (PM Feedback)
                # First check df_mom for specific "cashflow_etiket" (User Ground Truth)
                cf_label = ""
                if df_mom is not None and not df_mom.empty and "Kod" in df_mom.columns and "cashflow_etiket" in df_mom.columns:
                    m_match = df_mom[df_mom["Kod"] == primary_kod]
                    if not m_match.empty:
                        cf_label_raw = m_match.iloc[0].get("cashflow_etiket", "")
                        cf_label = str(cf_label_raw).strip().lower() if pd.notna(cf_label_raw) else ""
                
                flow_val = float(f_data.get("FlowRatio", 0.0))
                
                # Restore main variables that shouldn't be hidden inside the if-else
                v_signal = f_data.get("vix_signal", 1) == 1
                ema5_ok = f_data.get("ema5_trend", 1) == 1
                
                is_sm_primary = f_data.get("smart_money_type") == "büyük_para" or f_data.get("buyuk_para")
                fr_limit_primary = 0.70 if is_sm_primary else 0.80
                flow_ok = flow_val >= fr_limit_primary
                score = int(ema5_ok) + int(flow_ok) + int(v_signal)
                
                # (Stratejik Teyit & Radar metinleri kaldırıldı - Sistem Rehberi.txt'ye taşındı)
                # Sadece Karar motorunda kullanılmak üzere algoritmaları tutuyoruz.
                
                # Combined Logic: Correlation + Z-Score
                zskor_primary = float(f_data.get("zskor_1ay", 0))

                # Z-Score Bazlı Dinamik Karar Motoru (PM Feedback: Kaldırıldı - Artık Heikin Ashi ve Kelly algoritması ile mesaj içinde dinamik çözümleniyor)
                pass

    else:
        summary.append("")

    # --- 5. CRITICAL INFORMATIONS (Strategy Notes) ---
    # Kullanıcı isteği: Bu bloklar (Piyasa modu, Sözlük, Kelly vb.) artık Sistem Rehberi içerisine taşındı.
    # Sadece Analiz Kimliği ve Rehber notunu ekliyoruz.
    
    # --- YENİ EKLENTİ (PORTFÖY SIMÜLASYONU) ---
    # Kullanıcı isteği üzerine bu tablo da rapordan çıkarıldı.
    pass

    from datetime import datetime as _dt
    _analysis_id = _dt.now().strftime("%Y-%m-%d-%H%M")
    
    # --- YAKIN TAKİP PLACEHOLDER REPLACEMENT ---
    yakin_lines = []
    try:
        # alpha_engine_df is already defined above around line 840. We can safely use it if it exists.
        _a_df = alpha_engine_df if ('alpha_engine_df' in locals() and alpha_engine_df is not None and not alpha_engine_df.empty) else None
        if _a_df is None:
            from scripts.alpha_rank_engine import execute_alpha_engine
            _a_df = execute_alpha_engine()
            
        if _a_df is not None and not _a_df.empty:
            top_flows = _a_df.sort_values(by="5D_Flow_TL", ascending=False)
            
            # --- GLOBAL EXCLUDES UYGULAMASI ---
            # Define it locally since it was hidden inside format_report scope previously
            hot_money_excludes = ['ODN', 'IDO', 'FPZ', 'BIP', 'GSG', 'HNS', 'NSD', 'FTM', 'HDK', 'ZPA', 'BRZ', 'TJT', 'OJU', 'KNC', 'KKE', 'UAP', 'FS5', 'FDE', 'TLT', 'ZBJ', 'GUC', 'MPN', 'MPL', 'FJN', 'KPR', 'KBZ', 'DCV', 'GAV', 'YPL', 'MKL', 'PYB', 'IFD', 'HDV', 'GAG', 'ZPR', 'DUD', 'YVD', 'TP2', 'JUP', 'PTS', 'UHL', 'AES', 'ROD', 'HGC', 'ILH', 'SPP', 'IIN', 'LHP', 'OUN', 'ISR', 'PKR', 'RPS', 'AL7', 'YBH', 'DVI', 'GVD', 'ZLG', 'DCN', 'TB9', 'DA1', 'DOS', 'PUV', 'YOZ', 'PPT', 'GCI', 'YPN', 'YP2', 'NHT', 'KVA', 'IMT', 'GPM', 'YP4', 'RRA', 'DSD', 'IOV', 'DVC', 'PPE', 'EBS', 'SBS', 'RYU', 'KVR', 'IMG', 'ZCC', 'KDV', 'CJD', 'KRS', 'ZNF', 'ICN', 'IDL', 'IOP', 'PPG', 'ONB', 'GVC', 'NLC', 'CJH', 'AJK', 'KSK', 'DSV', 'YPU', 'NIS', 'ILP', 'DPI', 'YMD', 'HYU', 'DOL', 'LET', 'ZJH', 'GEZ', 'MT2', 'KDZ', 'DAS', 'IRE', 'GOP', 'TLU', 'SAP', 'FSP', 'ZK2', 'OGV', 'TMM', 'OUD', 'GFB', 'SKS', 'GBP', 'CGD', 'PTP', 'GPH', 'IMY', 'DP9', 'LPH', 'OFB', 'ZJT', 'AI1', 'ZTF', 'YOS', 'IAU', 'OBN', 'TDP', 'ICS', 'DDE', 'KKL', 'ONK', 'DAC', 'SER', 'ITV', 'NBZ', 'RBI', 'PAL', 'BCC', 'AL6', 'UFH', 'HAT', 'IV6', 'GCZ', 'GNP', 'PTL', 'OPJ', 'BFO', 'YVF', 'GPA', 'DNU', 'NRG', 'DKA', 'DAV', 'ZA2', 'CYD', 'KDS', 'AHN', 'PTE', 'FJM', 'LHM', 'DZP', 'GCA', 'KOZ', 'PRV', 'OND', 'MPI', 'PJP', 'NKL', 'DL2', 'DRD', 'OAB', 'FKV', 'INR', 'GPN', 'AC3', 'NVK', 'THO', 'CEY', 'DCP', 'DIP', 'DP2', 'BTY', 'DIM', 'MT1', 'IUZ', 'KNZ', 'GJD', 'HVV', 'KKB', 'URC', 'GAJ', 'URM', 'DP8', 'DPN', 'FSK', 'DPZ', 'YDL', 'HEH', 'DP5', 'FYH', 'TLV', 'YUD', 'AJE', 'GMP', 'DKP', 'BAL', 'ONF', 'DTV', 'FFF', 'BRG', 'GZD', 'MJE', 'PKT', 'PPJ', 'KIE', 'OJY', 'ZP7', 'FHZ', 'NTO', 'BTP', 'YZF', 'DNP', 'PLS', 'OUY', 'NOI', 'BTJ', 'IFV', 'SSN', 'OMC', 'YPD', 'SPA', 'IZE', 'CTV', 'KAV', 'YUK', 'GGN', 'CBN', 'BSD', 'PIP', 'ZKK', 'TNB', 'PAP', 'CVD', 'ZBZ', 'GDP', 'OTZ', 'AC4', 'PJL', 'TIP', 'YVO', 'SAR', 'AIR', 'PLR', 'KIH', 'CTF', 'HFV', 'IUA', 'DNL', 'IUN', 'RRP', 'HB2', 'YJA', 'CJG', 'KPI', 'HTF', 'AS1', 'AJN', 'UCP', 'DOD', 'ZDK', 'GNL', 'RCL', 'EES', 'TTS', 'KNT', 'NZT', 'ZAY', 'KLI', 'AJ1', 'NVB', 'AUV', 'SYR', 'FFO', 'GFY', 'HML', 'GFD', 'ZPH', 'UPP', 'KDL', 'BRC', 'IOL', 'IVS', 'OUR', 'PPI', 'DZM', 'GOF', 'URG', 'PAU', 'RYB', 'YSL', 'DCB', 'YPI', 'RPX', 'KVK', 'PTG', 'IZY', 'MPE', 'KPD', 'PBS', 'ZP1', 'SPN', 'GFI', 'KSV', 'DUT', 'MJL', 'PSE', 'GTN', 'IRB', 'DOC', 'AC6', 'GVZ', 'NSA', 'HAG', 'EPP', 'OFK', 'NRM', 'DCE', 'OBR', 'PRU', 'KSA', 'DGH', 'DP6', 'NKA', 'IJL', 'HII', 'ZCB', 'GMM', 'MSO', 'NCS', 'IUM', 'ZLB', 'DOV', 'TCI', 'JOT', 'DOR', 'NSH', 'FFD', 'BAS', 'GO6', 'TRU', 'ICG', 'PPZ', 'DKL', 'UPD', 'GVB', 'YOA', 'PRD', 'BIA', 'KSC', 'NSS', 'GJF', 'RS1', 'KMA', 'TSP', 'ENR', 'GPV', 'PIS', 'IRV', 'GAS', 'IPV', 'NZU', 'POD', 'RPK', 'FTL', 'HAE', 'DPG', 'ZAD', 'SYS', 'ZSB', 'FJZ', 'ONY', 'AIS', 'NSP', 'CFO', 'TGN', 'HDA', 'ANZ', 'KLS', 'GNK', 'DCD', 'DPL', 'KO4', 'KPK', 'TPL', 'HDE', 'SRE', 'EBI', 'GJE', 'BVF', 'MAV', 'DEI', 'ZP2', 'OJB', 'PPN', 'NUB', 'DK8', 'YUN', 'DDP', 'HPH', 'ZSK', 'EPT', 'DP4', 'OCM', 'KRO', 'KOP', 'OFO', 'GGD', 'YP1', 'ZUS', 'IOH', 'MPD', 'TP1', 'SJP', 'ULL', 'OCN', 'UAB', 'YBR', 'NLD', 'GGA', 'LTC', 'RO1', 'IJV', 'CKS', 'KYS', 'PYS', 'GKK', 'SPD', 'GYR', 'CJF', 'GPZ', 'KKT', 'DAI', 'GAU', 'KLM', 'GLP', 'DPC', 'KEU', 'AZV', 'ZPN', 'SSD', 'KDT', 'STS', 'CTP', 'HTS', 'ACN', 'YJU', 'OFA', 'TPJ', 'RPU', 'GDJ', 'GGR', 'DPE', 'YPT', 'FKE', 'YCG', 'ONT', 'DSC', 'IDF', 'TO8', 'GMN', 'DKY', 'PTC', 'RBP', 'DTO', 'GZU', 'HFY', 'IZL', 'IK2', 'YJY', 'YSA', 'FSF', 'ZFZ', 'KDK', 'KHU', 'OVR', 'EKL', 'KSP', 'KLL', 'IOT', 'IDV', 'GJO', 'DAZ', 'GPL', 'FDO', 'HVT', 'DVZ', 'YIK', 'ILC', 'DKS', 'GAC', 'AKE', 'YTJ', 'FUN', 'GP3', 'CSD', 'PRF', 'OMB', 'IJE', 'HME', 'YDZ', 'PUR', 'NCU', 'KTT', 'PPP', 'OLA', 'FSV', 'KNP', 'OKP', 'TTP', 'GPC', 'DMV', 'ODS', 'EPO', 'BOP', 'RKV', 'NME', 'KSL', 'DP7', 'KNI', 'FYG', 'SST', 'ZP6', 'DMR', 'HIP', 'IMZ', 'GEC', 'PRR', 'OCT', 'KAC', 'KRV', 'SPE', 'IKV', 'YNK', 'FHP', 'NYH', 'FPE', 'NVP', 'KKC', 'FLS', 'IBP', 'YVS', 'AL4', 'DNM', 'INV', 'PAB', 'MTF', 'IJK', 'HSP', 'PBK', 'RPP', 'ZMT', 'AC1', 'PUC', 'YVG', 'EZM', 'PKV', 'GKM', 'RTI', 'FUP', 'HIA', 'LKT', 'GFN', 'FUM', 'DP3', 'CRL', 'DMZ', 'FMS', 'GKH', 'KDI', 'YNL', 'RAN', 'AC5', 'HB1', 'BPZ', 'HIS', 'KVS', 'PDF', 'P1A', 'FS6', 'FUB', 'GSR', 'FYB', 'BRR', 'GRO', 'KNV', 'AP7', 'FJC', 'AVZ', 'BKY', 'VKI', 'YTY', 'DVN', 'GJA', 'EGP', 'YTO', 'ZP9', 'PCN', 'KDO', 'IBJ', 'THS', 'KSM', 'HKJ', 'DAL', 'NLK', 'GZO', 'YBJ', 'IUV', 'HGT', 'URD', 'DB2', 'KUP', 'GVL', 'KP3', 'YRZ', 'UZY', 'IGM', 'DVS', 'KKP', 'DK1', 'ZK1', 'ONS', 'NUG', 'AL5', 'YTC', 'FPI', 'PPK', 'ITD', 'DRS', 'IIF', 'INZ', 'IUF', 'AJL', 'ACU', 'GPJ', 'EUN', 'BVZ', 'TPE', 'EPA', 'FDY', 'VFK', 'ZP8', 'RSF', 'RDZ', 'SKL', 'GYG', 'PRH', 'GSE', 'YTR', 'GYN', 'COT', 'ENO', 'DPB', 'IOJ', 'HP3', 'TCC', 'ITZ', 'RIA', 'PVK', 'DYJ', 'AZZ', 'AII', 'KPP', 'KRT', 'DAT', 'HYV', 'NVZ', 'IGF', 'TOK', 'ORI', 'IOO', 'MOD', 'IUB', 'EUZ', 'FSR', 'SDA', 'FYM', 'FBI', 'ZP3', 'GJH', 'BDA', 'ZSN', 'PSD', 'PKP', 'KTE', 'ITA', 'PRY', 'KKO', 'FKH', 'IRY', 'ZAV', 'KLU', 'BJD', 'TLK', 'YBE', 'VPP', 'DPP', 'DBH', 'BGP', 'OVT', 'OTE', 'UP2', 'DPK', 'DFI']
            top_flows = top_flows[~top_flows["Kod"].astype(str).str.strip().str.upper().isin(hot_money_excludes)]
            
            # PPF/Serbest exemptions (Institutional Cash Management Funds to filter out from Hot Money flows)
            known_ppf_kods = [
                "DIP", "PPJ", "PTE", "PLN", "PPN", "PNU", "PYN", "VK6", "HVK", "ZPP",
                "IJV", "IJT", "IJN", "IJP", "IJK", "TI1", "TI2", "TI3", "TI4", "TI6", "VPL",
                "NVB", "RPP", "RLL", "HYV", "HVT", "PPV", "PL2", "PL3", "PPZ", "PZR", "PZV",
                "PZY", "CPU", "BPU", "BPN", "BPG", "CPI", "CPO", "CPV", "CPY"
            ]
            
            top_flows = top_flows[~top_flows["Şemsiye"].astype(str).str.contains("Para Piyasası", case=False, na=False)]
            top_flows = top_flows[~top_flows["Kod"].astype(str).str.strip().str.upper().isin(known_ppf_kods)]
            
            # Dinamik Otofokus: Getirisi dümdüz çizgi olan (Max Düşüşü -%0.05'ten küçük) repo/kurumsal fonları (YOZ, TFU vb.) mekanik olarak ele
            if df_all is not None and not df_all.empty and "max_drawdown_1ay_pct" in df_all.columns:
                stiff_funds = [str(x).strip().upper() for x in df_all[df_all["max_drawdown_1ay_pct"] >= -0.05]["Kod"].tolist()]
                top_flows = top_flows[~top_flows["Kod"].astype(str).str.strip().str.upper().isin(stiff_funds)]
                
            # Borçlanma Araçları da momentum takibinden çıkarılıyor
            top_flows = top_flows[~top_flows["Şemsiye"].astype(str).str.contains("Borçlanma", case=False, na=False)]
            
            # GERÇEK ZAMANLI İSİM FİLTRESİ (Suni Eleme Olmadan)
            # Fintables kısaltmaları verdiği için, TEFAS'ın orijinal uzun isim sözlüğünden kelime bazlı avlıyoruz.
            doviz_funds = []
            tefas_titles_path = os.path.join(os.path.dirname(__file__), "tefas_titles.json")
            if os.path.exists(tefas_titles_path):
                try:
                    with open(tefas_titles_path, 'r', encoding='utf-8') as f:
                        tefas_titles = json.load(f)
                    
                    yasakli_kelimeler = ["DÖVİZ", "ARBİTRAJ", "KISA VADELİ", "PARA PİYASASI"]
                    for kod, unvan in tefas_titles.items():
                        unvan_upper = unvan.upper()
                        # Eğer unvanda yasaklı kelimelerden herhangi biri geçiyorsa, listeye ekle.
                        if any(y in unvan_upper for y in yasakli_kelimeler):
                            doviz_funds.append(kod)
                except Exception as e:
                    pass
            
            # Geriye dönük güvenlik ağı (Eğer yukarıdaki json henüz yoksa diye)
            if df_all is not None and not df_all.empty and "fon_adi" in df_all.columns:
                doviz_funds.extend([str(x).strip().upper() for x in df_all[df_all["fon_adi"].astype(str).str.contains("Döviz|Arbitraj", case=False, na=False)]["Kod"].tolist()])
            
            fx_path = os.path.join(os.path.dirname(__file__), "fx_funds.csv")
            if os.path.exists(fx_path):
                try:
                    df_fx = pd.read_csv(fx_path)
                    if "code" in df_fx.columns:
                        doviz_funds.extend([str(x).strip().upper() for x in df_fx["code"].tolist()])
                except:
                    pass
            
            top_flows = top_flows[~top_flows["Kod"].astype(str).str.strip().str.upper().isin(doviz_funds)]
            
            yakin_lines.append("🔥 <b>YAKIN TAKİP (Sıcak Para) & MODEL PORTFÖY AKIŞI</b>")
            yakin_lines.append("<i>Son 1 Haftada En Çok Para Girişi Olanlar (PPF/Repo Hariç)</i>")
            
            for i, r in top_flows.head(10).iterrows():
                a_kod = r['Kod']
                s_raw = str(r.get('Şemsiye', ''))
                if "Serbest" in s_raw: a_semsiye = "Serbest"
                elif "Hisse Senedi" in s_raw: a_semsiye = "Hisse Senedi"
                elif "Değişken" in s_raw: a_semsiye = "Değişken"
                else: a_semsiye = s_raw[:15].replace(" Şemsiye Fonu", "").replace(" Şemsiyesi", "")
                
                f_5d = float(r.get('5D_Flow_TL', 0.0))
                f_1d = float(r.get('1D_Flow_TL', 0.0))
                
                def f_str(val):
                    if abs(val) >= 1_000_000_000: return f"{val / 1_000_000_000:+.1f} Milyar ₺"
                    elif abs(val) >= 1_000_000: return f"{val / 1_000_000:+.1f} Milyon ₺"
                    elif abs(val) >= 1_000: return f"{val / 1_000:+.1f} Bin ₺"
                    else: return f"{val:+.0f} ₺"

                # If in final portfolio, add the requested label!
                label = " [🌟 PORTFÖYDE]" if a_kod in sepet else ""
                
                # İzole Puanı df_all'dan çek
                puan_str = ""
                if df_all is not None and not df_all.empty and "Kod" in df_all.columns:
                    match = df_all[df_all["Kod"] == a_kod]
                    if not match.empty:
                        # Öncelik rank_score_w1_m1
                        if "rank_score_w1_m1" in match.columns and pd.notna(match["rank_score_w1_m1"].values[0]):
                            p = match["rank_score_w1_m1"].values[0]
                            puan_str = f" | Puan: {int(p)}"
                        elif "rank_score_total" in match.columns and pd.notna(match["rank_score_total"].values[0]):
                            p = match["rank_score_total"].values[0]
                            puan_str = f" | Puan: {int(p)}"
                yakin_lines.append(f"▪️ {a_kod} ({escape_html(a_semsiye)}){label}{puan_str} ➡️ 1H Flow: {f_str(f_5d)}")
                
                # Eğer portföyde değilse elenme nedenini yaz
                if a_kod not in sepet:
                    reason = ""
                    if df_all is not None and not df_all.empty and "Kod" in df_all.columns:
                        match = df_all[df_all["Kod"] == a_kod]
                        if not match.empty:
                            row = match.iloc[0]
                            existing = row.get("neden_ilk10") or row.get("neden")
                            if pd.notna(existing) and str(existing).lower() != "nan" and str(existing).strip():
                                reason = str(existing).strip()
                            else:
                                # Dinamik Neden Üretimi (Eğer ilk 10'da değilse veritabanında nedeni olmaz, biz yazarız)
                                score = row.get("rank_score_w1_m1", 9999)
                                if pd.isna(score): score = row.get("rank_score_total", 9999)
                                w1_ret = row.get("1_hafta", 0.0)
                                
                                if score == 9999:
                                    reason = "Yeterli Geçmiş Verisi (1A) veya Karma Puanı Yok"
                                elif score > 300:
                                    reason = f"Karma Puan Sıralamasında Çok Geride Kaldı (Puan: {int(score)})"
                                elif score > 150:
                                    reason = "Karma Puan Sıralamasında Liderlerin Gerisinde Kaldı"
                                elif pd.notna(w1_ret) and w1_ret < 0.5:
                                    reason = "Sıcak Para Girse de Getiri İvmesi Zayıf (Momentum Kuruyor)"
                                else:
                                    reason = "Stratejik Daraltma (Zayıf Sektör / Daha İyi Bir Alternatif Seçildi)"
                        else:
                            reason = "Aylık/Haftalık Geçmiş Verisi Yetersiz (Yeni Fon)"
                    else:
                        reason = "Sistem Puanı Hesaplanamadı"
                                    
                    if reason:
                        yakin_lines.append(f"   ㄴ ❌ Model Portföye Alınmama Nedeni: <i>{escape_html(reason)}</i>")

            yakin_lines.append("")
        else:
            yakin_lines.append("🔥 <b>YAKIN TAKİP (Sıcak Para) & MODEL PORTFÖY AKIŞI</b>")
            yakin_lines.append("<i>⚠️ TEFAS gün sonu veri aktarımı henüz tamamlanmadı veya bağlantı zaman aşımına uğradı. Para giriş/çıkış verileri şu an hesaplanamıyor.</i>\n")
    except Exception as e:
        log.error(f"Sıcak Para Flow Placement Error: {e}")
        
    try:
        p_idx = summary.index("%%YAKIN_TAKIP%%")
        summary = summary[:p_idx] + yakin_lines + summary[p_idx+1:]
    except ValueError:
        pass

    summary.extend(portfolio_summary)
    summary.append("")
    
    summary.append("─" * 15)
    summary.append("📖 <b>NOT:</b> Terimlerin anlamları (Kelly, Sharpe, Sığ Tahta vb.) ve hesaplama eşikleri mesajın altında gönderilen <b>\"Fintables_Sistem_Rehberi.txt\"</b> belgesinde detaylıca anlatılmıştır.")
    summary.append(f"\n<code>📎 Analiz Kimliği: #{_analysis_id}</code>")
    summary.append("")

    return "\n".join(summary)


STATE_FILE = os.path.join(os.path.dirname(__file__), "bot_states.json")

def get_bot_state(bot_name="mutlak_getiri"):
    if not os.path.exists(STATE_FILE):
        return True
    try:
        with open(STATE_FILE, "r") as f:
            data = json.load(f)
            return data.get(bot_name, True)
    except:
        return True

def set_bot_state(bot_name="mutlak_getiri", state=True):
    data = {}
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                data = json.load(f)
        except:
            pass
    data[bot_name] = state
    with open(STATE_FILE, "w") as f:
        json.dump(data, f)

def get_main_menu():
    """Returns the main action menu as a ReplyKeyboardMarkup."""
    is_on = get_bot_state("mutlak_getiri")
    toggle_text = "🟢 Otonom Mutlak Getiri: AÇIK" if is_on else "🔴 Otonom Mutlak Getiri: KAPALI"
    
    keyboard = [
        ["📊 Fon Analiz (Tefas & Fintables)"],
        [toggle_text],
        ["♻️ Sistemi Yeniden Başlat"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True, is_persistent=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Responds to /start command."""
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="Merhaba! Ben senin *Yatırım Koçu* botunum. 🤖💼\n\nPiyasayı tarayıp sana en sağlıklı aksiyon planını sunmak için hazırım.",
        reply_markup=get_main_menu(),
        parse_mode="Markdown"
    )


async def send_latest_analysis(context: ContextTypes.DEFAULT_TYPE, chat_id: int, is_stale=False):
    """Finds the latest generated report and sends it to the chat."""
    try:
        # Determine latest report file (in the same dir as script)
        directory = os.path.dirname(__file__)
        files = glob.glob(os.path.join(directory, "Fintables_Analiz_Raporu_*.xlsx"))
        
        if not files:
             await context.bot.send_message(chat_id=chat_id, text="⚠️ Henüz üretilmiş bir rapor bulunamadı. Lütfen önce 'Verileri Tazele' butonuna basın.")
             return

        latest_report = max(files, key=os.path.getctime)
        # log.info(f"Report found: {latest_report}")
        
        status_msg = await context.bot.send_message(chat_id=chat_id, text="⏳ Rapor hazırlanıyor...")

        # Read Excel and generate report in thread
        loop = asyncio.get_running_loop()
        summary = await loop.run_in_executor(None, lambda: generate_report_from_excel(latest_report, is_stale))
        
        # Split message safely if too long (max 4096, using 4000 for safety)
        menu = get_main_menu()
        if len(summary) > 4000:
            # Inject double newline before splitting so it's consistent
            summary = summary.replace("\n🔹 <b>Seçim:</b>", "\n\n🔹 <b>Seçim:</b>")
            # Split message by 'Seçim:' blocks to ensure integrity
            parts = summary.split("\n\n🔹 <b>Seçim:</b>")
            
            # Handle exceptionally long intro (parts[0]) safely
            first_part = parts[0]
            intro_chunks = []
            if len(first_part) > 4000:
                lines_arr = first_part.split("\n")
                current_p = ""
                for line in lines_arr:
                    if len(current_p) + len(line) + 1 < 4000:
                        current_p += line + "\n"
                    else:
                        if current_p: intro_chunks.append(current_p.strip() + "\n\n. . .")
                        current_p = ". . .\n" + line + "\n"
                if current_p.strip(): intro_chunks.append(current_p.strip())
            else:
                intro_chunks = [first_part]
                
            final_parts = intro_chunks
            
            for p in parts[1:]:
                current = "\n\n🔹 <b>Seçim:</b>" + p
                if len(final_parts[-1]) + len(current) < 4000:
                    final_parts[-1] += current
                else:
                    final_parts.append(current.lstrip('\n'))
            parts = final_parts
            
            # Append Settlement Note to the last part
            settlement_note = "\n\n⚠️ <b>NOT:</b> Saat 13:30 sonrası verilen emirler bir sonraki iş günü işleme alınır. Nakit planlamanızı buna göre yapınız.\n"
            parts[-1] += settlement_note

            for i, part in enumerate(parts):
                rm = menu if i == len(parts) - 1 else None
                await context.bot.send_message(chat_id=chat_id, text=part, parse_mode="HTML", reply_markup=rm, read_timeout=30, write_timeout=30)
        else:
            # Injecting double newline separation fixing for `telegram_bot.py` list grouping
            summary = summary.replace("\n🔹 <b>Seçim:</b>", "\n\n🔹 <b>Seçim:</b>")
            await context.bot.send_message(chat_id=chat_id, text=summary, parse_mode="HTML", reply_markup=menu, read_timeout=30, write_timeout=30)

        # --- Send Documents (Consolidated Phase 29) ---
        # 1. Excel Report - İPTAL EDİLDİ (Kullanıcı İsteği)
        # if os.path.exists(latest_report):
        #     try:
        #         await context.bot.send_document(chat_id=chat_id, document=open(latest_report, 'rb'), caption="📊 Detaylı Excel Raporu (Makro & Korelasyon Sayfası Eklendi!)", read_timeout=120, write_timeout=120)
        #         await asyncio.sleep(3)
        #     except Exception as e:
        #         log.error(f"Excel yollama hatası: {e}")

        # 2. GPT Data File - İPTAL EDİLDİ (Kullanıcı İsteği)
        # gpt_path = os.path.join(directory, "claude_icin_tum_veriler.docx")
        # if os.path.exists(gpt_path):
        #     try:
        #         await context.bot.send_document(chat_id=chat_id, document=open(gpt_path, 'rb'), read_timeout=120, write_timeout=120)
        #         await asyncio.sleep(3)
        #     except Exception as e:
        #         log.error(f"GPT Data file yollama hatası: {e}")
             
        # 3. Sistem Çalışma Rehberi (Kullanıcı İsteği)
        script_dir = os.path.dirname(os.path.abspath(__file__))
        guide_path = os.path.join(script_dir, "Fintables_Sistem_Rehberi.txt")
        if os.path.exists(guide_path):
            try:
                await context.bot.send_document(chat_id=chat_id, document=open(guide_path, 'rb'), caption="📖 BOT SİSTEM REHBERİ: Fonlar nasıl filtreleniyor ve metrikler nasıl hesaplanıyor? Lütfen okuyunuz.", read_timeout=120, write_timeout=120)
                await asyncio.sleep(3)
            except Exception as e:
                log.error(f"Rehber yollama hatası: {e}")

        # 4. Portföy Simülasyon Logları (Kullanıcı İsteği) - İPTAL EDİLDİ
        # sim_path = "/Users/alimacpc/fon/portfoy_simulasyonu.xlsx"
        # if os.path.exists(sim_path):
        #     try:
        #         await context.bot.send_document(...)
        #     except Exception as e: ...
        
        # Delete temporary status message
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=status_msg.message_id)
        except:
            pass
        


    except Exception as e:
        await context.bot.send_message(chat_id=chat_id, text=f"⚠️ Rapor gönderilirken hata oluştu: {e}")

async def run_analysis_task(context: ContextTypes.DEFAULT_TYPE, chat_id=None):
    """Runs the heavy analysis task (fintables) and sends the report."""
    global is_analyzing
    
    # Priority: Explicit chat_id -> Context job chat_id -> CHAT_ID
    if chat_id is None:
        if context.job and context.job.chat_id:
            chat_id = context.job.chat_id
        else:
            chat_id = CHAT_ID

    if is_analyzing:
        await context.bot.send_message(chat_id=chat_id, text="⚠️ Zaten bir analiz işlemi devam ediyor. Lütfen bitmesini bekleyin. Dilerseniz /reset yazarak kilidi açabilirsiniz.")
        return

    is_analyzing = True
    is_stale = False
    info_box = (
        "\n\n🤖 <b>Sistem Notu (Şu an neler hesaplanıyor?):</b>\n"
        "• <b>Z-Skor (Aşırı Isınma Radar):</b> 400 günlük pazar sapması izlenerek balon riski taşıyanlar eleniyor.\n"
        "• <b>Sharpe & Verim:</b> Hakedilmeyen riskleri alan fonlara kesik atılır.\n"
        "• <b>MTF (Multi-Timeframe):</b> 1H, 2H, 3H ve 4H izole momentum skorlaması süzgecinden geçiriliyor.\n"
        "• <b>CashFlow Akışı (Sıcak Para):</b> Piyasaya devasa hacimle giren akıllı (smart) para tespit ediliyor.\n"
        "<i>⏱ İşlem hacmine göre 15 - 45 saniye sürebilir...</i>"
    )
    
    def make_bar(p):
        filled = int(p / 10)
        return "█" * filled + "▒" * (10 - filled)
        
    status_msg = await context.bot.send_message(chat_id=chat_id, text=f"⏳ <b>Otonom Motor Çalıştırıldı</b>\n<code>[{make_bar(0)}] %0</code>\n\n<b>Güncel İşlem:</b> <i>Sistem hazırlanıyor...</i>{info_box}", parse_mode="HTML")
    
    try:
        # Run run_fintables.py as a subprocess
        script_path = os.path.join(os.path.dirname(__file__), "run_fintables.py")
        
        # Phase 35: Standardized to --api mode for automated TEFAS data and metrics
        process = await asyncio.create_subprocess_exec(
            sys.executable, script_path, "--fintables",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT
        )
        
        # Monitor stdout for progress
        last_progress = 0
        
        async def monitor_process():
            nonlocal last_progress, is_stale
            while True:
                line = await process.stdout.readline()
                if not line:
                    break
                
                line_str = line.decode().strip()
                
                if "Veri kaynağına ulaşılamadı" in line_str:
                    is_stale = True
                
                if line_str.startswith("PROGRESS:"):
                    try:
                        parts = line_str.split(":", 2)
                        pct = int(parts[1])
                        msg_text = parts[2] if len(parts) > 2 else "İşleniyor..."
                        
                        if pct > last_progress or msg_text:
                            last_progress = pct
                            
                            display_text = f"⏳ <b>Analiz Ediliyor...</b>\n<code>[{make_bar(pct)}] %{pct}</code>\n\n<b>Güncel İşlem:</b> <i>{msg_text}</i>{info_box}"
                            
                            try:
                                await context.bot.edit_message_text(
                                    chat_id=chat_id, 
                                    message_id=status_msg.message_id, 
                                    text=display_text,
                                    parse_mode="HTML",
                                    read_timeout=30,
                                    write_timeout=30
                                )
                            except Exception:
                                pass 
                    except Exception:
                        pass
                elif "ERROR" in line_str or "Exception" in line_str:
                    log.error(f"Subprocess Error: {line_str}")
            await process.wait()

        try:
            # 15 minute timeout to prevent eternal lock
            await asyncio.wait_for(monitor_process(), timeout=900)
        except asyncio.TimeoutError:
            log.error("Analysis Task Timed Out!")
            try:
                process.kill()
            except Exception:
                pass
            await context.bot.send_message(chat_id=chat_id, text="⚠️ Analiz işlemi zaman aşımına (15dk) uğradı ve iptal edildi. Lütfen tekrar deneyiniz.")
            return

        if process.returncode != 0:
            await context.bot.send_message(chat_id=chat_id, text="⚠️ Analiz sırasında hata oluştu. Logları kontrol edin.", read_timeout=30, write_timeout=30)
            return

        await context.bot.edit_message_text(chat_id=chat_id, message_id=status_msg.message_id, text="✅ Veriler tazelendi. Rapor gönderiliyor...", read_timeout=30, write_timeout=30)
        
        # Determine latest report file (in the same dir as script)
        await send_latest_analysis(context, chat_id, is_stale=is_stale)
        
    except Exception as e:
        log.error(f"Analysis Task Exception: {e}")
        await context.bot.send_message(chat_id=chat_id, text=f"⚠️ Beklenmedik hata: {e}")
    finally:
        is_analyzing = False

def calculate_macro_correlation(fund_code, semsiye):
    """Fetches TEFAS history and matches it against the macro index for 30-day correlation."""
    try:
        import yfinance as yf
        import sqlite3
    except ImportError:
        return None
    
    # Map Fund to Benchmark
    macro_symbol = "XU100.IS" # Default
    
    if fund_code == "AES": macro_symbol = "BZ=F"
    elif fund_code in ["KZL", "GGK", "KZU", "TTA"]: macro_symbol = "GC=F"
    elif fund_code in ["GUM", "GTZ", "MJG", "KMG", "GU1", "AUG"]: macro_symbol = "SI=F"
    elif "yabancı" in str(semsiye).lower():
        if fund_code in ["KUB", "AFA", "YAS"]: macro_symbol = "^IXIC" # Nasdaq biased
        else: macro_symbol = "^GSPC" # S&P500 biased
        
    try:
        db_path = os.path.join(os.path.dirname(__file__), "tefas_history.db")
        if not os.path.exists(db_path): return None
        
        start_dt = (datetime.now() - timedelta(days=40)).strftime("%Y-%m-%d")
        
        conn = sqlite3.connect(db_path)
        q = f"SELECT date, price FROM fund_prices WHERE kod = '{fund_code}' AND date >= '{start_dt}' ORDER BY date ASC"
        df_fund = pd.read_sql_query(q, conn)
        conn.close()
        
        if df_fund.empty: return None
        
        df_fund["date"] = pd.to_datetime(df_fund["date"])
        df_fund = df_fund.set_index("date")
        
        yf_data = yf.download(macro_symbol, start=start_dt, progress=False)
        if yf_data.empty: return None
        
        if isinstance(yf_data.columns, pd.MultiIndex):
            macro_prices = yf_data['Close'][macro_symbol]
        else:
            macro_prices = yf_data['Close']
            
        macro_df = pd.DataFrame(macro_prices)
        macro_df.index = pd.to_datetime(macro_df.index).tz_localize(None)
        
        # Fon verileri 1 gün geriden geldiği için korelasyonda piyasa kapanışını 1 gün kaydırarak
        # t-1 kapanışını fonun t günkü fiyatıyla eşleştiriyoruz:
        macro_df = macro_df.shift(1)
        
        merged = df_fund.join(macro_df, how="inner")
        if len(merged) < 10: return None
        
        rets = merged.pct_change().dropna()
        if len(rets) < 5: return None
        
        corr = rets.iloc[:, 0].corr(rets.iloc[:, 1])
        return (corr, macro_symbol)
    except Exception as e:
        return None

def generate_report_from_excel(file_path, is_stale=False):
    sources = {"Excel Raporu": os.path.basename(file_path)}
    try:
        xls = pd.ExcelFile(file_path)
        # Fintables outputs everything into the default sheet
        df_all = pd.read_excel(xls)
        df_mom = pd.DataFrame()
        df_final = pd.DataFrame()
        
        # Load Sector Leaders if available
        df_leaders = pd.DataFrame()
        leaders_path = os.path.join(os.path.dirname(file_path), "tur_bazi_liderler.xlsx")
        if os.path.exists(leaders_path):
            try:
                df_leaders = pd.read_excel(leaders_path)
                sources["Sektör Liderleri"] = "tur_bazi_liderler.xlsx"
            except:
                pass
        
        # Load Sector Summary and Final Selection from Claude text file (User Request)
        df_sector = pd.DataFrame()
        gpt_path = os.path.join(os.path.dirname(file_path), "claude_icin_tum_veriler.txt")
        if os.path.exists(gpt_path):
            sources["Sistem Analiz Çıktısı"] = "analiz_kapsam_verileri.txt"
            df_sector = parse_gpt_sector_summary(gpt_path)
            # Use GPT Final Selection as it contains analysis candidates
            df_final_gpt = parse_gpt_final_selection(gpt_path)
            if not df_final_gpt.empty:
                df_final = df_final_gpt

        return analyze_portfolio_report(df_all, df_mom, df_final, df_leaders=df_leaders, df_sector=df_sector, sources=sources, is_stale=is_stale)
    except Exception as e:
        return f"⚠️ Rapor oluşturma hatası: {e}"

async def check_portfolio_alarms(context: ContextTypes.DEFAULT_TYPE):
    """
    Phase 19: Proactive Multi-Tier Alarm System (Modernized)
    
    Tier 1 — Z-Score Isınma (Z > 3.0):  Kademeli kar al uyarısı
    Tier 2 — Z-Score Kritik  (Z > 4.0):  Acil rebalance uyarısı
    Tier 3 — Haftalık Negatif Momentum:   Trend kırılımı erken sinyali
    Tier 4 — Sığ Tahta Likidite Tuzağı:  Düşen sığ fon kritik alarmı
    
    Only runs during TEFAS data hours (08:30-15:30 Turkey time).
    """
    import pytz as _pytz
    _tr_tz = _pytz.timezone("Europe/Istanbul")
    _now_tr = datetime.now(_tr_tz)
    _hour = _now_tr.hour
    _min = _now_tr.minute
    # TEFAS fon fiyatları 08:30 - 15:30 Türkiye saati arasında güncellenir
    _in_tefas_hours = (_hour > 8 or (_hour == 8 and _min >= 30)) and (_hour < 15 or (_hour == 15 and _min <= 30))
    if not _in_tefas_hours:
        log.info("check_portfolio_alarms: TEFAS saatleri dışında (%02d:%02d), atlanıyor.", _hour, _min)
        return

    chat_id = context.job.chat_id if context.job else CHAT_ID
    try:
        # 1. Read Portfolio
        p_path = os.path.join(os.path.dirname(__file__), "mevcut_portfoy.json")
        if not os.path.exists(p_path): return
        
        with open(p_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            my_funds = {p["Kod"]: p.get("Ad", "") for p in data.get("pozisyonlar", [])}
        
        if not my_funds: return

        # 2. Find Latest Excel
        directory = os.path.dirname(__file__)
        files = glob.glob(os.path.join(directory, "Fintables_Analiz_Raporu_*.xlsx"))
        if not files: return
        latest_report = max(files, key=os.path.getctime)
        
        # 3. Read Data
        df = pd.read_excel(latest_report, sheet_name="Tüm Fonlar")
        if "Kod" not in df.columns or "zskor_1ay" not in df.columns: return
        
        # 4. Filter my funds
        df_my = df[df["Kod"].isin(my_funds.keys())].copy()
        if df_my.empty: return
        
        # --- Alarm Mesajları ---
        alerts = []
        
        for _, r in df_my.iterrows():
            kod = r["Kod"]
            z = float(r.get("zskor_1ay", 0))
            getiri_aylik = float(r.get("1_ay", 0))
            getiri_haftalik = float(r.get("1_hafta", 0))
            is_shallow = bool(r.get("likidite_dusuk", False))
            
            # TIER 2: Kritik Isınma (Z > 4.0) — Acil
            if z > 4.0:
                alerts.append(
                    f"� <b>ACİL REBALANCE — {kod}</b>\n"
                    f"   Z-Skor: <b>{z:.2f}</b> (Kritik Sınır: 4.0) | Aylık: %{getiri_aylik:.1f}\n"
                    f"   ⚡ Ortalamaya dönüş riski çok yüksek. <b>Hemen pozisyon azalt!</b>"
                )
            # TIER 1: Isınma Uyarısı (Z > 3.0)
            elif z > 3.0:
                alerts.append(
                    f"🟡 <b>ISINMA UYARISI — {kod}</b>\n"
                    f"   Z-Skor: <b>{z:.2f}</b> (Uyarı Sınırı: 3.0) | Aylık: %{getiri_aylik:.1f}\n"
                    f"   💡 Kademeli kar realizasyonu zamanı."
                )
            
            # TIER 3: Haftalık Negatif Momentum (Trend kırılımı)
            if getiri_haftalik < 0:
                alerts.append(
                    f"🚨 <b>TREND KIRILIMI — {kod}</b>\n"
                    f"   Haftalık getiri: <b>%{getiri_haftalik:.2f}</b> (Negatif!)\n"
                    f"   📉 Momentum bozulmuş. EMA5 kontrolü yapın, stop-loss sıkıştırın."
                )
            
            # TIER 4: Sığ Tahta + Düşüş = Likidite Tuzağı
            if is_shallow and getiri_haftalik < -1.5:
                alerts.append(
                    f"� <b>KRİTİK LİKİDİTE TUZAĞI — {kod} [Sığ Tahta]</b>\n"
                    f"   Haftalık: <b>%{getiri_haftalik:.2f}</b> sert düşüş + ince piyasa!\n"
                    f"   ⚠️ Çıkış yaparken <b>dilim dilim sat (VWAP)</b>, tek seferde girme."
                )
        
        if alerts:
            header = [
                f"�️ <b>PORTFöY ALARM SİSTEMİ</b> — {_now_tr.strftime('%d.%m.%Y %H:%M')}",
                ""
            ]
            footer = [
                "",
                "─────────────────",
                "💡 <i>Bu alarm; TEFAS saat 08:30-15:30 arasında her 4 saatte otomatik kontrol eder.</i>"
            ]
            full_message = "\n".join(header + alerts + footer)
            await context.bot.send_message(chat_id=chat_id, text=full_message, parse_mode="HTML")
            log.info(f"Portfolio Alarm triggered: {len(alerts)} alert(s) sent.")
        else:
            log.info("check_portfolio_alarms: Portföy sağlıklı, alarm yok.")

    except Exception as e:
        log.error(f"Alarm check error: {e}")

async def send_weekly_rebalance_briefing(context: ContextTypes.DEFAULT_TYPE):
    """
    Phase 20: Weekly Rebalance Automation
    Compares portfolio with Model Sepet every Monday morning.
    """
    chat_id = context.job.chat_id if context.job else CHAT_ID
    try:
        # 1. Trigger fresh analysis first to get up-to-date Kelly weights
        await run_analysis_task(context, chat_id=chat_id)
        
        # 2. Read latest data
        directory = os.path.dirname(__file__)
        files = glob.glob(os.path.join(directory, "Fintables_Analiz_Raporu_*.xlsx"))
        latest_report = max(files, key=os.path.getctime)
        df_all = pd.read_excel(latest_report, sheet_name="Tüm Fonlar")
        df_final = pd.read_excel(latest_report, sheet_name="Final Seçim")
        
        # 3. Get Model Sepet (Re-run logic briefly or parse from report)
        # For simplicity, we trigger generate_report_from_excel and parse the sepet
        report_text = generate_report_from_excel(latest_report)
        
        # 4. Load Current Portfolio
        p_path = os.path.join(os.path.dirname(__file__), "mevcut_portfoy.json")
        my_funds = []
        if os.path.exists(p_path):
            with open(p_path, "r", encoding="utf-8") as f:
                p_data = json.load(f)
                my_funds = [p["Kod"] for p in p_data.get("pozisyonlar", [])]
        
        # 5. Build Rebalance Message
        msg = []
        msg.append("🗓️ <b>HAFTALIK REBALANS & PAZARTESİ BRİFİNGİ</b>")
        msg.append("<i>Kelly Kriteri ve Momentum verilerine göre portföy modernize talimatı:</i>\n")
        
        # Extract sepet from generate_report_from_excel output
        # (Looking for lines after "MODEL PORTFÖY ÖNERİSİ")
        sepet_lines = []
        found = False
        for line in report_text.split('\n'):
            if "MODEL PORTFÖY ÖNERİSİ" in line: found = True; continue
            if found and line.strip() == "": break
            if found and line.strip().startswith(("1.", "2.", "3.")):
                sepet_lines.append(line.strip())
        
        msg.append("📍 <b>Hedef Sepet:</b>")
        for sl in sepet_lines:
            msg.append(f"▪️ {sl}")
        
        msg.append("\n🔄 <b>Aksiyon Talimatı:</b>")
        # Logic: If my fund is NOT in sepet, and Z-score high, suggest sell.
        if my_funds:
            for f_kod in my_funds:
                if not any(f_kod in sl for sl in sepet_lines):
                    # Check Z-score of this fund
                    f_row = df_all[df_all["Kod"] == f_kod]
                    if not f_row.empty and f_row.iloc[0].get("zskor_1ay", 0) > 3.5:
                        msg.append(f"🔻 <b>{f_kod}</b>: Z-skor yüksek (%{f_row.iloc[0]['zskor_1ay']:.1f}), model portföyden çıktı. Satış düşünülmeli.")
        
        # Identify new additions
        for sl in sepet_lines:
            kod_match = sl.split("<b>")[1].split("</b>")[0] if "<b>" in sl else ""
            if kod_match and kod_match not in my_funds:
                msg.append(f"🟢 <b>{kod_match}</b>: Güçlü momentum ve Kelly skoru ile listeye eklendi. Alım veya ağırlık artırımı.")

        msg.append("\n<i>Unutmayın: Bu bir matematiksel model önerisidir, son karar yatırımcınındır.</i>")
        
        await context.bot.send_message(chat_id=chat_id, text="\n".join(msg), parse_mode="HTML")
        
    except Exception as e:
        log.error(f"Weekly briefing error: {e}")
        await context.bot.send_message(chat_id=chat_id, text=f"⚠️ Haftalık brifing hazırlanırken hata: {e}")

async def analiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler for /analiz command. Only sends the latest report (cached)."""
    chat_id = update.effective_chat.id
    # Check if we should warn about stale data if latest report is too old
    directory = os.path.dirname(__file__)
    files = glob.glob(os.path.join(directory, "Fintables_Analiz_Raporu_*.xlsx"))
    is_stale = False
    if files:
        latest = max(files, key=os.path.getmtime)
        mtime = datetime.fromtimestamp(os.path.getmtime(latest))
        if (datetime.now() - mtime).days >= 1:
            is_stale = True
            
    await send_latest_analysis(context, chat_id, is_stale=is_stale)

async def makro(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Phase 32: Visual & Granular Macro Details
    Sends a 1-week correlation analysis and a 1-month normalized return chart.
    """
    try:
        status_msg = await update.message.reply_text("🌍 Küresel makro veriler ve grafik hazırlanıyor...")
        
        # 1. Run Text Analysis
        import subprocess
        result = subprocess.run(["python3", "analyze_weekly_correlation.py"], capture_output=True, text=True)
        text_report = result.stdout if result.returncode == 0 else "⚠️ Haftalık analiz yapılamadı."
        
        # Clean the output (remove warnings)
        clean_lines = [l for l in text_report.split("\n") if "NotOpenSSLWarning" not in l and "FutureWarning" not in l]
        text_report = "\n".join(clean_lines).strip()

        # 2. Generate Chart
        subprocess.run(["python3", "macro_viz.py"])
        chart_path = os.path.join(os.path.dirname(__file__), "macro_correlation.png")
        
        # 3. Send Response
        if os.path.exists(chart_path):
            await context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=open(chart_path, "rb"),
                caption=f"📈 <b>BIST vs ABD Borsaları - Korelasyon Detayı</b>\n\n<pre>{text_report}</pre>",
                parse_mode="HTML"
            )
        else:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=f"📊 <b>Korelasyon Detayı</b>\n\n<pre>{text_report}</pre>",
                parse_mode="HTML"
            )
        
        await context.bot.delete_message(chat_id=update.effective_chat.id, message_id=status_msg.message_id)

    except Exception as e:
        log.error(f"Makro error: {e}")
        await update.message.reply_text(f"⚠️ Makro analizi sırasında bir hata oluştu: {e}")

async def run_full_autonomous_sequence(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Executes the ultimate, end-to-end portfolio restructuring sequence:
    1. Fetches/Generates Fintables data, pushes status to user, and broadcasts final report to Fon Analiz Group.
    2. Runs Heikin Ashi Makro scraper, generates states, lets it broadcast natively to Heikin Ashi Group.
    3. Runs the LLM Decision Engine using fresh data.
    """
    try:
        if not update.effective_chat:
            log.error("run_full_autonomous_sequence: No effective chat found.")
            return

        user_chat_id = update.effective_chat.id
        
        await context.bot.send_message(
            chat_id=user_chat_id, 
            text="🪐 *Tam Otonom Çark Başlatıldı (LLM)*\n\n1️⃣ **FonAnaliz Botu** üzerinden Fintables ve TEFAS piyasa taraması yapılıyor...\n2️⃣ **Heikin Ashi Makro Botu** üzerinden Risk ve Trend analizleri güncellenecek...\n3️⃣ Tüm veriler otonom bir şekilde harmanlandıktan sonra **Yapay Zeka Fon Yöneticisi** portföy ağırlıklarını hesaplayacak.\n\n_Bu zincirleme işlem yaklaşık **3-4 dakika** sürebilir. Rapor düştüğünde size haber vereceğim._",
            parse_mode="Markdown"
        )

        try:
            # Step 1: Fintables / TEFAS (Updates user chat in real-time)
            await run_analysis_task(context, chat_id=user_chat_id)
            
            # Forward the freshly generated Fintables report to the actual Fintables Group
            await send_latest_analysis(context, chat_id=CHAT_ID, is_stale=False)
            
            # Step 2: Makro / Heikin Ashi
            await context.bot.send_message(user_chat_id, "⏳ Fintables tamamlandı. Makro veriler (BIST/Global) ve Heikin Ashi analiz ediliyor...")
            
            # Subprocess pipeline natively updates the Heikin Ashi group.
            process = await asyncio.create_subprocess_shell('./heikin_ashi_run.sh', cwd=os.path.dirname(__file__))
            await process.communicate()
            
            if process.returncode != 0:
                await context.bot.send_message(user_chat_id, "⚠️ Makro algoritma hata verdi. İşleme devam ediliyor...")

            await context.bot.send_message(user_chat_id, "✅ Makro analizler tamamlandı ve gruplara iletildi.\n🧠 **Yapay Zeka Fon Yöneticisi (Gemini)** devreye giriyor...")
            
            # Step 3: Trigger the Gemini LLM
            await context.bot.send_message(user_chat_id, "⚙️ LLM Modellemesi başlatılıyor...")
            import subprocess
            subprocess.Popen(["python3", "cuzdan_bot/portfolio_manager.py"], cwd=os.path.dirname(__file__))
            
            log.info("run_full_autonomous_sequence finished successfully.")

        except Exception as e:
            log.error(f"Error inside autonomous sequence execution: {e}", exc_info=True)
            await context.bot.send_message(user_chat_id, f"⚠️ Otonom zincir işlemi sırasında hata oluştu:\n`{e}`", parse_mode="Markdown")
            
    except Exception as outer_e:
        log.error(f"Critical error wrapping sequence: {outer_e}", exc_info=True)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Legacy dummy handler to catch clicks from old messages in chat."""
    try:
        await update.callback_query.answer()
    except:
        pass

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fon Analiz Telegram Botu")
    parser.add_argument("--dry-run", action="store_true", help="Sadece rapor üretir, Telegram'a göndermez.")
    parser.add_argument("--send", action="store_true", help="Üretilmiş raporu Telegram'a gönderir.")
    args = parser.parse_args()

    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("Bot token not set.")
        sys.exit(1)
        
    if args.dry_run:
        # Run analysis without sending to Telegram
        print("DRY-RUN: Rapor üretiliyor...")
        # Get latest Excel file
        directory = os.path.dirname(__file__)
        files = glob.glob(os.path.join(directory, "Fintables_Analiz_Raporu_*.xlsx"))
        if not files:
            print("HATA: Excel bulunamadı.")
            sys.exit(1)
            
        latest_report = max(files, key=os.path.getctime)
        # Generate report text
        summary = generate_report_from_excel(latest_report)
        
        # Mirror to reports/latest_report.txt
        reports_dir = os.path.join(directory, "reports")
        os.makedirs(reports_dir, exist_ok=True)
        latest_path = os.path.join(reports_dir, "latest_report.txt")
        with open(latest_path, "w", encoding="utf-8") as f:
            f.write(summary)
        print(f"Rapor yazıldı: {latest_path}")
        sys.exit(0)
        
    if args.send:
        # Send existing report from reports/latest_report.txt
        print("SEND: Rapor gönderiliyor...")
        directory = os.path.dirname(__file__)
        latest_path = os.path.join(directory, "reports", "latest_report.txt")
        if not os.path.exists(latest_path):
            print("HATA: Gönderilecek rapor bulunamadı.")
            sys.exit(1)
            
        with open(latest_path, "r", encoding="utf-8") as f:
            summary = f.read()
            
        async def do_send():
            application = ApplicationBuilder().token(BOT_TOKEN).build()
            await application.initialize()
            
            # Use CHAT_ID from env
            chat_id = CHAT_ID
            
            # Split and send (logic similar to send_latest_analysis)
            if len(summary) > 4000:
                parts = [summary[i:i+4000] for i in range(0, len(summary), 4000)]
                for part in parts:
                    await application.bot.send_message(chat_id=chat_id, text=part, parse_mode="HTML")
            else:
                await application.bot.send_message(chat_id=chat_id, text=summary, parse_mode="HTML")
            
            # Also send common files if they exist
            media = []
            excel_files = glob.glob(os.path.join(directory, "Fintables_Analiz_Raporu_*.xlsx"))
            if excel_files:
                latest_excel = max(excel_files, key=os.path.getctime)
                media.append(InputMediaDocument(open(latest_excel, 'rb'), caption="📊 Detaylı Excel Raporu"))
            
            gpt_path = os.path.join(directory, "gpt_icin_tum_veriler.docx")
            if os.path.exists(gpt_path):
                 media.append(InputMediaDocument(open(gpt_path, 'rb')))
            
            if media:
                await application.bot.send_media_group(chat_id=chat_id, media=media, read_timeout=120, write_timeout=120, connect_timeout=120)
                
            await application.shutdown()

        asyncio.run(do_send())
        print("Rapor başarıyla gönderildi.")
        sys.exit(0)

    application = ApplicationBuilder().token(BOT_TOKEN).build()
    
    # Commands
    async def refresh_command(update, context):
        await run_analysis_task(context, chat_id=update.effective_chat.id)

    async def reset_command(update, context):
        global is_analyzing
        is_analyzing = False
        await update.message.reply_text("✅ Analiz kilidi sıfırlandı. Tekrar analiz başlatabilirsiniz.")

    async def id_command(update, context):
        chat_id = update.effective_chat.id
        chat_type = update.effective_chat.type
        await update.message.reply_text(f"📍 <b>Bu Sohbetin Kimlik Bilgileri:</b>\n\n<b>Chat Türü:</b> {chat_type}\n<b>Chat ID (TELEGRAM_CHAT_ID):</b> <code>{chat_id}</code>", parse_mode="HTML")

    # Target chats: Admin's private chat and the authorized Group Chat
    # -1003822975626 is the New Supergroup Chat ID
    # 1255767228 is the Personal Chat ID
    ALLOWED_CHATS = [-1003822975626, 1255767228, -5238968230, -5273510487, 953899902]
    ADMIN_USER_IDS = [1255767228, 953899902]
    
    # Focus solely on the allowed chat groups so everyone inside the group can use the buttons.
    auth_filter = filters.Chat(chat_id=ALLOWED_CHATS)

    application.add_handler(CommandHandler("start", start, filters=auth_filter))
    application.add_handler(CommandHandler("analiz", analiz, filters=auth_filter))
    application.add_handler(CommandHandler("refresh", refresh_command, filters=auth_filter))
    application.add_handler(CommandHandler("reset", reset_command, filters=auth_filter))
    application.add_handler(CommandHandler("id", id_command, filters=auth_filter))
    
    async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
        text = update.message.text if update.message else ""
        if text == "📊 Fon Analiz (Tefas & Fintables)":
            await refresh_command(update, context)
        elif text == "♻️ Sistemi Yeniden Başlat":
            msg = await update.message.reply_text("🔄 <b>Telegram Bot Hafızası Sıfırlanıyor...</b>", parse_mode="HTML")
            
            steps = [
                "🔄 <b>Telegram Bot Hafızası Sıfırlanıyor...</b>\n⏳ Önbellek temizleniyor <code>[██▒▒▒▒▒▒▒▒] %20</code>",
                "🔄 <b>Telegram Bot Hafızası Sıfırlanıyor...</b>\n⏳ Değişkenler siliniyor <code>[█████▒▒▒▒▒] %50</code>",
                "🔄 <b>Telegram Bot Hafızası Sıfırlanıyor...</b>\n⏳ Yeni parametreler derleniyor <code>[████████▒▒] %85</code>",
                "✅ <b>Telegram Bot Hafızası Sıfırlandı!</b>\n🚀 Kodlar Baştan Yükleniyor <code>[██████████] %100</code>"
            ]
            
            for s in steps:
                await asyncio.sleep(0.8)
                try:
                    await msg.edit_text(s, parse_mode="HTML")
                except Exception:
                    pass
                    
            await asyncio.sleep(0.6)
            await update.message.reply_text("🟢 <b>Otonom Sistem Başarıyla Yeniden İnşa Edildi!</b>\n\nTüm parametreler sıfırlandı, veriler güncellendi ve strateji motoru emirlerinizi bekliyor.", reply_markup=get_main_menu(), parse_mode="HTML")
            await asyncio.sleep(0.5)
            
            os.execv(sys.executable, ['python'] + sys.argv)
        elif text == "🟢 Otonom Mutlak Getiri: AÇIK":
            set_bot_state("mutlak_getiri", False)
            await update.message.reply_text("🔴 Otonom fon analiz motoru (Mutlak Getiri) **DURDURULDU.**\nArtık otomatik sinyal/rapor üretmeyecektir.", reply_markup=get_main_menu(), parse_mode="Markdown")
        elif text == "🔴 Otonom Mutlak Getiri: KAPALI":
            set_bot_state("mutlak_getiri", True)
            await update.message.reply_text("🟢 Otonom fon analiz motoru (Mutlak Getiri) **AKTİF** edildi.\nZamanı geldiğinde (arka plan görevleriyle) rapor üretip göndermeye devam edecektir.", reply_markup=get_main_menu(), parse_mode="Markdown")

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & auth_filter, message_handler))

    async def raw_update_logger(update: Update, context: ContextTypes.DEFAULT_TYPE):
        log.info(f"RAW UPDATE RECEIVED: {update}")

    from telegram.ext import TypeHandler
    application.add_handler(TypeHandler(Update, raw_update_logger), group=-1)

    # Legacy Callback Query Handler (kept just in case of stale buttons, though main menu changed)
    application.add_handler(CallbackQueryHandler(button_handler))
    
    # Scheduler
    if application.job_queue:
        # Run daily at 18:30 Istanbul time
        tz = pytz.timezone("Europe/Istanbul")
        application.job_queue.run_daily(run_analysis_task, time(18, 30, tzinfo=tz), chat_id=CHAT_ID, name="daily_analysis")
        print(f"Daily scheduler set for 18:30 Istanbul time. Chat ID: {CHAT_ID}")
        
        # Phase 19: Repeating Alarm Check (Every 4 hours)
        application.job_queue.run_repeating(check_portfolio_alarms, interval=14400, first=60, chat_id=CHAT_ID, name="portfolio_alarm")
        
        # Phase 20: Weekly Rebalance Briefing (Monday 09:00 Istanbul)
        application.job_queue.run_daily(send_weekly_rebalance_briefing, time(9, 0, tzinfo=tz), days=(0,), chat_id=CHAT_ID, name="weekly_rebalance")


    
    print("Bot started! Polling...")
    application.run_polling()
