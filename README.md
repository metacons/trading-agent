# AutoTrader — Stock Trading Bot

Daily swing-trading bot using EMA crossover + RSI, built on Alpaca Markets.

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set up API keys
```bash
cp .env.example .env
# Edit .env and add your Alpaca API keys
```
Get free API keys at https://alpaca.markets → sign up → Paper Trading dashboard.

### 3. Run the dashboard
```bash
streamlit run dashboard.py
```

### 4. Run the trading bot
```bash
python main.py
```
Keep `main.py` running all day. It auto-schedules scans at 9:35 AM ET and closes all positions at 3:45 PM ET.

---

## Strategy

**EMA 9/21 Crossover + RSI Confirmation**

| Signal | Condition |
|--------|-----------|
| BUY    | EMA9 crosses above EMA21 AND RSI between 35–65 |
| SELL   | EMA9 crosses below EMA21 OR RSI > 75 |
| Auto-close | Take profit (+1.5%) or Stop loss (−1.0%) |
| End-of-day | All positions closed at 3:45 PM ET |

**Position sizing:** Each trade uses 10% of portfolio value (fractional shares).

---

## Switching to Live Trading

1. In `.env`, set `PAPER_TRADING=false`
2. Replace paper API keys with your live Alpaca keys
3. Restart the bot

> ⚠️ Only switch to live trading after validating the strategy in paper mode.

---

## Files

| File | Purpose |
|------|---------|
| `config.py` | Loads settings from `.env` |
| `data_fetcher.py` | Fetches bars and quotes from Alpaca |
| `strategy.py` | Computes EMA/RSI signals |
| `trader.py` | Places orders, manages positions |
| `main.py` | Scheduler — runs the bot |
| `dashboard.py` | Streamlit UI |
| `trade_log.json` | Auto-created trade history |
