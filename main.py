"""cbBTC Scalp Racer: a paced grid for the 4-hour scalp race.

The race window is only 4 hours of 1-minute bars, and an entry clears the
bar only with at least 20 trades, so this bot is built to keep trading
steadily rather than to sit on one big position. A full round trip costs
roughly 26 bps once the fill fee, the modelled slippage and the pool price
impact are added up, so every grid step has to be wider than that cost or
the grid would churn itself broke.

The design is a paced grid around a moving anchor. It opens with a modest
core long, then sells one slice each time the close rises a fixed step
above the anchor and buys one slice back each time the close falls a step
below it, never letting the position drop under a floor or grow past a
ceiling. After a grid buy it waits a few bars before buying again, which
stops a straight slide from stacking buys bar after bar.

Sizing was the lesson of the dev window. A 500 USDC core with 450 USDC
slices earned more per trade but traded only 11 times: the core plus a
single slice already touches the 950 USDC ceiling, so the grid parks at
its cap and goes quiet. Shrinking to a 300 USDC core and 200 USDC slices
at a 30 bps step traded 31 times and finished at +14.12 USDC.

The pacer was measured, not guessed. With no wait between grid buys the
same 31 trades made +13.58 USDC; waiting 5 or more bars starved the count
down to 23 trades and +11.80 USDC. Three bars is the sweet spot: enough
pause to skip the worst of a slide, short enough to keep the trade count
healthy.

The bot is a pure function of the bars it is fed: after the hello it reads
each batch, answers with its orders, and uses no clock, no environment,
no randomness and no network.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

PAIR = "CBBTC"

# Amounts are in quote units: 1 USDC is 1,000,000 of them.
UNIT = 1_000_000
CORE = 300 * UNIT    # opening long
SLICE = 200 * UNIT   # one grid trade
FLOOR = 200 * UNIT   # a grid sell never takes the position below this
CEIL = 950 * UNIT    # a grid buy never takes the position above this
MIN = 100 * UNIT     # the replay's minimum order size

STEP = 30    # grid step, in basis points of the anchor
PACER = 3    # bars to wait after a grid buy before buying again
SLIP = 300   # per-order slippage cap, in basis points

_opened = False
_anchor = None
_wait = 0


def _buy_order(state, want):
    """A buy order spending up to `want`, or None when it cannot clear MIN."""
    size = min(want, state.cash, state.weight_room(PAIR))
    if size < MIN:
        return None
    return {
        "side": "buy",
        "symbol": PAIR,
        "notional_quote_units": size,
        "max_slippage_bps": SLIP,
    }


def _sell_qty(held_qty, worth, want):
    """How much to sell so the sale is worth about `want` at the close.

    Fills are priced at the latest close and the replay rejects a sale
    worth less than the minimum unless it empties the position, so when
    selling `want` would leave a remainder worth less than MIN the whole
    holding goes instead. Otherwise the quantity is the `want` share of
    the holding, padded by half a percent and rounded up, so the sale
    clears the minimum instead of falling a hair short of it.
    """
    if held_qty <= 0 or worth <= 0:
        return 0
    if worth - want < MIN:
        return held_qty
    padded = want * 1005 // 1000
    qty = (held_qty * padded + worth - 1) // worth
    return min(qty, held_qty)


def on_batch(state, batch):
    """Answer one batch with at most one order, following the grid."""
    global _opened, _anchor, _wait

    if state.warming_up:
        return []
    close = state.close(PAIR)
    if close is None:
        return []
    if _wait > 0:
        _wait -= 1

    if not _opened:
        order = _buy_order(state, CORE)
        if order is None:
            return []
        _opened = True
        _anchor = close
        return [order]

    held = state.positions.get(PAIR)
    held_qty = held.qty if held is not None else 0
    worth = state.value(PAIR, held_qty) if held_qty > 0 else 0

    # Sell first: bank a slice once the close has climbed a full step,
    # as long as the position stays at or above the floor afterwards.
    stepped_up = close * 10_000 >= _anchor * (10_000 + STEP)
    if held_qty > 0 and stepped_up and worth - SLICE >= FLOOR:
        qty = _sell_qty(held_qty, worth, SLICE)
        if qty > 0:
            _anchor = close
            return [{
                "side": "sell",
                "symbol": PAIR,
                "qty": qty,
                "max_slippage_bps": SLIP,
            }]

    # Buy back a slice on a full step down, paced and capped.
    if close * 10_000 <= _anchor * (10_000 - STEP):
        if worth + SLICE <= CEIL and state.cash >= SLICE and _wait == 0:
            order = _buy_order(state, SLICE)
            if order is not None:
                _anchor = close
                _wait = PACER
                return [order]

    return []


if __name__ == "__main__":
    makefun_bars.run(on_batch)
