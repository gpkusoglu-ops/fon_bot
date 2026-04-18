import numpy as np
import pandas as pd
from scipy.optimize import minimize
from tefas_agent_bot.core.config import TRADING_DAYS_PER_YEAR, RISK_FREE_RATE
from tefas_agent_bot.core.logger import setup_logger

logger = setup_logger("TheAnalyst")

class QuantEngine:
    """
    The Analyst Agent V2 (Antigravity).
    Responsible for statistical computation, Mean-Variance Optimization (MVO), 
    and generating the Efficient Frontier for asset allocation alongside Morningstar/Fundfy criteria.
    """
    
    @staticmethod
    def calculate_sharpe_ratio(returns: pd.Series) -> float:
        """Calculates the annualized Sharpe Ratio for a given series of daily returns."""
        if returns.empty or returns.std() == 0:
            return 0.0
        
        daily_mean = returns.mean()
        daily_volatility = returns.std()
        
        # S = (u - Rf) / sigma
        daily_sharpe = (daily_mean - (RISK_FREE_RATE / TRADING_DAYS_PER_YEAR)) / daily_volatility
        annualized_sharpe = daily_sharpe * np.sqrt(TRADING_DAYS_PER_YEAR)
        
        return annualized_sharpe

    @staticmethod
    def cmd_score_risk(volatility: float) -> int:
        """
        Translates raw volatility into the standardized 1-7 Morningstar/TEFAS Risk Scale.
        (Simplified heuristic version)
        """
        vol_pct = volatility * 100
        if vol_pct < 2.0: return 1
        elif vol_pct < 5.0: return 2
        elif vol_pct < 10.0: return 3
        elif vol_pct < 15.0: return 4
        elif vol_pct < 25.0: return 5
        elif vol_pct < 35.0: return 6
        else: return 7

    @staticmethod
    def check_tolerance_stop_loss(prices: pd.Series, tolerance_pct: float = 0.10) -> bool:
        """
        Psychological Stop-Loss mechanism.
        Returns True if the fund has drawn down more than the tolerance_pct from its recent peak.
        """
        if prices.empty: return False
        peak = prices.max()
        current = prices.iloc[-1]
        drawdown = (peak - current) / peak
        return drawdown >= tolerance_pct

    @staticmethod
    def calculate_tracking_error(fund_returns: pd.Series, benchmark_returns: pd.Series) -> float:
        """
        Measures the standard deviation of excess returns compared to a benchmark.
        Low TE = Hugging benchmark. High TE = Active management/deviation.
        """
        if fund_returns.empty or benchmark_returns.empty: return 0.0
        # Align indices
        combined = pd.concat([fund_returns, benchmark_returns], axis=1, join='inner').dropna()
        excess_returns = combined.iloc[:, 0] - combined.iloc[:, 1]
        tracking_error = excess_returns.std() * np.sqrt(TRADING_DAYS_PER_YEAR)
        return tracking_error * 100 # return as percentage

    @staticmethod
    def cmd_score_aum(current_aum: float, category_avg_aum: float) -> str:
        """Flags funds that might be too heavy (bulky) to execute fast strategies."""
        if current_aum > (category_avg_aum * 3):
            return "Hantal (Likidite Riski/Esneklik Kaybı)"
        elif current_aum < (category_avg_aum * 0.1):
            return "Mikro (Kapanma/Tasfiye Riski)"
        return "Optimum Büyüklük"

    @staticmethod
    def optimize_portfolio_mvo(returns_df: pd.DataFrame, target_return: float = None):
        """
        Mean-Variance Optimization via SciPy.
        Attempts to maximize the Sharpe ratio by adjusting portfolio weights.
        Returns are expected as a pandas DataFrame where columns are fund tickers.
        """
        logger.info("Analyst: Initiating Mean-Variance Optimization (MVO)...")
        num_assets = len(returns_df.columns)
        
        if num_assets == 0:
            return []
            
        mean_returns = returns_df.mean() * TRADING_DAYS_PER_YEAR
        cov_matrix = returns_df.cov() * TRADING_DAYS_PER_YEAR
        
        def max_return_objective(weights):
            p_ret = np.sum(mean_returns * weights)
            p_vol = np.sqrt(np.dot(weights.T, np.dot(cov_matrix, weights)))
            # Maximize return, heavily ignoring risk (lambda=0.1 very aggressive)
            return -(p_ret - 0.5 * 0.1 * p_vol**2)
            
        # Constraints: sum of weights = 1 (fully invested)
        constraints = ({'type': 'eq', 'fun': lambda x: np.sum(x) - 1})
        
        # User requested MAXIMUM RETURN (Maksimum Getiri). 
        # We completely block FPG (Mutlak Getiri / Para Piyasası) to force 100% Alpha allocation.
        bounds = []
        for ticker in returns_df.columns:
            if ticker == "FPG":
                bounds.append((0.0, 0.0)) # 0% Cash
            else:
                bounds.append((0.0, 1.0)) # 100% allowed for high-yield
                
        # Initial guess: equal distribution
        initial_guess = num_assets * [1. / num_assets]
        
        result = minimize(
            max_return_objective, 
            initial_guess, 
            method='SLSQP', 
            bounds=tuple(bounds), 
            constraints=constraints
        )
        
        if result.success:
            logger.info("Analyst: MVO Converged successfully with MAX RETURN objective.")
            # Map weights back to ticker names
            allocation = {ticker: round(weight, 4) for ticker, weight in zip(returns_df.columns, result.x) if weight > 0.001}
            return allocation
        else:
            logger.error("Analyst: MVO convergence failed.")
            return {}

# Simple test stub
if __name__ == "__main__":
    # Simulate some dummy returns for testing
    np.random.seed(42)
    dates = pd.date_range('2025-01-01', periods=100)
    data = np.random.normal(0.001, 0.02, (100, 3))
    df = pd.DataFrame(data, index=dates, columns=['YHZ', 'TLY', 'FPG'])
    
    engine = QuantEngine()
    sharpe = engine.calculate_sharpe_ratio(df['TLY'])
    print(f"Sample TLY Sharpe: {sharpe}")
    allocation = engine.optimize_portfolio_mvo(df)
    print(f"Sample Optimal Allocation: {allocation}")
