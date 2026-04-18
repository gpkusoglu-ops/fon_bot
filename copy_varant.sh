#!/bin/bash
cd /Users/alimacpc/fon
mkdir -p bist_varant_bot_copy/scripts
cp Varant_Bot_Strategy.pine bist_varant_bot_copy/ 2>/dev/null || true
cp update_varant_core.py bist_varant_bot_copy/ 2>/dev/null || true
cp varant_bot.log bist_varant_bot_copy/ 2>/dev/null || true
cp varant.log bist_varant_bot_copy/ 2>/dev/null || true
cp varant_state.json bist_varant_bot_copy/ 2>/dev/null || true
cp rebuild_varant_bot_bottom.py bist_varant_bot_copy/ 2>/dev/null || true
cp Varant_Bot_Indicator.pine bist_varant_bot_copy/ 2>/dev/null || true
cp test_yf_warrant.py bist_varant_bot_copy/ 2>/dev/null || true
cp test_isvarant_playwright.py bist_varant_bot_copy/ 2>/dev/null || true
cp varant_bot_run.log bist_varant_bot_copy/ 2>/dev/null || true
cp cron_varant.log bist_varant_bot_copy/ 2>/dev/null || true
cp scripts/varant_bot.log bist_varant_bot_copy/scripts/ 2>/dev/null || true
cp scripts/test_isvarant_search.py bist_varant_bot_copy/scripts/ 2>/dev/null || true
cp scripts/test_isvarant_csv.py bist_varant_bot_copy/scripts/ 2>/dev/null || true
cp scripts/varant_scraper.py bist_varant_bot_copy/scripts/ 2>/dev/null || true
cp scripts/varant_strategy.pine bist_varant_bot_copy/scripts/ 2>/dev/null || true
cp scripts/varant_strategy_v2.pine bist_varant_bot_copy/scripts/ 2>/dev/null || true
cp scripts/varant_bot.py bist_varant_bot_copy/scripts/ 2>/dev/null || true
cp scripts/test_isvarant_fast.py bist_varant_bot_copy/scripts/ 2>/dev/null || true
cp requirements.txt bist_varant_bot_copy/ 2>/dev/null || true
cp README* bist_varant_bot_copy/ 2>/dev/null || true
zip -q -r bist_varant_bot_copy.zip bist_varant_bot_copy/
echo "DONE"
