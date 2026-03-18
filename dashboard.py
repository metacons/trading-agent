"""
Streamlit Dashboard — run with:  streamlit run dashboard.py
"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config
import trader
from strategy import Signal, scan_watchlist

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AutoTrader Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("AutoTrader")
    mode_label = "🟡 PAPER" if config.PAPER else "🔴 LIVE"
    st.markdown(f"**Mode:** {mode_label}")
    st.markdown("---")

    auto_refresh = st.toggle("Auto-refresh (30s)", value=False)
    if st.button("Refresh now"):
        st.cache_data.clear()
        st.rerun()

    st.markdown("---")
    st.markdown("**Manual Controls**")
    scan_btn = st.button("Scan Watchlist", use_container_width=True)
    close_all_btn = st.button("Close All Positions", use_container_width=True, type="secondary")

    st.markdown("---")
    st.markdown("**Settings**")
    st.write(f"Take Profit: `{config.TAKE_PROFIT_PCT*100:.1f}%`")
    st.write(f"Stop Loss:   `{config.STOP_LOSS_PCT*100:.1f}%`")
    st.write(f"Position Size: `{config.POSITION_SIZE_PCT*100:.0f}%`")
    st.write(f"Max Positions: `{config.MAX_POSITIONS}`")

# ── Data loaders (cached) ─────────────────────────────────────────────────────

@st.cache_data(ttl=30)
def load_account():
    try:
        return trader.get_account()
    except Exception as e:
        return {"error": str(e)}


@st.cache_data(ttl=30)
def load_positions():
    try:
        return trader.get_positions()
    except Exception as e:
        return []


@st.cache_data(ttl=60)
def load_orders():
    try:
        return trader.get_recent_orders(limit=100)
    except Exception as e:
        return []


def load_trade_log():
    return trader.load_trade_log()


# ── Manual action handling ────────────────────────────────────────────────────

if scan_btn:
    with st.spinner("Scanning watchlist..."):
        signals = scan_watchlist()
    buys = [s for s in signals if s.signal == Signal.BUY]
    sells_sig = [s for s in signals if s.signal == Signal.SELL]
    holds = [s for s in signals if s.signal == Signal.HOLD]
    st.toast(f"Scan complete: {len(buys)} BUY, {len(sells_sig)} SELL, {len(holds)} HOLD")

if close_all_btn:
    with st.spinner("Closing all positions..."):
        results = trader.close_all_positions(reason="Manual close from dashboard")
    st.toast(f"Closed {len(results)} positions")
    st.cache_data.clear()

# ── Load data ─────────────────────────────────────────────────────────────────
acct = load_account()
positions = load_positions()
orders = load_orders()
trade_log = load_trade_log()

if "error" in acct:
    st.error(f"Failed to connect to Alpaca: {acct['error']}")
    st.info("Make sure your `.env` file has valid API keys. Copy `.env.example` → `.env` and fill in your keys.")
    st.stop()

# ── Portfolio summary ─────────────────────────────────────────────────────────
st.markdown("## Portfolio Overview")

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("Portfolio Value", f"${acct['portfolio_value']:,.2f}")
with col2:
    st.metric("Cash", f"${acct['cash']:,.2f}")
with col3:
    pnl = acct["pnl_today"]
    pnl_pct = acct["pnl_today_pct"]
    st.metric("Today's P&L", f"${pnl:+,.2f}", delta=f"{pnl_pct:+.2f}%")
with col4:
    st.metric("Open Positions", len(positions))
with col5:
    st.metric("Buying Power", f"${acct['buying_power']:,.2f}")

st.markdown("---")

# ── Open Positions ────────────────────────────────────────────────────────────
st.markdown("## Open Positions")

if positions:
    pos_df = pd.DataFrame(positions)
    pos_df = pos_df.rename(columns={
        "symbol": "Symbol",
        "qty": "Shares",
        "avg_entry": "Avg Entry",
        "current_price": "Current Price",
        "market_value": "Market Value",
        "unrealized_pl": "Unrealized P&L",
        "unrealized_plpc": "P&L %",
        "side": "Side",
    })

    def color_pnl(val):
        color = "color: #00C853" if val >= 0 else "color: #D50000"
        return color

    styled = (
        pos_df.style
        .format({
            "Shares": "{:.4f}",
            "Avg Entry": "${:.2f}",
            "Current Price": "${:.2f}",
            "Market Value": "${:.2f}",
            "Unrealized P&L": "${:+.2f}",
            "P&L %": "{:+.2f}%",
        })
        .applymap(color_pnl, subset=["Unrealized P&L", "P&L %"])
    )
    st.dataframe(styled, use_container_width=True, hide_index=True)

    # Position P&L bar chart
    fig = px.bar(
        pos_df,
        x="Symbol",
        y="P&L %",
        color="P&L %",
        color_continuous_scale=["#D50000", "#B0BEC5", "#00C853"],
        color_continuous_midpoint=0,
        title="Position P&L %",
        text="P&L %",
    )
    fig.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
    fig.update_layout(showlegend=False, height=300)
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No open positions.")

st.markdown("---")

# ── Watchlist Scanner ─────────────────────────────────────────────────────────
st.markdown("## Watchlist Scanner")
st.caption("Click 'Scan Watchlist' in the sidebar to refresh signals.")

@st.cache_data(ttl=300)
def cached_scan():
    return scan_watchlist()

with st.spinner("Loading signals..."):
    signals = cached_scan()

if signals:
    sig_data = []
    for s in signals:
        sig_data.append({
            "Symbol": s.symbol,
            "Signal": s.signal.value,
            "Price": s.price,
            "EMA Fast": round(s.ema_fast, 2),
            "EMA Slow": round(s.ema_slow, 2),
            "RSI": round(s.rsi, 1),
            "Reason": s.reason,
        })
    sig_df = pd.DataFrame(sig_data)

    def highlight_signal(val):
        if val == "BUY":
            return "background-color: #1B5E20; color: white"
        elif val == "SELL":
            return "background-color: #B71C1C; color: white"
        return ""

    styled_sig = (
        sig_df.style
        .applymap(highlight_signal, subset=["Signal"])
        .format({"Price": "${:.2f}", "EMA Fast": "{:.2f}", "EMA Slow": "{:.2f}"})
    )
    st.dataframe(styled_sig, use_container_width=True, hide_index=True)
else:
    st.info("No signal data. Check API keys and watchlist.")

st.markdown("---")

# ── Trade History ─────────────────────────────────────────────────────────────
col_log, col_orders = st.columns(2)

with col_log:
    st.markdown("### Bot Trade Log")
    if trade_log:
        log_df = pd.DataFrame(trade_log)
        if "timestamp" in log_df.columns:
            log_df["timestamp"] = pd.to_datetime(log_df["timestamp"]).dt.strftime("%m/%d %H:%M")
        cols_to_show = [c for c in ["timestamp", "action", "symbol", "notional", "reason"] if c in log_df.columns]
        st.dataframe(log_df[cols_to_show].iloc[::-1], use_container_width=True, hide_index=True)
    else:
        st.info("No trades logged yet.")

with col_orders:
    st.markdown("### Alpaca Order History")
    if orders:
        ord_df = pd.DataFrame(orders)
        cols_to_show = [c for c in ["submitted_at", "side", "symbol", "notional", "filled_avg_price", "status"] if c in ord_df.columns]
        if "submitted_at" in ord_df.columns:
            ord_df["submitted_at"] = pd.to_datetime(ord_df["submitted_at"]).dt.strftime("%m/%d %H:%M")
        st.dataframe(ord_df[cols_to_show].iloc[::-1], use_container_width=True, hide_index=True)
    else:
        st.info("No orders found.")

# ── Equity curve from trade log ───────────────────────────────────────────────
if trade_log:
    st.markdown("---")
    st.markdown("## Cumulative P&L (from trade log)")
    # Simple cumulative notional spent — placeholder for real P&L tracking
    st.caption("Full equity curve requires live fill prices from Alpaca order history.")

# ── Auto-refresh ──────────────────────────────────────────────────────────────
if auto_refresh:
    time.sleep(30)
    st.cache_data.clear()
    st.rerun()
