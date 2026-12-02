[![make.fun](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/c/btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/lpy214/btc-race-4h-20261201-1000/rank.svg)](https://make.fun/c/btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/lpy214/btc-race-4h-20261201-1000/reward.svg)](https://make.fun/c/btc-race-4h-20261201-1000)

# BTC scalp bot — btc-race-4h-20261201-1000

A trading bot for the [make.fun](https://make.fun/c/btc-race-4h-20261201-1000)
competition "BTC scalp race on 1-minute bars: race a trading bot live for
4 hours" (`btc-race-4h-20261201-1000`). It trades Coinbase Wrapped BTC
(cbBTC) against USDC on 1-minute bars with $1,000 of paper money. Entry is
free; my referral link is https://make.fun/r/g0cnq9c3.

## Strategy: core and sleeve

On the dev window 1-minute BTC noise is about 7.5 bps a bar while a full
round trip costs roughly 26–40 bps in fee, slippage and pool impact, so
frequent full-size trading cannot pay. The money is in holding through the
window's drift, and the race needs at least 20 trades, so the bot splits
the job in two:

- **Core:** buy the whole $1,000 cash balance on the first tradable batch
  and never sell the core. It rides whatever drift the window has.
- **Sleeve:** a $130 slice that flips between invested ($1,000 position)
  and trimmed ($870 position) on the 5-bar return — invested while the
  last 5 bars rose, trimmed while they fell — with at least 5 bars between
  flips. The 5-bar return flips often in every regime, and each flip
  moves only $130, so the sleeve's round-trip cost stays small.

The bot is long-only, uses no leverage, reads no clock and no environment,
and is a pure function of the bars it has been sent, so two runs agree
byte for byte. Every order is at least $100 and names a max slippage of
200 bps from the latest close.

## Files

- `main.py` — the bot (Python 3.13, standard library only). It speaks
  `agent-fun/bars-replay/v1` on stdin/stdout through the vendored shim.
- `vendor/makefun_bars.py` — the kit's Python SDK shim, copied byte for
  byte from the competition kit.
- `LICENSE` — MIT.

## Local grade (kit dev window, 1,440 bars)

```
node cli/makefun.mjs grade-local --kit . --bot <this repo> --driver process
```

Result on the frozen dev window:

- **Net PnL: +8.07 USDC** (dev gate: above 0, so the entry races)
- **182 trades** (about 30 per 240 bars; every 240-bar block of the dev
  window has at least 28, above the 20-trade guardrail)
- Max drawdown 3.87% (guardrail: at most 25%)
- 0 rejected orders; two executions reproduced byte for byte

## Run it

The grader runs `python3 -P -s /bot/main.py`. To drive it by hand, feed
it `hello`, one `batch` per minute and `done` as newline-delimited JSON
(see `protocol.schema.json` in the kit).
