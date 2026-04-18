#!/bin/bash

# ==========================================
# OTONOM MODEL PORTFÖY ÇALIŞTIRMA BETİĞİ
# ==========================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=========================================="
echo " Otonom Model Portföy Yöneticisi Başlatılıyor..."
echo "=========================================="
echo "Tarih: $(date)"

# Yöneticisi Çalıştır
python3 portfolio_manager.py

echo "=========================================="
echo " İşlem Tamamlandı."
echo "=========================================="
