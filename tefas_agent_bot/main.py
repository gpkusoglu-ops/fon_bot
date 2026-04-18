import asyncio
import sys
import logging
from tefas_agent_bot.core.logger import setup_logger
from tefas_agent_bot.agents.the_commander.bot_ui import TheCommander
from tefas_agent_bot.agents.the_sentry.crawler import TheSentry

logger = setup_logger("Main-Orchestrator")

async def main():
    logger.info("TEFAS Autonomous Agent Ecosystem Booting Up...")
    
    # Instantiate agents
    try:
        sentry = TheSentry()
        commander = TheCommander()
        logger.info("All Agents successfully instantiated.")
    except Exception as e:
        logger.error(f"Critical failure during Agent instantiation: {e}")
        sys.exit(1)
        
    # Test Data Ingestion
    logger.info("Running proactive data fetch cycle...")
    # NOTE: Uncomment to start fetching data synchronously on boot. (May take time depending on tefas-crawler)
    # sentry.fetch_recent_data(start_days_ago=7)
    
    # Hand off control to the Commander (Telegram Bot)
    await commander.start_polling()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Ecosystem Shutdown received. Sleeping agents...")
