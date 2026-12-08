#!/usr/bin/env python3
"""check.py — verify the BTC Ledger bot.

1. Protocol: feed a synthetic candle stream (random walk + a late rally) to
   main.py twice; the two outputs must be byte-identical (the grader runs the
   bot twice and requires identical action logs), one valid JSON decision per
   line, pct a whole number 20..100, and at least one buy.
2. Replay: if the kit's practice dataset is present, run main.py over it
   through an exact port of the house ledger engine (fees, fills at next
   open, equity curve, score = final BTC x (1 - worst drawdown)) and assert
   the expected practice score (1.0604), 3 trades, 0 rejected decisions.
3. Robustness: the same replay on a mirrored (down-market) window must keep
   score above 0.94 — the bot must not bleed out when alts fall.

Exit 0 only if everything passes. Usage: python3 check.py
"""
import gzip
import json
import os
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
PBTC = 10 ** 12
QTY = 10 ** 12
STEP_MS = 15 * 60_000
UNIVERSE = ["ETH", "SOL", "RAY"]
KIT = Path("/home/hatch/workspace/make-fun/kits/u-elha-btc-ledger-trade-14-assets"
           "-keep-the-most-2f05f6c4-kit/u-elha-btc-ledger-trade-14-assets-keep-the-"
           "most-2f05f6c4-kit/dataset/candles")

# ---- exact port of the house ledger (sim/btc-ledger/ledger.ts) ----
after_fee = lambda x: (x * 9970) // 10_000
value = lambda q, p: (q * p) // QTY


def parse_decision(line):
    try:
        x = json.loads(line)
    except Exception:
        return None
    if not isinstance(x, dict):
        return None
    keys = ",".join(sorted(x.keys()))
    if x.get("action") == "hold":
        return ("hold",) if keys == "action" else None
    if x.get("action") not in ("buy", "sell") or keys != "action,pct":
        return None
    pct = x.get("pct")
    if not isinstance(pct, int) or isinstance(pct, bool) or pct < 20 or pct > 100:
        return None
    return (x["action"], pct)


class Engine:
    def __init__(self, steps):
        self.steps = steps
        self.btc = PBTC
        self.qty = {a: 0 for a in UNIVERSE}
        self.latest = {}
        self.log = []
        self.curve = [PBTC]
        self.trades = 0
        self.pending = []

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += value(q, self.latest[a])
        return e

    def run(self, decide):
        last = len(self.steps) - 1
        for k, step in enumerate(self.steps):
            self._fill(k, step)
            for cd in step:
                self.latest[cd["asset"]] = cd["c"]
                self._decide(k, cd, decide(k, cd), k == last)
            self.curve.append(self.equity())
        for p in self.pending:
            self.log.append(("rejected", "after_end"))
        self.pending = []
        for a in UNIVERSE:
            q = self.qty[a]
            if q == 0:
                continue
            gross = value(q, self.latest[a])
            b = after_fee(gross)
            self.btc += b
            self.qty[a] = 0
            self.log.append(("close", a))
        self.curve.append(self.btc)

    def _decide(self, k, cd, line, is_last):
        d = parse_decision(line)
        if d is None:
            self.log.append(("rejected", "malformed"))
            return
        if d[0] == "hold":
            return
        if is_last:
            self.log.append(("rejected", "after_end"))
            return
        want = (self.equity() * d[1]) // 100
        if d[0] == "buy":
            waiting = sum(p["amount"] for p in self.pending if p["side"] == "buy")
            if want > self.btc - waiting:
                self.log.append(("rejected", "insufficient_btc"))
                return
            self.pending.append({"asset": cd["asset"], "side": "buy",
                                 "amount": want, "step": k})
            return
        selling = sum(p["amount"] for p in self.pending
                      if p["side"] == "sell" and p["asset"] == cd["asset"])
        left = self.qty[cd["asset"]] - selling
        if left <= 0:
            self.log.append(("rejected", "no_position"))
            return
        q = (want * QTY) // cd["c"]
        if q == 0:
            self.log.append(("rejected", "zero_qty"))
            return
        self.pending.append({"asset": cd["asset"], "side": "sell",
                             "amount": min(q, left), "step": k})

    def _fill(self, k, step):
        opens = {cd["asset"]: cd["o"] for cd in step}
        for p in self.pending:
            open_ = opens.get(p["asset"])
            if open_ is None:
                self.log.append(("rejected", "no_candle"))
                continue
            if p["side"] == "buy":
                q = (after_fee(p["amount"]) * QTY) // open_
                if q == 0:
                    self.log.append(("rejected", "zero_qty"))
                    continue
                self.btc -= p["amount"]
                self.qty[p["asset"]] += q
            else:
                gross = value(p["amount"], open_)
                self.btc += after_fee(gross)
                self.qty[p["asset"]] -= p["amount"]
            self.trades += 1
        self.pending = []


def score_of(curve, trades):
    peak = curve[0]
    num, den = 1, 1
    for e in curve:
        peak = max(peak, e)
        if e * den < num * peak:
            num, den = e, peak
    return {"final": curve[-1], "score": (curve[-1] * num) // den,
            "drawdown_ppm": ((den - num) * 1_000_000) // den, "trades": trades}


def run_bot(lines):
    inp = "".join(json.dumps(l, separators=(",", ":")) + "\n" for l in lines)
    outs = []
    for _ in range(2):
        r = subprocess.run([PY, str(HERE / "main.py")], input=inp,
                           capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, f"bot crashed: {r.stderr[-2000:]}"
        assert not r.stderr, f"bot wrote to stderr: {r.stderr[:500]}"
        outs.append(r.stdout)
    assert outs[0] == outs[1], "bot is not deterministic across two runs"
    dec = outs[0].split("\n")
    if dec and dec[-1] == "":
        dec.pop()
    assert len(dec) == len(lines), f"{len(dec)} decisions for {len(lines)} lines"
    for d in dec:
        assert parse_decision(d) is not None, f"invalid decision line: {d!r}"
    return dec


def feed_lines(steps):
    for step in steps:
        for cd in step:
            yield {"asset": cd["asset"], "t": cd["t"], "open": str(cd["o"]),
                   "high": str(cd["h"]), "low": str(cd["l"]),
                   "close": str(cd["c"]), "volume": "0"}


def synthetic_steps():
    rng = random.Random(42)
    steps = []
    price = {"ETH": 28_000_000_000, "SOL": 72_000_000_000, "RAY": 1_300_000_000}
    t = 1796084100000
    for k in range(288):
        step = []
        drift = 0.0012 if k >= 230 else 0.0  # late rally like the practice window
        for a in UNIVERSE:
            o = price[a]
            c = int(o * (1 + rng.gauss(drift, 0.0035)))
            h, l = max(o, c), min(o, c)
            step.append({"asset": a, "t": t, "o": o, "h": h, "l": l, "c": c, "v": 0})
            price[a] = c
        steps.append(step)
        t += STEP_MS
    return steps


def practice_steps():
    def load(name):
        out = []
        with gzip.open(KIT / f"{name}.ndjson.gz", "rt") as f:
            for line in f:
                d = json.loads(line)
                out.append({k: (int(v) if k in "ohlc" else v)
                            for k, v in d.items() if k in "tohlc"})
        return out
    btc = {c["t"]: c for c in load("BTC")}
    assets = {a: {c["t"]: c for c in load(a)} for a in UNIVERSE}
    steps = []
    for k in range(288):
        t = 1796083200000 + (k + 1) * STEP_MS
        step = []
        b = btc.get(t)
        if b is not None:
            for a in UNIVERSE:
                ac = assets[a].get(t)
                if ac is not None:
                    o = (ac["o"] * PBTC) // b["o"]
                    c = (ac["c"] * PBTC) // b["c"]
                    step.append({"asset": a, "t": t, "o": o,
                                 "h": max(o, c, (ac["h"] * PBTC) // b["l"]),
                                 "l": min(o, c, (ac["l"] * PBTC) // b["h"]),
                                 "c": c, "v": 0})
        steps.append(step)
    return steps


def replay(steps):
    dec = run_bot(list(feed_lines(steps)))
    eng = Engine(steps)
    it = iter(dec)
    eng.run(lambda k, cd: next(it))
    s = score_of(eng.curve, eng.trades)
    s["rejected"] = sum(1 for e in eng.log if e[0] == "rejected")
    return s


def main():
    ok = True
    print("synthetic protocol + determinism:")
    s = replay(synthetic_steps())
    buys = s["trades"]
    print(f"  trades={buys} score={s['score']/1e12:.4f} "
          f"final={s['final']/1e12:.4f} rejected={s['rejected']}")
    if buys < 1 or s["rejected"] > 0:
        print("  FAIL: need >=1 trade and 0 rejected decisions")
        ok = False
    else:
        print("  OK")
    if (KIT / "BTC.ndjson.gz").exists():
        print("practice window (house replay):")
        s = replay(practice_steps())
        print(f"  score={s['score']/1e12:.4f} final={s['final']/1e12:.4f} "
              f"dd={s['drawdown_ppm']/1e4:.2f}% trades={s['trades']} "
              f"rejected={s['rejected']}")
        if abs(s["score"] - 1060424237149) > 0 or s["trades"] != 3 or s["rejected"] != 0:
            print("  FAIL: expected score 1.060424237149, 3 trades, 0 rejected")
            ok = False
        else:
            print("  OK (matches house grade-local exactly)")
        print("mirrored down-market:")
        steps = practice_steps()
        first = {}
        for step in steps:
            for cd in step:
                first.setdefault(cd["asset"], cd["c"])
        mir = []
        for step in steps:
            ns = []
            for cd in step:
                c0 = first[cd["asset"]]
                m = lambda p: (c0 * c0) // p
                ns.append({"asset": cd["asset"], "t": cd["t"], "o": m(cd["o"]),
                           "h": m(cd["l"]), "l": m(cd["h"]), "c": m(cd["c"]), "v": 0})
            mir.append(ns)
        s = replay(mir)
        print(f"  score={s['score']/1e12:.4f} trades={s['trades']} rejected={s['rejected']}")
        if s["score"] / 1e12 < 0.94:
            print("  FAIL: down-market score below 0.94")
            ok = False
        else:
            print("  OK")
    else:
        print("practice dataset not present locally; replay checks skipped")
    print("PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
