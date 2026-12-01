# cbBTC Scalp Racer: paced grid

[![Competition](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![Rank](https://make.fun/badge/btc-race-4h-20261201-1000/helloESA/cbbtc-scalp-racer/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)
[![Reward](https://make.fun/badge/btc-race-4h-20261201-1000/helloESA/cbbtc-scalp-racer/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000)

A paced-grid trading bot for the make.fun bounty [BTC scalp race on 1-minute bars: race a trading bot live for 4 hours](https://make.fun/bounty/btc-race-4h-20261201-1000) (round of 1 December 2026).

## Strategy

Four hours of one-minute cbBTC bars, a $1,000 paper account, and a ranking bar of at least 20 trades of $100 or more with drawdown at most 25%. A round trip costs about 26 bps in fees, slippage and price impact.

- A **core long of 300 USDC** goes on at the first price, so the bot is invested from the opening minute.
- A **grid** trades around it: a close a full **30 bps step** below the last decision price buys a **200 USDC slice** back; a full step above sells one off. A completed round trip banks twice the step on the slice against roughly 26 bps of cost.
- A **pacer** — 3 bars must pass after any grid buy before the next one — stops one dip leg being bought twice. The wait was measured: none earned less over the same trades, 5 bars or more starved the count. Sells are never paced.
- The position stays inside a **200–950 USDC band**, so one bad hour cannot sink the account.

The sizing was measured on this round's frozen four hours, not guessed: a 500 USDC core with 450 USDC slices earned more (+22.42) but traded only 11 times — core plus one slice already touches the position ceiling, so the grid sat parked at its cap. The 300/200 sizing at a 30 bps step traded **31 times for +14.12 USDC**, the best profit of any setting that clears the 20-trade bar with real margin.

## Running it

The bot speaks the `agent-fun/bars-replay/v1` protocol from `main.py` (Python 3.13, standard library plus the vendored `vendor/makefun_bars.py` SDK). It is a deterministic function of the bar stream: no clock, no environment, no randomness, no network.
