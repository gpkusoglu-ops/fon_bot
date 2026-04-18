import os
import time
import requests
import logging
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import yfinance as yf
from ta.momentum import RSIIndicator
from ta.trend import MACD

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# BIST30 / Major Stocks derived from user's mapping
BIST_STOCKS = [
    'AKBNK', 'GARAN', 'ISCTR', 'YKBNK', 
    'THYAO', 'PGSUS', 'TAVHL', 
    'KCHOL', 'SAHOL', 
    'AEFES', 'ASELS', 'ASTOR', 'BIMAS', 'EKGYO', 'ENKAI', 
    'EREGL', 'FROTO', 'GUBRF', 'KRDMD', 'MGROS', 'PETKM', 
    'SASA',  'SISE',  'TCELL', 'TOASO', 'TRGYO', 'TTKOM', 
    'TUPRS', 'ULKER'
]

TELEGRAM_TOKEN = os.getenv("HEIKIN_ASHI_BOT_TOKEN", "8646677775:AAH8a8HDtN7zck6cumNdRILCf3lE6Roei20")
CHAT_ID = os.getenv("HEIKIN_ASHI_CHAT_ID", "-5133329939") # Tefas Analiz Piyasa or Mutlak Getiri target

def calculate_heikin_ashi(df):
    """Verilen standart yfinance DataFrame'ine Heikin Ashi mumlarını ekler."""
    ha_df = df.copy()
    ha_df['HA_Close'] = (df['Open'] + df['High'] + df['Low'] + df['Close']) / 4
    
    ha_open = [0.0] * len(df)
    ha_open[0] = (df['Open'].iloc[0] + df['Close'].iloc[0]) / 2
    
    ha_close_vals = ha_df['HA_Close'].values
    
    for i in range(1, len(df)):
        ha_open[i] = (ha_open[i-1] + ha_close_vals[i-1]) / 2
        
    ha_df['HA_Open'] = ha_open

    ha_df['HA_High'] = ha_df[['High', 'HA_Open', 'HA_Close']].max(axis=1)
    ha_df['HA_Low'] = ha_df[['Low', 'HA_Open', 'HA_Close']].min(axis=1)
    
    ha_df['HA_Trend'] = np.where(ha_df['HA_Close'] > ha_df['HA_Open'], 'GREEN', 'RED')
    return ha_df

def get_trend_age(ha_df):
    """Mevcut mum renginin ardışık olarak kaç mumdur devam ettiğini hesaplar."""
    trends = ha_df['HA_Trend'].tolist()
    if not trends: return 0, 'UNKNOWN'
    
    current_color = trends[-1]
    count = 0
    for t in reversed(trends):
        if t == current_color:
            count += 1
        else:
            break
    return count, current_color

def analyze_stock(ticker):
    symbol = f"{ticker}.IS"
    try:
        # 1. Aşama: Günlük (1D) Ana Yön ve Pusula Analizi (Heikin Ashi)
        df_1d = yf.download(symbol, period="3mo", interval="1d", progress=False)
        if df_1d.empty: return None
        
        # Flatten MultiIndex yfinance columns if needed
        if isinstance(df_1d.columns, pd.MultiIndex):
            df_1d.columns = df_1d.columns.droplevel(1)
            
        ha_1d = calculate_heikin_ashi(df_1d)
        trend_age, current_color = get_trend_age(ha_1d)
        
        # Filtre: Trend henüz yeni başlamış olmalı (1, 2 veya 3 günlük Taze Trend)
        if current_color != 'GREEN':
            return None # Ayı piyasasında veya düzeltmede olan hisseleri pas geç
        
        if trend_age > 3:
            return None # Trend çoktan olgunlaşmış, trene geç kalındı, pas geç
            
        last_price = df_1d['Close'].iloc[-1]
        
        # 2. Aşama: 1 Saatlik (1H) Sensörler ve Zamanlama Filtresi
        df_1h = yf.download(symbol, period="2wk", interval="1h", progress=False)
        if df_1h.empty: return None
        
        if isinstance(df_1h.columns, pd.MultiIndex):
            df_1h.columns = df_1h.columns.droplevel(1)
            
        rsi_1h = RSIIndicator(close=df_1h['Close'], window=14).rsi().iloc[-1]
        macd_1h = MACD(close=df_1h['Close']).macd_diff().iloc[-1] # Histogram
        
        # Filtre: RSI dip dönüşünde mi veya optimum ralli alanında mı? (Şişmemiş olmalı)
        # Aşırı satımdan (30) dönüş veya ivmelenme (40-65) aralığını istiyoruz.
        if rsi_1h > 70:
            return None # Kısa vadede şişmiş, 1D trend yeşil olsa bile geri alım yapabilir
            
        if macd_1h < 0:
            # Momentum hala eksi, yavaş yavaş toparlıyor olabilir ama garanti değil
            # Hibrit filtre: Kendi inisiyatifimizi koyarak histogramın pozitife dönmesini istiyoruz
            return None
            
        return {
            'ticker': ticker,
            'price': last_price,
            'ha_trend_age': trend_age,
            'rsi_1h': rsi_1h,
            'macd_hist': macd_1h
        }
        
    except Exception as e:
        logger.error(f"Hata ({ticker}): {e}")
        return None

def main():
    logger.info("Hibrit Hisse Sinyal Motoru Taramaya Başlıyor...")
    approved_stocks = []
    
    for tk in BIST_STOCKS:
        logger.info(f"Taranıyor: {tk}")
        result = analyze_stock(tk)
        if result:
            approved_stocks.append(result)
            logger.info(f"✅ ONAY: {tk} (Trend Age: {result['ha_trend_age']}, RSI: {result['rsi_1h']:.1f})")
            
    # Sinyal Üretildi, Raporla
    if not approved_stocks:
        msg = "🔍 <b>Hibrit Hisse Tarayıcı:</b>\n\nŞu an için Kusursuz (1D Ana Trend + 1H Saatlik Momentum) filtresinden geçen uygun pozisyon bulunamadı.\n\nFiltre Kriteri: Günlükte Taze Trend (1-3 Gün) + Saatlik Momentum."
    else:
        msg = f"🚀 <b>Hibrit Hisse Taraması (Kusursuz Fırsatlar)</b>\nAna Trend: 1D Heikin Ashi | Fırsat Kesişimi: 1H RSI+MACD\n\n"
        for idx, s in enumerate(approved_stocks, 1):
            msg += f"<b>{idx}. {s['ticker']}</b> ⭐️\n"
            msg += f"└ Fiyat: {float(s['price']):.2f} ₺\n"
            msg += f"└ Trend Yaşı: {s['ha_trend_age']} Gündür Yeşil (Taze Trend)\n"
            msg += f"└ Sensörler (1H): RSI: %{s['rsi_1h']:.1f} | MACD Momentum: Onaylı 🟢\n\n"
            
        msg += f"<i>Not: Sinyaller 'Yükseliş trendine en dipte tepki verdikten hemen sonra' yakalanmıştır.</i>"
        
    logger.info("Telegram'a Gönderiliyor...")
    
    # Telegrama Gönderim
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    requests.post(url, json={
        "chat_id": CHAT_ID,
        "text": msg,
        "parse_mode": "HTML"
    })
    logger.info("İşlem Tamam.")

if __name__ == "__main__":
    main()
