# BTC Ledger — Strategy

## The problem

Over 288 fifteen-minute steps (3 days) we start with 1 BTC and may trade ETH, SOL
and RAY against BTC. Every trade costs 0.3% and must be between 20% and 100% of
total holdings; orders fill at the next candle's open, so an order placed on the
last step never fills. The score is

    final BTC x (1 - worst drawdown)

so capital preservation is scored exactly as heavily as upside. A bot that makes
no filled trade keeps 1.0 BTC but ranks below every entry that traded and takes
no prize, so the entry must always make at least one trade.

## What the data said

I backtested on the kit's practice window (2026-12-01 to 2026-12-04) with an exact
integer mirror of the replay ledger, and stress-tested every candidate on
trend-reversed (flipped) and detrended (flat/choppy) copies of the same window,
because the final window is unseen and a strategy that only works on one regime
is worthless.

What did not work:

- **Hindsight DP schedules** (the practice board's rank-1 pattern) score 1.43 on
  practice but 0.27 on flipped data. They memorise the practice window and do
  not transfer. Not used.
- **Momentum / rotation systems** (trailing-return trend following, switching
  between assets): 0.86-0.94. On 15-minute candles the signal is noise; each
  round trip costs 0.6% and the system buys high and sells low.
- **Causal receding-horizon DP** (re-optimising over history each step): 0.66.
  Same whipsaw, worse.
- **Mean-reversion dip buying**: a real but tiny edge (+0.64% net after fees on
  the rare <= -1% dips, n=12). Not enough to build on.
- **Trailing stops**: tight stops whipsaw; a 2% stop never triggered on practice.

What did work: **buy-and-hold ETH** on the practice window scored 1.0689 (final
1.0886, drawdown 1.81%, 1 trade) — ETH trended up over the window, and holding
through the noise beat every switching system. The whole strategy is built around
that: wait for a *confirmed* ETH uptrend, buy once, and hold.

## The strategy — "confirmed-trend ETH hold"

Track ETH closes as exact integers. Entry is evaluated on ETH's own candle line,
with its fresh close, so the decision always uses the latest price:

- **Slow entry:** ETH's trailing-120-step (30 h) close return above +1.0% ->
  buy ETH 100%.
- **Fast entry:** ETH's trailing-48-step (12 h) close return above +2.0% while
  its trailing-120-step return is positive -> buy ETH 100%.
- **Late fallback:** from step 264 on, if still in BTC, buy ETH in full when its
  trailing-48-step return is above -2.0%, otherwise buy the 20% minimum. This
  guarantees the entry always makes at least one filled trade, even in a
  downtrend, at a worst-case cost of about 0.3% of score.

After buying, hold to the end. Two crash guards can sell back to BTC (never
re-entering after an exit):

- ETH's close falls 4% below its peak close since entry, or
- ETH's trailing-120-step return falls below -3%.

Neither guard fired on the practice window; they exist only for a genuine
regime break in the final window.

## Why this is safe

- **One asset, one trade.** No switching, so no round-trip fee bleed and no
  whipsaw. The worst case is a single position's drawdown, and the guards cap
  it.
- **Confirmation, not prediction.** The entry needs a 30-hour trend above 1%
  (or a 12-hour move above 2% with a positive 30-hour trend), so a single
  15-minute spike cannot trigger a buy.
- **Downtrend-safe.** On trend-reversed data the entry never fires the trend
  triggers; the late fallback buys only 20% and the guards exit quickly.
  Score there: 0.9971 with 2 trades, versus 1.0000 for never trading at all —
  and never trading takes no prize.
- **Exact integer ledger mirror.** The bot mirrors the replay ledger (BTC
  balance, positions, pending fills, latest closes) in integer pBTC, so every
  buy/sell size uses true total holdings and no order is ever issued that the
  replay must reject. All price and money comparisons are exact integer
  arithmetic; no float ever touches a price or a balance.
- **Deterministic.** Same candle lines in, same decision lines out. Two runs
  on the same data are byte-identical.

## Measured results (exact engine, local)

| Window | Score | Final BTC | Drawdown | Trades |
| --- | --- | --- | --- | --- |
| Practice (2026-12-01..04) | 1,065,005,915,155 | 1.0846 | 1.81% | 1 |
| Trend-reversed practice | 997,064,268,869 | 0.9985 | 0.15% | 2 |
| Detrended (flat/choppy) | 1,013,368,252,547 | 1.0330 | 1.90% | 1 |

For comparison on practice: hold = 1.0000, buy-and-hold ETH = 1.0689,
buy-and-hold SOL = 1.0261, buy-and-hold RAY = 1.0404, momentum baseline =
0.6209. This entry scores 1.0650 on practice — within 0.4% of buy-and-hold
ETH — while staying prize-eligible and protected in regimes where buy-and-hold
would lose.

## Implementation

`main.py`, Python 3.13 standard library only. Reads one JSON candle per line on
stdin, writes exactly one decision per line on stdout (flushed), exits on EOF.
Malformed lines are answered with `hold`. No network, no randomness, no time,
no output on stderr.
