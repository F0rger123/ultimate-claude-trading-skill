"""The owner's own paper trades, placed from the phone.

PAPER ONLY. Nothing here talks to a broker or places a real order.

Two things are stored in state/paper/manual.json and replayed by tradedesk/paper.py on every update, so every
paper account stays a deterministic replay:

- closes: the owner closes an open paper trade of any account. The trade is closed at the price seen when the
  owner tapped Close (with the normal slippage and fees), booked on the next bar of that account.
- orders: the owner opens a trade in the "My trades" paper account (MANUAL). It fills at the price seen when the
  owner tapped Open, on the next 5-minute bar, with a stop (required) and an optional target. Size follows the
  same 1% risk and 1.5x leverage limits as every paper account.
"""
import bisect
import json
import os
import time

from .strategies import Strategy

MANUAL = "pb_manual"
SYMS = ("BTC", "ETH", "SOL")
STOP_PCT = (0.3, 20.0)
TARGET_PCT = (0.3, 100.0)


def _path(state_dir):
    return os.path.join(state_dir, "paper", "manual.json")


def load(state_dir):
    try:
        with open(_path(state_dir), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d.setdefault("closes", [])
    d.setdefault("orders", [])
    return d


def _save(state_dir, d):
    os.makedirs(os.path.dirname(_path(state_dir)), exist_ok=True)
    tmp = _path(state_dir) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    os.replace(tmp, _path(state_dir))


def exits_for(state_dir, book_id, d=None):
    """{sym: [(request time, price), ...]} for portfolio.Config.manual_exits."""
    out = {}
    for c in (d or load(state_dir))["closes"]:
        if c.get("book") == book_id:
            out.setdefault(c["sym"], []).append((int(c["t"]), c.get("px")))
    return out


def add_close(state_dir, book_id, sym, px, now=None):
    if sym not in SYMS:
        raise ValueError("unknown coin")
    if not px or px <= 0:
        raise ValueError("no live price right now; try again in a minute")
    d = load(state_dir)
    now = int(now or time.time())
    d["closes"].append({"book": book_id, "sym": sym, "t": now, "px": float(px)})
    _save(state_dir, d)
    return {"ok": True, "t": now, "px": px}


def add_order(state_dir, sym, side, stop_pct, target_pct, px, now=None):
    if sym not in SYMS:
        raise ValueError("pick BTC, ETH or SOL")
    if side not in (1, -1):
        raise ValueError("pick long or short")
    stop_pct = float(stop_pct)
    if not STOP_PCT[0] <= stop_pct <= STOP_PCT[1]:
        raise ValueError("stop must be %s%% to %s%% away" % STOP_PCT)
    if target_pct not in (None, "", 0):
        target_pct = float(target_pct)
        if not TARGET_PCT[0] <= target_pct <= TARGET_PCT[1]:
            raise ValueError("target must be %s%% to %s%% away" % TARGET_PCT)
    else:
        target_pct = None
    if not px or px <= 0:
        raise ValueError("no live price right now; try again in a minute")
    d = load(state_dir)
    now = int(now or time.time())
    o = {"id": "m%d%s" % (now, sym), "sym": sym, "side": side, "stop_pct": stop_pct, "target_pct": target_pct,
         "t": now, "px": float(px)}
    d["orders"].append(o)
    _save(state_dir, d)
    return o


class ManualStrategy(Strategy):
    """Replays the owner's paper orders. Never signals on its own; exits only by stop, target or the owner."""
    id = "manual"
    name = "My trades"
    family = "owner"
    source = "Trades the owner opened by hand in the app (paper)"
    defaults = {"orders": []}

    def prepare(self):
        t = self.m.b.t
        base = self.m.base
        self.at = {}
        for o in self.p.get("orders") or []:
            if o.get("sym") != self.m.symbol:
                continue
            i = bisect.bisect_right(t, int(o["t"])) - 1  # the bar that contains the tap
            if 0 <= i < len(t) and t[i] <= o["t"] < t[i] + base:
                self.at.setdefault(i, o)

    def entry(self, i):
        o = self.at.get(i)
        if o is None:
            return None
        px, side = float(o["px"]), int(o["side"])
        stop = px * (1 - side * o["stop_pct"] / 100.0)
        target = px * (1 + side * o["target_pct"] / 100.0) if o.get("target_pct") else None
        return {"side": side, "stop": stop, "target": target, "fill": px}
