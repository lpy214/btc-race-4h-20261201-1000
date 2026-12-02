"""BTC scalp bot for make.fun btc-race-4h-20261201-1000.

Strategy: core-and-sleeve on 1-minute cbBTC bars (agent-fun/bars-replay/v1).

Why this shape: on the dev window 1-minute BTC noise is about 7.5 bps a
bar while a full round trip costs roughly 26-40 bps in fee, slippage and
pool impact, so frequent full-size trading cannot pay. The money is in
holding through the window's drift, and the race needs at least 20 trades,
so the bot splits the job in two:

- Core: buy the whole $1,000 cash balance on the first tradable batch and
  never sell the core. It rides whatever drift the window has.
- Sleeve: a $130 slice that flips between invested ($1,000 position) and
  trimmed ($870 position) on the 5-bar return -- invested while the last
  5 bars rose, trimmed while they fell -- with at least 5 bars between
  flips. The 5-bar return flips often in every regime (about 28-32
  trades per 240 bars on the dev window), and each flip moves only $130,
  so the sleeve's round-trip cost stays small.

The bot trades only long, never shorts, uses no leverage, reads no clock
and no environment, and is a pure function of the bars it has been sent,
so two runs agree byte for byte.

Costs it respects: every order is at least $100 (the sleeve moves $130,
the core $1,000), every order names a max slippage of 200 bps from the
latest close, and orders decided on the last batch are simply rejected
by the replay.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# --- strategy parameters (tuned on the kit's dev window) -------------------
SLEEVE_USD = 130          # the sleeve's size, in USDC
SLEEVE_LOOKBACK = 5       # sleeve signal: close vs this many bars ago
SLEEVE_COOLDOWN = 5       # bars between sleeve flips
MAX_SLIPPAGE_BPS = 200    # max move from the latest close an order tolerates
MIN_NOTIONAL = 100_000_000  # $100, in quote units
# ---------------------------------------------------------------------------


class CoreAndSleeve:
    """Keeps the closes and the sleeve state; decides one reply."""

    def __init__(self):
        self.closes = []
        self.sleeve = SLEEVE_USD  # +130 invested, -130 trimmed
        self.last_flip_seq = -10 ** 9

    def decide(self, state, batch):
        """Return this batch's orders (a list, possibly empty)."""
        if state.warming_up:
            return []
        bar = state.latest.get(SYMBOL)
        if bar is None:
            return []
        close = int(bar["c"])
        self.closes.append(close)

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0

        if qty == 0:
            # Core entry: no position yet, buy the whole cash balance.
            # (After a sleeve trim the position is never empty, so this
            # only fires on the first tradable batch.)
            cash = state.cash
            if cash < MIN_NOTIONAL:
                return []
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": cash,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]

        # Sleeve signal: invested while the last 5 bars rose, trimmed
        # while they fell, at most one flip per cooldown. A tie (flat
        # bars) keeps the current state: no information, no flip.
        if len(self.closes) > SLEEVE_LOOKBACK:
            ago = self.closes[-1 - SLEEVE_LOOKBACK]
            if close > ago:
                wanted = SLEEVE_USD
            elif close < ago:
                wanted = -SLEEVE_USD
            else:
                wanted = self.sleeve
            if wanted != self.sleeve:
                if state.seq - self.last_flip_seq >= SLEEVE_COOLDOWN:
                    self.sleeve = wanted
                    self.last_flip_seq = state.seq

        # Target position value: $1,000 core plus the sleeve, capped at
        # $1,000 (the weight cap), floored at $0.
        target_usd = 1000 + self.sleeve
        if target_usd > 1000:
            target_usd = 1000
        if target_usd < 0:
            target_usd = 0
        held_usd = qty * close // 10 ** 7
        diff = target_usd * 1_000_000 - held_usd
        if diff >= MIN_NOTIONAL:
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": min(diff, state.cash),
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        if diff <= -MIN_NOTIONAL:
            sell_qty = (-diff) * 10 ** 7 // close
            if sell_qty > qty:
                sell_qty = qty
            if sell_qty > 0 and sell_qty * close // 10 ** 7 >= MIN_NOTIONAL:
                return [{
                    "side": "sell",
                    "symbol": SYMBOL,
                    "qty": sell_qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }]
        return []


def on_batch(state, batch):
    return _BOT.decide(state, batch)


_BOT = CoreAndSleeve()


if __name__ == "__main__":
    makefun_bars.run(on_batch)
