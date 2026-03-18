"""
Strategy: EMA Crossover + RSI Confirmation
─────────────────────────────────────────
BUY  when: EMA9 crosses above EMA21  AND  RSI is between RSI_BUY_MIN and RSI_BUY_MAX
SELL when: EMA9 crosses below EMA21  OR   RSI > 75 (overbought)  OR  end-of-day close

Risk management applied in trader.py via stop-loss and take-profit orders.
"""

from dataclasses import dataclass
from enum import Enum

import pandas as pd
import pandas_ta as ta

import config
from data_fetcher import fetch_daily_bars


class Signal(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"


@dataclass
class SymbolSignal:
    symbol: str
    signal: Signal
    price: float
    ema_fast: float
    ema_slow: float
    rsi: float
    reason: str


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Add EMA and RSI columns to a bars dataframe."""
    df = df.copy()
    df["ema_fast"] = ta.ema(df["close"], length=config.EMA_FAST)
    df["ema_slow"] = ta.ema(df["close"], length=config.EMA_SLOW)
    df["rsi"] = ta.rsi(df["close"], length=config.RSI_PERIOD)
    return df


def evaluate_signal(symbol: str) -> SymbolSignal | None:
    """
    Fetch bars for a symbol and return a trading signal.
    Returns None if there is not enough data.
    """
    df = fetch_daily_bars(symbol, bars=config.LOOKBACK_BARS)
    if df.empty or len(df) < config.EMA_SLOW + 5:
        return None

    df = compute_indicators(df)
    df = df.dropna()
    if len(df) < 2:
        return None

    latest = df.iloc[-1]
    prev = df.iloc[-2]

    price = float(latest["close"])
    ema_fast = float(latest["ema_fast"])
    ema_slow = float(latest["ema_slow"])
    rsi = float(latest["rsi"])

    # ── BUY signal ──────────────────────────────────────────────────────────
    ema_crossed_up = (
        float(prev["ema_fast"]) <= float(prev["ema_slow"])
        and ema_fast > ema_slow
    )
    rsi_ok_buy = config.RSI_BUY_MIN <= rsi <= config.RSI_BUY_MAX

    if ema_crossed_up and rsi_ok_buy:
        return SymbolSignal(
            symbol=symbol,
            signal=Signal.BUY,
            price=price,
            ema_fast=ema_fast,
            ema_slow=ema_slow,
            rsi=rsi,
            reason=f"EMA{config.EMA_FAST} crossed above EMA{config.EMA_SLOW}, RSI={rsi:.1f}",
        )

    # ── SELL signal ─────────────────────────────────────────────────────────
    ema_crossed_down = (
        float(prev["ema_fast"]) >= float(prev["ema_slow"])
        and ema_fast < ema_slow
    )
    rsi_overbought = rsi > 75

    if ema_crossed_down:
        return SymbolSignal(
            symbol=symbol,
            signal=Signal.SELL,
            price=price,
            ema_fast=ema_fast,
            ema_slow=ema_slow,
            rsi=rsi,
            reason=f"EMA{config.EMA_FAST} crossed below EMA{config.EMA_SLOW}, RSI={rsi:.1f}",
        )

    if rsi_overbought:
        return SymbolSignal(
            symbol=symbol,
            signal=Signal.SELL,
            price=price,
            ema_fast=ema_fast,
            ema_slow=ema_slow,
            rsi=rsi,
            reason=f"RSI overbought at {rsi:.1f}",
        )

    return SymbolSignal(
        symbol=symbol,
        signal=Signal.HOLD,
        price=price,
        ema_fast=ema_fast,
        ema_slow=ema_slow,
        rsi=rsi,
        reason="No crossover signal",
    )


def scan_watchlist(watchlist: list[str] | None = None) -> list[SymbolSignal]:
    """Scan all symbols and return their signals."""
    symbols = watchlist or config.WATCHLIST
    results = []
    for sym in symbols:
        try:
            sig = evaluate_signal(sym)
            if sig:
                results.append(sig)
        except Exception as e:
            print(f"[strategy] Error scanning {sym}: {e}")
    return results
