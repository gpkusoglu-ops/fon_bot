#!/bin/bash

echo "Killing any existing bot processes globally..."
pkill -9 -f "telegram_llm_bot.py"
pkill -9 -f "telegram_bot.py"
pkill -9 -f "bot_llm.py"
pkill -9 -f "bot_heikin.py"
pkill -9 -f "bot_tefas.py"
pkill -9 -f "macro_webhook_bot.py"
pkill -9 -f "tekli_fon_bot.py"

sleep 3

echo "Starting autonomous bot array..."

# Start LLM Bot (Listens to /llm)
nohup python3 bot_llm.py > logs/bot_llm.log 2>&1 &
echo "Started LLM Bot"

# Start Heikin Ashi Bot (Listens to /heikin)
nohup python3 bot_heikin.py > logs/bot_heikin.log 2>&1 &
echo "Started Heikin Ashi Bot"

# Start Tefas/Fintables/Tekli Bot (Listens to /tefas, /fintables, and 3-letter codes)
nohup python3 bot_tefas.py > logs/bot_tefas.log 2>&1 &
echo "Started Tefas/Fintables/Tekli Bot"

# Start Main Legacy Bot (AliFonAnalizBot)
nohup python3 telegram_bot.py > logs/telegram_bot.log 2>&1 &
echo "Started Main Telegram Bot"

echo "All autonomous bots are now running in the background."
