"""
Main runner — schedules the trading bot to run on market days.

Schedule:
  09:35 ET  → Scan watchlist, place BUY orders on signals
  Every 5m  → Check stop-loss / take-profit on open positions
  15:45 ET  → Close all open positions before market close
"""

import logging
import time
from datetime import datetime

import pytz
from apscheduler.schedulers.blocking import BlockingScheduler

import config
import trader
from strategy import Signal, scan_watchlist

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

ET = pytz.timezone("America/New_York")


def is_market_day() -> bool:
    """Simple check — skip weekends. Alpaca will reject orders on holidays."""
    now = datetime.now(ET)
    return now.weekday() < 5  # Mon–Fri


def run_morning_scan():
    if not is_market_day():
        log.info("Not a market day, skipping morning scan.")
        return

    log.info("=== Morning scan started ===")
    signals = scan_watchlist()

    buys = [s for s in signals if s.signal == Signal.BUY]
    sells = [s for s in signals if s.signal == Signal.SELL]

    log.info(f"Signals: {len(buys)} BUY, {len(sells)} SELL, "
             f"{len(signals) - len(buys) - len(sells)} HOLD")

    # Execute sells first to free up capital
    open_syms = trader.get_open_position_symbols()
    for sig in sells:
        if sig.symbol in open_syms:
            result = trader.place_sell(sig.symbol, reason=sig.reason)
            log.info(f"SELL {sig.symbol}: {result}")

    # Then execute buys
    for sig in buys:
        result = trader.place_buy(sig)
        log.info(f"BUY  {sig.symbol}: {result}")

    log.info("=== Morning scan complete ===")


def run_intraday_check():
    if not is_market_day():
        return
    log.info("Intraday stop/profit check...")
    actions = trader.check_and_enforce_stops()
    for a in actions:
        log.info(f"  Auto-close: {a}")


def run_end_of_day():
    if not is_market_day():
        return
    log.info("=== End-of-day: closing all positions ===")
    results = trader.close_all_positions(reason="End of day")
    for r in results:
        log.info(f"  Closed: {r}")

    acct = trader.get_account()
    log.info(
        f"Day summary | Equity: ${acct['equity']:,.2f} | "
        f"P&L: ${acct['pnl_today']:+,.2f} ({acct['pnl_today_pct']:+.2f}%)"
    )


def main():
    log.info(f"Starting auto-trader | Mode: {'PAPER' if config.PAPER else 'LIVE'}")
    log.info(f"Watchlist: {config.WATCHLIST}")
    log.info(f"Position size: {config.POSITION_SIZE_PCT*100:.0f}% | "
             f"TP: {config.TAKE_PROFIT_PCT*100:.1f}% | "
             f"SL: {config.STOP_LOSS_PCT*100:.1f}%")

    scheduler = BlockingScheduler(timezone=ET)

    # Morning scan at 9:35 AM ET
    scheduler.add_job(run_morning_scan, "cron",
                      hour=config.MARKET_OPEN_HOUR,
                      minute=config.MARKET_OPEN_MIN,
                      id="morning_scan")

    # Intraday stop/profit check every 5 minutes
    scheduler.add_job(run_intraday_check, "interval",
                      minutes=5,
                      id="intraday_check")

    # End-of-day close at 3:45 PM ET
    scheduler.add_job(run_end_of_day, "cron",
                      hour=config.MARKET_CLOSE_HOUR,
                      minute=config.MARKET_CLOSE_MIN,
                      id="end_of_day")

    log.info("Scheduler started. Press Ctrl+C to stop.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("Trader stopped.")


if __name__ == "__main__":
    main()
