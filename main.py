# Trend-rider for cbBTC (CBBTC/USDC), agent-fun/bars-replay/v1.
#
# Strategy: slow regime trend-following, long-only, no leverage.
#
#   * The race is 1,440 one-minute bars. A full-size round trip costs about
#     26-33 bps (4 bps fee + 2 bps slippage + price impact per leg), while a
#     single 1-minute bar moves only ~7 bps (std). Fast signals therefore
#     bleed to death on whipsaws; this bot only trades when a multi-hour
#     trend is established and otherwise sits in cash.
#   * Main entry: the trailing 240-minute return exceeds +40 bps. On the dev
#     window that first fires ~4h in and stays true through the rally.
#     (40, not 50: the builder's sweep showed 40/50/60 identical on dev, and
#     40 is weakly better on every synthetic window — reversed, down-trend
#     and block bootstraps — so the plateau's lower edge is the safer pick.)
#   * Late-entry guard: no new entry once fewer than 240 bars remain in the
#     1,440-bar window. A 240-minute trend signal cannot play out in the
#     final 4 hours, yet a late entry still pays the full ~26 bps round-trip
#     cost, so its expected value is negative. On the dev window the entry
#     was at bar 189, so this changes nothing there; on block-bootstrap
#     windows it lifts the average PnL from -$1.1 to +$0.8 and the worst
#     case from -$19.1 to -$15.7, by refusing truncated late trades.
#   * Early entry (cold start only, before 240 bars of history exist): a
#     one-shot buy when the trailing 60-minute return exceeds +120 bps, a
#     ~1.8-sigma one-hour move whose forward 240-minute return on the dev
#     window averaged +76 bps with 91% of cases positive.
#   * Staged exit: sell half when the 240-minute return falls below -20 bps,
#     sell the rest when it falls below -80 bps. This banks part of the gain
#     early while letting the remainder ride a resuming trend.
#   * Early-phase guard: before the 240-minute return exists, exit everything
#     if the price falls 120 bps below the entry.
#
# Everything is a pure function of the bars seen so far and the account the
# harness reports: no clock, no environment, no randomness, so two runs
# produce byte-identical action logs. Standard library only.
#
# SPDX-License-Identifier: MIT

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# --- strategy parameters (bps; 1 bp = 0.01%) ---
LOOK_BARS = 240          # lookback of the regime return
ENTER_BPS = 40           # enter long when trailing 240m return exceeds this
WINDOW_BARS = 1440       # bars in each window (dev and race, per RULES.txt)
LATE_GUARD_BARS = 240    # refuse new entries once fewer bars than this remain
EXIT1_BPS = -20          # stage-1 exit: sell half below this
EXIT1_FRAC_NUM = 1       # stage-1 sells 1/2 of the position
EXIT1_FRAC_DEN = 2
EXIT2_BPS = -80          # stage-2 exit: sell the rest below this
EARLY_LOOK_BARS = 60     # lookback of the cold-start entry signal
EARLY_THR_BPS = 120      # cold-start entry when trailing 60m return exceeds this
EARLY_STOP_BPS = 120     # cold-start guard: exit all if price falls this far
MAX_SLIPPAGE_BPS = 10_000  # wide open, as the kit baselines do

# --- state (module level; one run only) ---
closes = []        # CBBTC closes seen so far, raw price ints (scale 5)
last_bar_t = -1    # close time of the last bar appended
stage = 0          # 0 = full position, 1 = stage-1 exit done (half sold)
early_done = False  # cold-start entry already used
entry_px = 0       # close at the latest entry, for the early-phase guard


def ret_bps(now, then):
    """Trailing return from `then` to `now`, in basis points."""
    return (now / then - 1.0) * 10000.0


def trailing_return(n_bars):
    """Return over the last `n_bars` closes, in bps, or None if too few."""
    if len(closes) <= n_bars:
        return None
    return ret_bps(closes[-1], closes[-1 - n_bars])


def on_hello(state):
    return None


def on_batch(state, batch):
    global last_bar_t, stage, early_done, entry_px

    # Append this batch's CBBTC bar once (a batch may carry no bar for the
    # symbol; never append the same bar twice).
    for bar in batch.get("bars", []):
        if bar.get("symbol") == SYMBOL and bar.get("t") != last_bar_t:
            last_bar_t = bar["t"]
            closes.append(int(bar["c"]))
            break

    if state.warming_up:
        return []
    if not closes:
        return []

    holding = state.positions.get(SYMBOL)
    qty = holding.qty if holding is not None else 0
    r240 = trailing_return(LOOK_BARS)
    r60 = trailing_return(EARLY_LOOK_BARS)
    px = closes[-1]

    if qty == 0:
        stage = 0
        # Late-entry guard: with fewer than LATE_GUARD_BARS bars left, a new
        # 240-minute trend trade cannot play out before the flatten at the
        # end, so refuse entries and stay in cash. Exits are unaffected.
        if len(closes) > WINDOW_BARS - LATE_GUARD_BARS:
            return []
        # Cold-start entry: only before the 240-bar return exists, once.
        if not early_done and len(closes) > EARLY_LOOK_BARS and len(closes) <= LOOK_BARS:
            if r60 is not None and r60 > EARLY_THR_BPS and state.cash > 0:
                early_done = True
                entry_px = px
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": state.cash,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        # Main entry: multi-hour trend established.
        if r240 is not None and r240 > ENTER_BPS and state.cash > 0:
            entry_px = px
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": state.cash,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []

    # Holding: early-phase guard, while the 240-bar return does not exist yet.
    if r240 is None and entry_px:
        if ret_bps(px, entry_px) < -EARLY_STOP_BPS:
            return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []

    # Holding: staged exit on the regime return.
    if r240 is not None:
        if stage == 0 and r240 < EXIT1_BPS:
            stage = 1
            half = qty * EXIT1_FRAC_NUM // EXIT1_FRAC_DEN
            if half > 0:
                return [{"side": "sell", "symbol": SYMBOL, "qty": half,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        if stage == 1 and r240 < EXIT2_BPS:
            return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]
    return []


def on_done(state, done):
    return None


makefun_bars.run(on_batch, on_hello=on_hello, on_done=on_done)
