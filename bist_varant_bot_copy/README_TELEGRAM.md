# Telegram Bot & Portfolio Integration Walkthrough

## Summary
I have updated the system to send daily fund analysis reports to your Telegram. The bot is now "portfolio-aware" and provides personalized Buy/Sell/Hold recommendations.

## What's New?
-   **`telegram_bot.py`**: The main script. It runs `run_fintables.py` (your analysis engine) and then formats a message for Telegram.
-   **Portfolio Analysis**: It reads `mevcut_portfoy.json`.
    -   🔴 **SAT**: If you own a fund that is no longer in the top lists.
    -   🔵 **TUT**: If you own a fund that is still in the top lists.
    -   🟢 **AL**: If a new fund appears in the Final Selection list.
-   **`daily_run.sh`**: A helper script to run the bot easily.

## How to Use
1.  **Set Credentials**:
    Ensure `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` are set. You can export them in your terminal or add them to `daily_run.sh`.
2.  **Run Manually**:
    ```bash
    ./daily_run.sh
    ```
3.  **Schedule (Cron)**:
    To run every weekday at 18:30 (Market Close):
    ```bash
    30 18 * * 1-5 /Users/alimacpc/fon/daily_run.sh
    ```

## Example Message
```
📅 Fon Analiz Raporu - 2026-02-18 📅

💼 Kişisel Portföy Önerileri
🔴 SAT (Zayıflayanlar): XYZ
   (Bu fonlar artık momentum/final listelerinde değil)
🔵 TUT (Güçlü): PHE
🟢 AL (Fırsatlar): ABC
   (Final listesine giren yeni adaylar)

🚀 Momentum Adayları (Top 10)
...
✅ Final Seçim Listesi
...
```
