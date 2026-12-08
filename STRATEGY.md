# Strategy — Confirmed-Breakout Trend Rider

Goal: end the window holding more BTC than we started with, trading up to
3 assets (ETH, SOL, RAY in the practice window) against BTC.

## Entry — buy only a confirmed breakout

A buy fires only when all three confirm together:

1. **New 8-candle high** — the asset closes above its highest high of the
   previous 8 candles.
2. **Momentum** — the 6-step return exceeds 0.75%.
3. **Corroboration** — another asset also broke out within the last 4 steps
   (the move is market-wide, not a single-asset spike).

Each buy commits 33% of current equity, so at most three positions are open
at once. No new buys in the last 4 steps of the window (no time left for a
trend to pay).

## Exit — trailing stop, no hope-trades

- **4% trailing stop** per position from its peak since entry.
- **2% equity drawdown guard** — if total equity falls 2% from its peak,
  trading halts for 12 steps before any new entry is considered.

## Ledger

An exact shadow ledger tracks every fill in BTC terms (quantity, entry
price, fees), so the reported final BTC is the ledger balance, not an
estimate. Positions still open at the window end are marked at the last
price.

## Why this shape

A plain momentum rule chases every spike and gives back its gains on
reversals (baseline momentum scores 0.6209 on the practice window; holding
scores 1.0000). Requiring a fresh high *plus* a return threshold *plus*
cross-asset corroboration filters out most false breakouts, and the trailing
stop plus drawdown halt caps the damage when a breakout fails.

## Backtest (practice window, house grade-local)

- Score **1.0604** (final **1.0815 BTC**), worst drawdown **1.95%**,
  3 trades (ETH 1, SOL 1, RAY 1), 0 rejected.
- Mirrored down-market replay: 0.9532 — the guards limit losses when the
  trend turns against the bot.
- `python3 check.py` PASS: synthetic determinism + practice replay +
  mirrored down-market all pass.
