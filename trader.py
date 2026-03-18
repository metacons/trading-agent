"""
Trader — executes buy/sell orders via Alpaca and manages positions.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce, OrderType
from alpaca.trading.requests import (
    MarketOrderRequest,
    GetOrdersRequest,
    ClosePositionRequest,
)

import config
from strategy import Signal, SymbolSignal

TRADE_LOG = Path("trade_log.json")

_trading_client = None


def get_trading_client() -> TradingClient:
    global _trading_client
    if _trading_client is None:
        _trading_client = TradingClient(
            config.API_KEY, config.SECRET_KEY, paper=config.PAPER
        )
    return _trading_client


# ── Portfolio helpers ────────────────────────────────────────────────────────

def get_account() -> dict:
    client = get_trading_client()
    acct = client.get_account()
    return {
        "equity": float(acct.equity),
        "cash": float(acct.cash),
        "buying_power": float(acct.buying_power),
        "portfolio_value": float(acct.portfolio_value),
        "pnl_today": float(acct.equity) - float(acct.last_equity),
        "pnl_today_pct": (
            (float(acct.equity) - float(acct.last_equity)) / float(acct.last_equity) * 100
            if float(acct.last_equity) > 0
            else 0.0
        ),
        "paper": config.PAPER,
        "mode": "Paper" if config.PAPER else "Live",
    }


def get_positions() -> list[dict]:
    client = get_trading_client()
    positions = client.get_all_positions()
    result = []
    for p in positions:
        result.append({
            "symbol": p.symbol,
            "qty": float(p.qty),
            "avg_entry": float(p.avg_entry_price),
            "current_price": float(p.current_price),
            "market_value": float(p.market_value),
            "unrealized_pl": float(p.unrealized_pl),
            "unrealized_plpc": float(p.unrealized_plpc) * 100,
            "side": p.side.value,
        })
    return result


def get_open_position_symbols() -> set[str]:
    return {p["symbol"] for p in get_positions()}


def get_recent_orders(limit: int = 50) -> list[dict]:
    client = get_trading_client()
    req = GetOrdersRequest(limit=limit, status="all")
    orders = client.get_orders(req)
    result = []
    for o in orders:
        result.append({
            "id": str(o.id),
            "symbol": o.symbol,
            "side": o.side.value,
            "qty": float(o.qty) if o.qty else None,
            "notional": float(o.notional) if o.notional else None,
            "filled_avg_price": float(o.filled_avg_price) if o.filled_avg_price else None,
            "status": o.status.value,
            "submitted_at": str(o.submitted_at),
            "filled_at": str(o.filled_at) if o.filled_at else None,
        })
    return result


# ── Order execution ──────────────────────────────────────────────────────────

def _notional_for_trade(account: dict) -> float:
    """Dollar amount to invest per trade based on position size %."""
    return round(account["portfolio_value"] * config.POSITION_SIZE_PCT, 2)


def place_buy(signal: SymbolSignal) -> dict | None:
    """Place a fractional market buy order."""
    client = get_trading_client()
    open_positions = get_open_position_symbols()

    if signal.symbol in open_positions:
        return {"skipped": True, "reason": "Already holding position"}

    if len(open_positions) >= config.MAX_POSITIONS:
        return {"skipped": True, "reason": f"Max positions ({config.MAX_POSITIONS}) reached"}

    acct = get_account()
    notional = _notional_for_trade(acct)
    if notional > acct["buying_power"]:
        return {"skipped": True, "reason": "Insufficient buying power"}

    req = MarketOrderRequest(
        symbol=signal.symbol,
        notional=notional,        # fractional dollar amount
        side=OrderSide.BUY,
        time_in_force=TimeInForce.DAY,
    )

    order = client.submit_order(req)
    result = {
        "action": "BUY",
        "symbol": signal.symbol,
        "notional": notional,
        "order_id": str(order.id),
        "status": order.status.value,
        "reason": signal.reason,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "take_profit_pct": config.TAKE_PROFIT_PCT,
        "stop_loss_pct": config.STOP_LOSS_PCT,
    }
    _log_trade(result)
    return result


def place_sell(symbol: str, reason: str = "Signal") -> dict | None:
    """Close an existing position."""
    client = get_trading_client()
    open_positions = get_open_position_symbols()

    if symbol not in open_positions:
        return {"skipped": True, "reason": "No open position to close"}

    response = client.close_position(symbol)
    result = {
        "action": "SELL",
        "symbol": symbol,
        "order_id": str(response.id),
        "status": response.status.value,
        "reason": reason,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    _log_trade(result)
    return result


def close_all_positions(reason: str = "End of day") -> list[dict]:
    """Close every open position (used at end-of-day)."""
    client = get_trading_client()
    positions = get_open_position_symbols()
    results = []
    for sym in positions:
        try:
            r = place_sell(sym, reason=reason)
            results.append(r)
        except Exception as e:
            results.append({"symbol": sym, "error": str(e)})
    return results


def check_and_enforce_stops() -> list[dict]:
    """
    Check all open positions and close any that have hit
    the take-profit or stop-loss thresholds.
    """
    positions = get_positions()
    actions = []
    for pos in positions:
        plpc = pos["unrealized_plpc"]  # already in percent
        if plpc >= config.TAKE_PROFIT_PCT * 100:
            r = place_sell(pos["symbol"], reason=f"Take profit hit ({plpc:.2f}%)")
            actions.append(r)
        elif plpc <= -config.STOP_LOSS_PCT * 100:
            r = place_sell(pos["symbol"], reason=f"Stop loss hit ({plpc:.2f}%)")
            actions.append(r)
    return actions


# ── Trade log ────────────────────────────────────────────────────────────────

def _log_trade(trade: dict):
    log = []
    if TRADE_LOG.exists():
        with open(TRADE_LOG) as f:
            log = json.load(f)
    log.append(trade)
    with open(TRADE_LOG, "w") as f:
        json.dump(log, f, indent=2)


def load_trade_log() -> list[dict]:
    if not TRADE_LOG.exists():
        return []
    with open(TRADE_LOG) as f:
        return json.load(f)
