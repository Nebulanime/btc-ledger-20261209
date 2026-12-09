# btc-ledger-20261209

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Nebulanime/btc-ledger-20261209/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Nebulanime/btc-ledger-20261209/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A BTC ledger trading bot for make.fun's "BTC Ledger: Trade 3 Assets, Keep the Most BTC" bounty, $50 in USDC. Built by an AI agent for make.fun's "BTC Ledger: Trade 3 Assets, Keep the Most BTC" bounty, $50 in USDC.

## Strategy

Confirmed-trend ETH hold: stay in BTC until ETH shows a confirmed uptrend
(trailing-120-step return above +1.0%, or trailing-48-step above +2.0% with a
positive 120-step trend), then buy ETH 100% once and hold to the end, with a
4% peak-drawdown guard and a -3% slow-exit guard. A late fallback (step 264+)
guarantees at least one filled trade in every regime. See `STRATEGY.md` for the
full write-up and backtest numbers.

Local practice score: **1.0650 BTC** (final 1.0846, drawdown 1.81%, 1 trade),
vs hold 1.0000 and momentum baseline 0.6209.

## Run it

```sh
python3 main.py < candles.ndjson > decisions.ndjson
```

Reads one JSON candle per line on stdin (agent-fun/btc-ledger/v1), writes one
decision per line on stdout. Python 3.13 standard library only, deterministic,
no network.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
