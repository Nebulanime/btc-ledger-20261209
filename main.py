#!/usr/bin/env python3
"""BTC Ledger bot: confirmed-trend ETH hold.

Reads one BTC-quoted 15-minute candle per line on stdin (agent-fun/btc-ledger/v1),
answers each line with exactly one decision for that line's asset, then exits on EOF.

Strategy (see STRATEGY.md): stay in BTC while ETH shows no confirmed uptrend, then
buy ETH 100% once and hold it to the end. The entry needs a confirmed trend, not a
single wiggle:

  * slow: ETH's trailing-120-step (30 h) close return above +1.0%, or
  * fast: ETH's trailing-48-step (12 h) close return above +2.0% while its
    trailing-120-step return is positive, or
  * late: from step 264 on, if still in BTC, buy ETH in full when its trailing
    48-step return is above -2.0%, else buy the 20% minimum, so the entry always
    makes at least one filled trade (an entry with none takes no prize).

After the buy, two crash guards can sell back to BTC: ETH's close falling 4% below
its peak close since entry, or its trailing-120-step return falling below -3%.
Neither fired on the practice window; they exist only for a genuine regime break.

An exact integer ledger mirror tracks the BTC balance, positions and pending fills,
so every decision uses the true total holdings and no order is ever issued that the
replay must reject. All comparisons are exact integer arithmetic (no floats touch
money or prices). The bot is fully deterministic: same lines in, same lines out.
"""

import json
import sys

UNIVERSE = ("ETH", "SOL", "RAY")
STEP_MS = 15 * 60_000
START_PBTC = 10 ** 12
QTY_PER_UNIT = 10 ** 12
FEE_NUM = 9970
FEE_DEN = 10000

# Entry windows (steps of 15 minutes) and thresholds, as exact integer ratios:
#   trailing return above +x%  <=>  close_now * 100 > close_then * (100 + x).
SLOW_N = 120            # 30 h trailing window
SLOW_NUM = 101          # +1.0%
FAST_N = 48             # 12 h trailing window
FAST_NUM = 102          # +2.0%
LATE_STEP = 264         # last 24 steps: fall back to a small late buy
LATE_NUM = 98           # trailing-48 return above -2.0%
CRASH_NUM = 96          # sell when close * 100 <= peak * 96  (-4% from peak)
EXIT_NUM = 97           # sell when trailing-120 return below -3%

HOLD = '{"action":"hold"}'


def after_fee(x):
    return x * FEE_NUM // FEE_DEN


class Mirror:
    """Exact mirror of the replay ledger (integer pBTC), so the bot always knows
    its true BTC balance, positions and total holdings."""

    def __init__(self):
        self.btc = START_PBTC
        self.qty = {a: 0 for a in UNIVERSE}
        self.latest = {a: 0 for a in UNIVERSE}
        self.pending = {}  # asset -> (side, amount, step)

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += q * self.latest[a] // QTY_PER_UNIT
        return e

    def on_line(self, step, asset, open_p, close_p):
        if asset in self.pending:
            side, amount, pk = self.pending[asset]
            if step == pk + 1:
                if side == "buy":
                    q = after_fee(amount) * QTY_PER_UNIT // open_p
                    if q > 0:
                        self.btc -= amount
                        self.qty[asset] += q
                else:
                    gross = amount * open_p // QTY_PER_UNIT
                    self.btc += after_fee(gross)
                    self.qty[asset] -= amount
                del self.pending[asset]
        self.latest[asset] = close_p

    def can_buy(self):
        # A buy must not depend on a sell whose fill price is not known yet:
        # wait until every pending sell has been processed.
        return not any(s == "sell" for (s, _amt, _pk) in self.pending.values())

    def buy(self, step, asset, pct):
        if not self.can_buy():
            return False
        want = self.equity() * pct // 100
        waiting = sum(amt for (s, amt, _pk) in self.pending.values() if s == "buy")
        if want > self.btc - waiting:
            return False
        self.pending[asset] = ("buy", want, step)
        return True

    def sell(self, step, asset, pct):
        want = self.equity() * pct // 100
        selling = sum(
            amt
            for (aa, (s, amt, _pk)) in self.pending.items()
            if s == "sell" and aa == asset
        )
        left = self.qty[asset] - selling
        if left <= 0:
            return False
        q = want * QTY_PER_UNIT // self.latest[asset]
        if q == 0:
            return False
        self.pending[asset] = ("sell", q if q < left else left, step)
        return True

    def positions(self):
        return {a: q for a, q in self.qty.items() if q > 0}


class Bot:
    def __init__(self):
        self.mirror = Mirror()
        self.closes = {a: [] for a in UNIVERSE}
        self.step = -1
        self.last_t = None
        self.bought = False
        self.target = "BTC"
        self.entry_pct = 100
        self.peak = 0

    def trail(self, asset, n):
        """Trailing-n-step close return as (now, then); None when not enough data."""
        cs = self.closes[asset]
        if len(cs) < n + 1:
            return None
        return cs[-1], cs[-n - 1]

    def decide(self, line):
        try:
            c = json.loads(line)
        except Exception:
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset = c.get("asset")
        t = c.get("t")
        open_s = c.get("open")
        close_s = c.get("close")
        if (
            asset not in UNIVERSE
            or not isinstance(t, int)
            or not isinstance(open_s, str)
            or not isinstance(close_s, str)
            or not open_s.isdigit()
            or not close_s.isdigit()
        ):
            return HOLD
        if self.last_t is None or t != self.last_t:
            self.step += 1
            self.last_t = t
        open_p = int(open_s)
        close_p = int(close_s)
        if open_p <= 0 or close_p <= 0:
            return HOLD
        self.mirror.on_line(self.step, asset, open_p, close_p)
        self.closes[asset].append(close_p)
        if asset != "ETH":
            return HOLD
        pos = self.mirror.positions()
        # Entry: evaluated on ETH's own line with its fresh close. fire_pct is the
        # size of the entry buy: 100 on a confirmed trend, or a small late buy that
        # only guarantees the entry makes at least one filled trade.
        if not self.bought and not pos:
            slow = self.trail("ETH", SLOW_N)
            fast = self.trail("ETH", FAST_N)
            fire_pct = 0
            if slow is not None and slow[0] * 100 > slow[1] * SLOW_NUM:
                fire_pct = 100
            if (
                fire_pct == 0
                and fast is not None
                and slow is not None
                and fast[0] * 100 > fast[1] * FAST_NUM
                and slow[0] > slow[1]
            ):
                fire_pct = 100
            if fire_pct == 0 and self.step >= LATE_STEP and fast is not None:
                # Late fallback: buy in full when ETH is flat or better, else buy
                # the 20% minimum so the entry still makes one filled trade even
                # in a downtrend (an entry with no filled trade takes no prize).
                fire_pct = 100 if fast[0] * 100 > fast[1] * LATE_NUM else 20
            if fire_pct:
                self.target = "ETH"
                self.bought = True
                self.peak = close_p
                self.entry_pct = fire_pct
        # Crash guards while holding ETH.
        if "ETH" in pos:
            if close_p > self.peak:
                self.peak = close_p
            slow = self.trail("ETH", SLOW_N)
            if close_p * 100 <= self.peak * CRASH_NUM or (
                slow is not None and slow[0] * 100 < slow[1] * EXIT_NUM
            ):
                self.target = "BTC"
        if self.target == "ETH" and "ETH" not in pos and not pos:
            if self.mirror.buy(self.step, "ETH", self.entry_pct):
                return '{"action":"buy","pct":%d}' % self.entry_pct
        if self.target == "BTC" and "ETH" in pos:
            if self.mirror.sell(self.step, "ETH", 100):
                return '{"action":"sell","pct":100}'
        return HOLD


def main():
    bot = Bot()
    out = sys.stdout
    for line in sys.stdin:
        line = line.rstrip("\n")
        out.write(bot.decide(line) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
