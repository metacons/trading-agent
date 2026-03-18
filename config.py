import os
from dotenv import load_dotenv

load_dotenv()

# Alpaca credentials
API_KEY = os.getenv("ALPACA_API_KEY", "")
SECRET_KEY = os.getenv("ALPACA_SECRET_KEY", "")
PAPER = os.getenv("PAPER_TRADING", "true").lower() == "true"

# Strategy parameters
WATCHLIST = [t.strip() for t in os.getenv("WATCHLIST", "AAPL,MSFT,NVDA,TSLA,AMZN").split(",")]
POSITION_SIZE_PCT = float(os.getenv("POSITION_SIZE_PCT", "0.10"))
TAKE_PROFIT_PCT = float(os.getenv("TAKE_PROFIT_PCT", "0.015"))
STOP_LOSS_PCT = float(os.getenv("STOP_LOSS_PCT", "0.01"))
MAX_POSITIONS = int(os.getenv("MAX_POSITIONS", "5"))

# EMA periods
EMA_FAST = 9
EMA_SLOW = 21

# RSI settings
RSI_PERIOD = 14
RSI_BUY_MAX = 65    # Don't buy if RSI is overbought
RSI_BUY_MIN = 35    # Don't buy if RSI is oversold (no momentum yet)

# Bars to fetch for indicator calculation
LOOKBACK_BARS = 60

# Market hours (ET)
MARKET_OPEN_HOUR = 9
MARKET_OPEN_MIN = 35   # slight delay after open
MARKET_CLOSE_HOUR = 15
MARKET_CLOSE_MIN = 45  # close positions before 4pm

BASE_URL = "https://paper-api.alpaca.markets" if PAPER else "https://api.alpaca.markets"
