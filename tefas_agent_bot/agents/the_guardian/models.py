from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import date

class RawFundData(BaseModel):
    """
    Pydantic validation layer protecting against Data Poisoning.
    Ensures that any incoming data from scraping matches the expected schema and logical boundaries.
    """
    code: str = Field(..., min_length=3, max_length=5, description="Fund Ticker Code (e.g. YHZ, TLY)")
    date: date = Field(..., description="Data record date")
    price: float = Field(..., gt=0, description="Unit price must be strictly positive")
    total_value: float = Field(..., ge=0, description="Total portfolio value cannot be negative")
    shares_outstanding: float = Field(..., ge=0, description="Number of shares in circulation")
    investors: int = Field(..., ge=0, description="Number of investors cannot be negative")

    # Example defensive safeguard against unrealistic single-day returns or extreme values
    @validator('price')
    def validate_price_anomaly(cls, v):
        if v > 1e6:
            raise ValueError(f"Anomalous price detected: {v}")
        return v

class FundPerformance(BaseModel):
    code: str
    daily_return: Optional[float] = None
    weekly_return: Optional[float] = None
    monthly_return: Optional[float] = None
    sharpe_ratio: Optional[float] = None
    volatility: Optional[float] = None
