#!/usr/bin/env bash
echo "1/3. Fintables ve Tefas Verileri Çekiliyor..."
python3 scripts/tefas_fon_secici.py

echo "2/3. Heikin Ashi Makro Trentleri Çekiliyor..."
./heikin_ashi_run.sh

echo "3/3. LLM Otonom Portföy Yöneticisi Başlatılıyor..."
python3 cuzdan_bot/portfolio_manager.py

