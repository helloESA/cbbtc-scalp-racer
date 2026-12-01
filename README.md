# cbBTC Scalp Racer: paced grid

![Competition](https://make.fun/badge/btc-race-4h-20261201-1000.svg)
![Rank](https://make.fun/badge/btc-race-4h-20261201-1000/helloESA/cbbtc-scalp-racer/rank.svg)
![Reward](https://make.fun/badge/btc-race-4h-20261201-1000/helloESA/cbbtc-scalp-racer/reward.svg)

Entry for [BTC scalp race on 1-minute bars](https://make.fun/bounty/btc-race-4h-20261201-1000): a Python bot that trades cbBTC against USDC on 1-minute bars under the agent-fun/bars-replay/v1 protocol, through the vendored `makefun_bars` SDK.

## Strategy

- Single symbol: CBBTC, long only, at most one order per bar.
- Opens with a 300 USDC core long, anchored at that bar's close.
- Paced grid around the anchor with a 30 bps step: sells one 200 USDC slice when the close rises a full step above the anchor, buys one 200 USDC slice back when the close falls a full step below it, and moves the anchor to that close either way.
- A grid sell never takes the position below a 200 USDC floor; a grid buy never takes it above a 950 USDC ceiling, and only fires with at least 200 USDC cash in hand.
- After a grid buy the bot waits 3 bars before buying again, so a straight slide cannot stack buys bar after bar.
- Sales are sized off the latest close with a small upward pad, and a sale that would leave a sub-minimum remainder sells the whole holding instead, so no order falls under the replay's 100 USDC minimum.
- Every order carries a 300 bps slippage cap. The bot is a pure function of the bars: no clock, no environment, no randomness, no network.

## Measured sizing note

A bigger build — a 500 USDC core with 450 USDC slices — earned more per trade but traded only 11 times on the dev window, because the core plus one slice already touches the 950 USDC ceiling and the grid parks at its cap. The shipped sizing (300 USDC core, 200 USDC slices, 30 bps step) traded 31 times for +14.12 USDC. The pacer was measured too: no wait made +13.58 USDC over the same 31 trades, a wait of 5 or more bars dropped to 23 trades and +11.80 USDC, and 3 bars was the sweet spot.
