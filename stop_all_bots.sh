#!/bin/bash

# ==========================================
# BOT DURDURMA BETİĞİ
# ==========================================

echo "Çalışan bot süreçleri durduruluyor..."

# telegram_bot.py'yi bul ve öldür
if pgrep -f "telegram_bot.py" > /dev/null; then
    pkill -f "telegram_bot.py"
    echo "✓ AliFonAnalizBot durduruldu."
else
    echo "- AliFonAnalizBot çalışmıyor."
fi

# heikin_ashi_listener.py'yi bul ve öldür
if pgrep -f "heikin_ashi_listener.py" > /dev/null; then
    pkill -f "heikin_ashi_listener.py"
    echo "✓ AliHeikinAshiBot durduruldu."
else
    echo "- AliHeikinAshiBot çalışmıyor."
fi

echo "Tüm bot hizmetleri kapatıldı."
