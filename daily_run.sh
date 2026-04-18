#!/bin/bash

# Configuration
# Set your tokens here or in your .bash_profile / .zshrc
export TELEGRAM_BOT_TOKEN="8245584928:AAHqnVZ0xqOqgiZcIJz5M2Sx_v-8Rcya6XE"
export TELEGRAM_CHAT_ID="953899902"

# Path to python executable (adjust if using virtualenv)
PYTHON_EXEC="python3"

# Directory where the scripts are located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Go to script directory
cd "$SCRIPT_DIR"

# Run the python script
$PYTHON_EXEC telegram_bot.py >> telegram_bot.log 2>&1
