import pandas as pd
from pydantic import BaseModel, root_validator
from typing import List, Dict, Optional
from datetime import datetime
from tefas_agent_bot.core.config import TAX_RATE_GENERAL, TAX_RATE_STOCK_HEAVY
from tefas_agent_bot.core.logger import setup_logger

logger = setup_logger("TheAccountant")

class TransactionLog(BaseModel):
    date: datetime
    code: str
    amount: float
    price_nav: float
    is_stock_heavy: bool = False
    
    @property
    def total_cost(self):
        return self.amount * self.price_nav

import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "portfolio.db")

class PortfolioTracker:
    """
    The Accountant Agent (Phase 10 - Live DB).
    Manages user wallets, calculates FIFO cost basis natively via SQLite data, 
    and handles Stopaj taxes.
    """
    def __init__(self):
        self.transactions: List[TransactionLog] = []
        self._init_db()
        self.load_transactions()
        
    def _init_db(self):
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT,
                    code TEXT,
                    amount REAL,
                    price_nav REAL,
                    is_stock_heavy INTEGER
                )
            ''')
            conn.commit()

    def load_transactions(self):
        self.transactions.clear()
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT date, code, amount, price_nav, is_stock_heavy FROM transactions ORDER BY date ASC")
            rows = cursor.fetchall()
            for row in rows:
                self.transactions.append(TransactionLog(
                    date=datetime.strptime(row[0], "%Y-%m-%d"),
                    code=row[1],
                    amount=row[2],
                    price_nav=row[3],
                    is_stock_heavy=bool(row[4])
                ))
        logger.info(f"Accountant: Loaded {len(self.transactions)} transactions from DB.")

    def add_buy_transaction(self, date_str: str, code: str, amount: float, price_nav: float, is_stock_heavy: bool = False):
        try:
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO transactions (date, code, amount, price_nav, is_stock_heavy) VALUES (?, ?, ?, ?, ?)",
                    (date_str, code.upper(), amount, price_nav, int(is_stock_heavy))
                )
                conn.commit()
            logger.info(f"Accountant: Saved BUY to DB for {code} | {amount} shares @ {price_nav}")
            self.load_transactions() # refresh state
        except Exception as e:
            logger.error(f"Accountant Error processing transaction {code}: {str(e)}")

    def add_sell_transaction(self, date_str: str, code: str, amount: float):
        """Simplistic sell format, inserts negative amount."""
        try:
            # Look up current nav/cost roughly or just record negative amount
            # For strict FIFO, sell just reduces share count, price_nav on sell corresponds to sales price (not cost)
            # which we could store, but for calculating current *cost basis* of REMAINING shares, 
            # negative amounts impact the FIFO queue.
            with sqlite3.connect(DB_PATH) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO transactions (date, code, amount, price_nav, is_stock_heavy) VALUES (?, ?, ?, ?, ?)",
                    (date_str, code.upper(), -amount, 0.0, 0)
                )
            self.load_transactions()
            logger.info(f"Accountant: Saved SELL to DB for {code} | {-amount} shares")
        except Exception as e:
            logger.error(f"Accountant Error processing sell transaction {code}: {str(e)}")

    def get_fifo_cost_basis(self, code: str) -> Dict[str, float]:
        """Calculates Average Cost Basis based on FIFO (First-In, First-Out) logic for active positions."""
        fund_tx = [t for t in self.transactions if t.code == code]
        if not fund_tx:
            return {"shares": 0.0, "avg_cost": 0.0, "total_cost": 0.0, "is_stock_heavy": False}
            
        remaining_shares = 0.0
        total_fifo_cost = 0.0
        
        # Proper FIFO calculation
        buy_queue = []
        for t in fund_tx:
            if t.amount > 0:
                buy_queue.append({'amount': t.amount, 'price': t.price_nav, 'is_stock_heavy': t.is_stock_heavy})
            else:
                sell_amount = abs(t.amount)
                while sell_amount > 0 and buy_queue:
                    if buy_queue[0]['amount'] <= sell_amount:
                        sell_amount -= buy_queue[0]['amount']
                        buy_queue.pop(0)
                    else:
                        buy_queue[0]['amount'] -= sell_amount
                        sell_amount = 0
                        
        remaining_shares = sum(b['amount'] for b in buy_queue)
        total_fifo_cost = sum(b['amount'] * b['price'] for b in buy_queue)
        
        avg_cost = total_fifo_cost / remaining_shares if remaining_shares > 0 else 0.0
        last_stock_heavy = buy_queue[-1]['is_stock_heavy'] if buy_queue else False
        
        return {
            "shares": remaining_shares,
            "avg_cost": avg_cost,
            "total_cost": total_fifo_cost,
            "is_stock_heavy": last_stock_heavy
        }

    def simulate_net_yield_after_tax(self, code: str, current_nav: float) -> dict:
        """
        Calculates absolute profit, percentage profit, and net profit after applying
        the appropriate Stopaj (withholding tax) regulations.
        """
        basis = self.get_fifo_cost_basis(code)
        shares = basis["shares"]
        
        if shares <= 0:
            return {"status": "No Active Position"}
            
        current_value = shares * current_nav
        gross_profit = current_value - basis["total_cost"]
        profit_margin = gross_profit / basis["total_cost"] if basis["total_cost"] > 0 else 0
        
        # Determine Tax applicability
        tax_rate = TAX_RATE_STOCK_HEAVY if basis["is_stock_heavy"] else TAX_RATE_GENERAL
        tax_deduction = 0.0
        
        # Tax is only deducted on PROFIT
        if gross_profit > 0:
            tax_deduction = gross_profit * tax_rate
            
        net_profit = gross_profit - tax_deduction
        net_value = basis["total_cost"] + net_profit
        
        return {
            "code": code,
            "shares": shares,
            "avg_cost": basis["avg_cost"],
            "current_nav": current_nav,
            "gross_profit": gross_profit,
            "profit_val_pct": profit_margin * 100,
            "tax_deducted": tax_deduction,
            "net_profit": net_profit,
            "net_total_value": net_value
        }

# Singleton instantiation
user_wallet = PortfolioTracker()
