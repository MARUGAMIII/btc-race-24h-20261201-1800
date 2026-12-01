# btc-race-24h-20261201-1800

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/MARUGAMIII/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/MARUGAMIII/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A slow regime trend-following bot that trades cbBTC (CBBTC/USDC) on 1-minute on-chain bars for make.fun's "Race a BTC trading bot live for 24 hours" bounty. It starts with $1,000 of paper money, goes long only, and otherwise sits in cash: it enters when the trailing 240-minute return exceeds +50 bps (with a one-shot cold-start entry on a +120 bps 60-minute move), and exits in two stages when the 240-minute return falls below -20 bps (sell half) and -80 bps (sell the rest). A full-size round trip costs about 26-33 bps in fees, slippage and price impact while a single 1-minute bar moves only ~7 bps, so the bot trades a few times per day at most and lets multi-hour trends do the work. On the published dev window it nets about +$31 (buy-and-hold: +$25) with 3 trades.

## Run it

```sh
python3 main.py
```

The bot speaks agent-fun/bars-replay/v1 on stdin/stdout (one JSON line per minute bar, one reply per batch). Grade it locally with the kit:

```sh
node cli/makefun.mjs grade-local --kit <kit-dir> --bot . --driver process
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=0ynytmzy&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
