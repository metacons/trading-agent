from datetime import datetime, timedelta, timezone
import pandas as pd
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest, StockLatestQuoteRequest
from alpaca.data.timeframe import TimeFrame
import config


_data_client = None


def get_data_client() -> StockHistoricalDataClient:
    global _data_client
    if _data_client is None:
        _data_client = StockHistoricalDataClient(config.API_KEY, config.SECRET_KEY)
    return _data_client


def fetch_daily_bars(symbol: str, bars: int = config.LOOKBACK_BARS) -> pd.DataFrame:
    """Fetch recent daily OHLCV bars for a symbol."""
    client = get_data_client()
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=bars * 2)  # extra buffer for weekends/holidays

    req = StockBarsRequest(
        symbol_or_symbols=symbol,
        timeframe=TimeFrame.Day,
        start=start,
        end=end,
        limit=bars,
    )
    bars_df = client.get_stock_bars(req).df

    if bars_df.empty:
        return pd.DataFrame()

    # Flatten multi-index if needed
    if isinstance(bars_df.index, pd.MultiIndex):
        bars_df = bars_df.xs(symbol, level="symbol")

    bars_df = bars_df.sort_index()
    return bars_df.tail(bars)


def fetch_latest_price(symbol: str) -> float | None:
    """Fetch the latest ask price for a symbol."""
    try:
        client = get_data_client()
        req = StockLatestQuoteRequest(symbol_or_symbols=symbol)
        quote = client.get_stock_latest_quote(req)
        return float(quote[symbol].ask_price)
    except Exception:
        return None


def fetch_latest_prices(symbols: list[str]) -> dict[str, float]:
    """Fetch latest prices for multiple symbols at once."""
    try:
        client = get_data_client()
        req = StockLatestQuoteRequest(symbol_or_symbols=symbols)
        quotes = client.get_stock_latest_quote(req)
        return {sym: float(q.ask_price) for sym, q in quotes.items() if q.ask_price}
    except Exception:
        return {}
