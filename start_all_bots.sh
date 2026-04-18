#!/bin/bash

# ==========================================
# YATIRIM KOÇU BOTS ORKESTRASYON BETİĞİ
# ==========================================
# Bu betik, çakışmaları önlemek için tüm aktif botları
# güvenli bir şekilde arka planda (detached) başlatır.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "Çalışan eski bot süreçleri temizleniyor..."
pkill -f "telegram_bot.py"
pkill -f "bot_heikin.py"
pkill -f "heikin_ashi_listener.py"
pkill -f "tekli_fon_bot.py"
pkill -f "etf_telegram_bot.py"
sleep 2

echo "1. AliFonAnalizBot (Ana Yöneticisi) başlatılıyor..."
nohup python3 telegram_bot.py > telegram_bot.out 2>&1 &
BOT1_PID=$!
echo "✓ AliFonAnalizBot arka planda çalışıyor (PID: $BOT1_PID, Log: telegram_bot.out)"

echo "2. AliHeikinAshiBot (Buton Dinleyici) başlatılıyor..."
nohup python3 bot_heikin.py > bot_heikin.out 2>&1 &
BOT2_PID=$!
echo "✓ AliHeikinAshiBot arka planda çalışıyor (PID: $BOT2_PID, Log: bot_heikin.out)"

echo "3. AliTekliFonBot (Hızlı Fon Sorgulama) başlatılıyor..."
nohup python3 tekli_fon_bot.py > tekli_fon_bot.out 2>&1 &
BOT3_PID=$!
echo "✓ AliTekliFonBot arka planda çalışıyor (PID: $BOT3_PID, Log: tekli_fon_bot.out)"

echo "4. ABD ETF Tarama Botu başlatılıyor..."
nohup python3 etf_telegram_bot.py > etf_bot.log 2>&1 &
BOT4_PID=$!
echo "✓ ABD ETF Tarama Botu arka planda çalışıyor (PID: $BOT4_PID, Log: etf_bot.log)"

echo ""
echo "=========================================="
echo "🚀 TÜM BOTLAR BAŞARIYLA BAŞLATILDI!"
echo "Telegram üzerinden üç botu da aynı anda kullanabilirsiniz."
echo "=========================================="
