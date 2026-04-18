#!/bin/bash

# ==========================================
# HEIKIN ASHI FON SEÇİCİ ÇALIŞTIRMA BETİĞİ
# ==========================================

# Bot Ayarları
export HEIKIN_ASHI_BOT_TOKEN="8646677775:AAH8a8HDtN7zck6cumNdRILCf3lE6Roei20"
export HEIKIN_ASHI_CHAT_ID="-5133329939" # Aktif Chat ID

# Dizin Ayarları
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=========================================="
echo " Heikin Ashi Fon Motoru Başlatılıyor..."
echo "=========================================="
echo "Tarih: $(date)"

# Reset status file
echo "⏳ Motor başlatılıyor..." > temp_heikin_status.txt

# 1. Bekleyen makro sinyalleri güncelle (Canlı Heikin Ashi analizini çalıştırıp macro_state.json'a kaydet)
echo "Makro indikatörleri hesapla ve durum dosyasını güncelle"
echo "⏳ [%0] Tarama başlatılıyor..." > temp_heikin_status.txt

symbols=("XU100.IS" "XBANK.IS" "XBLSM.IS" "XGMYO.IS" "GC=F" "SI=F" "BZ=F" "CL=F" "DBA" "DBC" "XU030.IS" "TUPRS.IS" "PETKM.IS")
total_sym=${#symbols[@]}
current=0

for symbol in "${symbols[@]}"; do
    current=$((current+1))
    pct=$(( current * 25 / total_sym ))
    echo "⏳ [%$pct] Makro Ağ: $symbol taranıyor..." > temp_heikin_status.txt
    python3 "$SCRIPT_DIR/scripts/heikin_ashi_fon.py" --symbol "$symbol" --save
done

# 2. Seçici Motoru Çalıştır ve Telegram'a Gönder
echo "Fon seçimi başlatılıyor..."
python3 scripts/tefas_fon_secici.py --force >> heikin_ashi.log 2>&1

echo "=========================================="
echo " İşlem Tamamlandı. Çıktılar heikin_ashi.log dosyasında."
echo "=========================================="
