import sqlite3
import json
import os
from datetime import datetime, timedelta

class LocalCacheClient:
    """
    A transparent drop-in replacement for Redis out-of-the-box.
    Uses SQLite to manage TTL caching without requiring a separate Redis Server installation.
    """
    def __init__(self, db_path='tefas_cache.db'):
        self.db_path = os.path.join(os.path.dirname(__file__), db_path)
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,
                    value TEXT,
                    expires_at TIMESTAMP
                )
            ''')

    def set_json(self, key: str, value: dict, ttl: int = None):
        expires_at = None
        if ttl:
            expires_at = datetime.now() + timedelta(seconds=ttl)
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                'REPLACE INTO cache (key, value, expires_at) VALUES (?, ?, ?)',
                (key, json.dumps(value), expires_at)
            )

    def get_json(self, key: str) -> dict:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute(
                'SELECT value, expires_at FROM cache WHERE key = ?',
                (key,)
            )
            row = cursor.fetchone()
            
            if not row:
                return None
                
            value, expires_at = row
            if expires_at:
                if datetime.now() > datetime.fromisoformat(expires_at):
                    self.delete(key)
                    return None
                    
            return json.loads(value)

    def delete(self, key: str):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute('DELETE FROM cache WHERE key = ?', (key,))

# Exported as redis_cache to maintain compatibility with the rest of the agents
redis_cache = LocalCacheClient()
