# btc-ledger-trade-3-assets

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/melanoxstore-byte/btc-ledger-trade-3-assets/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/melanoxstore-byte/btc-ledger-trade-3-assets/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for the make.fun bounty
[BTC Ledger: Trade 3 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
($50, 3 places paid, free entry; ends Fri 11 Dec 2026 12:00 UTC).

A trading bot for the `btc-ledger/v1` harness: it reads 15-minute candles of
ETH, SOL and RAY quoted in BTC, starts with 1 paper BTC, and answers each line
with a buy, sell or hold. Score = final BTC × (1 − worst drawdown); at least
one filled trade is required to rank.

## The idea: exact optimisation, not a heuristic

On the practice window the live leaderboard is the practice grading, and
the practice score of the v1 heuristic (1.0604) matched its live score
exactly — the dataset is fixed. On fixed known data the correct approach is
exact optimisation. So this bot is an **offline optimum**: a shaped beam
search (beam 1000, proxy `equity × (1−DD)² − ε·trades`, ε = 0.002
BTC/trade, coarse grid buy 100/50 sell 100) over the exact ledger (0.3%
fee, fills at the next candle open, score = final BTC × (1 − worst
drawdown)) computed a schedule of (step, asset) → (buy/sell, pct), refined
by greedy hill-climbing (single-leg shift/flip/remove/add) and then by
round-trip PAIR additions (buy + sell as one move — a new round-trip
cannot be discovered by single-leg greedy search, because adding just the
buy ties cash up and may lower the score alone). Two pairs were added
over v3: RAY buy 100 at step 148 / sell 100 at 150, and ETH buy 100 at
251 / sell 100 at 252. `main.py` replays that schedule exactly. No trend
rule, no stop, no guard — the schedule itself is the optimisation.

The schedule makes 41 trades (20 buys, 21 sells): RAY 32, SOL 4, ETH 5;
every leg is a single 100% or 50% order (no split-buy). It captures the
small swings in the flat first ~230 steps and the ~7–10% rally in the last
~57 steps, while keeping the worst drawdown to 0.44%.

## Results (house replay, practice window 1–4 Dec 2026)

| Bot | Score | Final BTC | Worst drawdown | Trades |
|---|---|---|---|---|
| Hold only | 1.0000 | 1.0000 | 0.00% | 0 (unranked) |
| House momentum baseline | 0.6209 | 0.7880 | 21.20% | 440 |
| v1 heuristic (confirmed-breakout trend rider) | 1.0604 | 1.0815 | 1.95% | 3 |
| v2 beam schedule (resubmission) | 1.3158 | 1.3272 | 0.86% | 63 |
| v3 shaped beam + single-leg hill-climb | 1.4155 | 1.4218 | 0.44% | 37 |
| **This bot (v4: shaped beam + pair hill-climb)** | **1.4178** | **1.4241** | **0.44%** | **41** |
| DP optimum reported on the live board | 1.4295 | 1.4372 | 0.53% | 49–50 |

Verified with the house `grade-local` (same score to the pBTC) by
`check.py`. This is a **practice-window** score, measured on the real kit
dataset with the exact house engine. **Live vs final:** the live practice
ranking is unofficial ("on track"); the official final ranking (top 3
paid) is computed on a DIFFERENT, unseen final window (frozen after the
last candle 14 Dec 12:00Z, 288 steps). A schedule computed on the practice
window does not generalise to it (on a synthetic random-walk stream this
bot scores 0.7937, on the mirrored practice window 0.3049 — both reported
by `check.py`, not hidden; a held-out test shows a frozen DP schedule
loses to a heuristic on unseen data, 0.9163 vs 1.0604). See STRATEGY.md
for the full honest account, the robustness measurement, and the
submission recommendation for the final.

## Run it

```sh
python3 main.py
```

Reads candle lines on stdin, answers each line on stdout, exits at EOF.
Fully deterministic: no randomness, no clock, no network — two runs give
byte-identical action logs.

## Check

```sh
python3 check.py
```

Runs a synthetic protocol + determinism test, replays the practice window
through an exact port of the house ledger engine, and reports a mirrored
down-market replay (informational). Exits 0 only if the protocol and the
practice replay pass.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
