from tefas import Crawler
from tefas_agent_bot.database.redis_client import redis_cache
from tefas_agent_bot.core.config import TTL_REPORTS_SECONDS
from tefas_agent_bot.core.logger import setup_logger
from datetime import datetime, timedelta

logger = setup_logger("TheSentry")

class TheSentry:
    """
    The Data Ingestion Agent.
    Responsible for establishing a connection to TEFAS via tefas-crawler,
    pulling raw historical data, and pushing it to the Redis cache (Extract & Load).
    """
    def __init__(self):
        self.crawler = Crawler()
        
    def fetch_recent_data(self, start_days_ago: int = 30, names: list = None):
        """Fetches end-of-day TEFAS data for the past X days for specific funds (or all if None)."""
        fund_label = f"{len(names)} specific funds" if names else "ALL TEFAS funds"
        logger.info(f"Sentry activated. Commencing Extraction of {fund_label} over the last {start_days_ago} days.")
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=start_days_ago)
        
        start_str = start_date.strftime("%Y-%m-%d")
        end_str = end_date.strftime("%Y-%m-%d")
        
        # Build cache key based on requested names
        names_str = "ALL" if not names else "_".join(sorted(names))
        cache_key = f"tefas_raw:{start_str}:{end_str}:{names_str}"
        
        cached_data = redis_cache.get_json(cache_key)
        
        if cached_data:
            logger.info("Sentry: Data successfully retrieved from Redis Cache (Low Latency Hit).")
            return cached_data
            
        # Extract
        logger.info(f"Sentry: Cache Miss. Initiating HTTP requests to TEFAS endpoint for {fund_label}...")
        try:
            target_name = names if names else ""
            raw_data = self.crawler.fetch(start=start_str, end=end_str, name=target_name, columns=["code", "date", "price", "title", "number_of_shares", "number_of_investors"])
            
            # Serialize the pandas dataframe to dictionaries
            records = raw_data.to_dict(orient="records")
            
            # Format dates (Pandas timestamp to iso strings)
            for record in records:
                if 'date' in record:
                    record['date'] = record['date'].isoformat()
            
            # Load into Redis
            redis_cache.set_json(cache_key, {"records": records}, ttl=TTL_REPORTS_SECONDS)
            logger.info(f"Sentry: Successfully Loaded {len(records)} records into Redis.")
            return {"records": records}
            
        except Exception as e:
            logger.error(f"Sentry Extraction Failed: {str(e)}")
            return None

if __name__ == "__main__":
    sentry = TheSentry()
    results = sentry.fetch_recent_data(start_days_ago=5)
    if results:
         print(f"Sample data loaded. Record count: {len(results.get('records', []))}")
