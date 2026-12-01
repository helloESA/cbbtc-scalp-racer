"""Scalp racer for the make.fun 4-hour BTC race, 1 December 2026.

Four hours of one-minute cbBTC bars is a sprinter's window: 240
decisions, one-bar fill latency, and a field ranked by net PnL among
the bots that clear a real bar this time — at least 20 trades of
100 USDC or more, drawdown at most 25%. A round trip costs about
26 bps once the 4 bps fee, the 2 bps modelled slippage and the
fill's own price impact on the pool are counted.

The design is a paced grid, tuned for a short window. A core long of
half the account goes on at the first price, so the bot is invested
from the opening minute. From there the grid anchor sits at the
price of the last decision: a close a full step below it buys one
large slice back, a close a full step above it sells one slice off.
A completed round trip banks twice the step on the slice against
roughly 26 bps of cost.

The pacer is what makes it a scalp design rather than a day design.
In four hours there is no time to recover from stacking the whole
account into the first dip of a falling morning, so after a grid buy
the bot waits out a fixed number of bars before it may buy again,
however far the price runs. Sells are never paced: harvesting a
bounce is always allowed. The position is kept inside a wide band —
never under 200 USDC, never over 950 — so one bad hour cannot sink
the account, and the slices are large (450 USDC) because this race
counts only trades of 100 USDC or more toward its bar.

Everything is a pure function of the bars shown: no clock, no
environment, no randomness, no network. Protocol
agent-fun/bars-replay/v1, through the vendored SDK.
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "vendor"))
import makefun_bars

PAIR = "CBBTC"
QUOTE = 1_000_000  # the replay quotes in micro-USDC

CORE = 500 * QUOTE   # opening long: half the account, first bar
SLICE = 450 * QUOTE  # one grid trade, in quote value
FLOOR = 200 * QUOTE  # a grid sell never takes the position under this
CEIL = 950 * QUOTE   # a grid buy never takes the position over this
MIN = 100 * QUOTE    # the replay refuses orders smaller than 100 USDC
STEP = 55            # grid spacing, basis points from the anchor
PACER = 10           # bars a grid buy must wait after the last one
SLIP = 300           # per-order slippage cap, basis points off the close

_opened = False  # the core long is on
_anchor = None   # raw close at which the last order was decided
_wait = 0        # bars left before another grid buy is allowed


def _sale_qty(book, want):
    """How many base units a sale of about `want` quote comes to.

    The replay prices a sale at the latest close and rejects one that
    lands under the minimum order value, so the amount is rounded up
    with a half-percent cushion instead of down. When what would
    remain is itself under the minimum, the whole holding goes: the
    replay always allows a sale that empties the position.
    """
    held = book.positions.get(PAIR)
    if held is None or held.qty <= 0:
        return 0
    worth = book.value(PAIR, held.qty)
    if worth <= 0:
        return 0
    if worth - want < MIN:
        return held.qty
    padded = want * 1005 // 1000
    qty = -(-held.qty * padded // worth)  # ceiling division
    return qty if 0 < qty <= held.qty else held.qty


def _buy(book, want):
    room = book.weight_room(PAIR)
    size = min(want, book.cash, room)
    if size < MIN:
        return None
    return {"side": "buy", "symbol": PAIR,
            "notional_quote_units": size, "max_slippage_bps": SLIP}


def _sell(book, want):
    qty = _sale_qty(book, want)
    if qty <= 0:
        return None
    return {"side": "sell", "symbol": PAIR, "qty": qty,
            "max_slippage_bps": SLIP}


def on_batch(book, batch):
    global _opened, _anchor, _wait
    if book.warming_up:
        return []
    px = book.close(PAIR)
    if px is None:
        return []
    held = book.positions.get(PAIR)
    worth = book.value(PAIR, held.qty) if held is not None else 0
    if _wait > 0:
        _wait -= 1

    # First price seen: put the core long on.
    if not _opened:
        order = _buy(book, CORE)
        if order is None:
            return []
        _opened = True
        _anchor = px
        return [order]

    # A full step up from the anchor: harvest one slice.
    if px * 10_000 >= _anchor * (10_000 + STEP) and worth - SLICE >= FLOOR:
        order = _sell(book, SLICE)
        if order is not None:
            _anchor = px
            return [order]

    # A full step down: buy the slice back — but only once the pacer
    # has run down, and only while cash and the band allow it.
    if (px * 10_000 <= _anchor * (10_000 - STEP)
            and worth + SLICE <= CEIL and book.cash >= SLICE
            and _wait == 0):
        order = _buy(book, SLICE)
        if order is not None:
            _anchor = px
            _wait = PACER
            return [order]

    return []


if __name__ == "__main__":
    makefun_bars.run(on_batch)
