"""Rule-built strategies: a strategy written as data (JSON), not code, so one can be imported from the phone.

Paper only. An imported strategy is tested over two years with fees before it may start as a paper account,
and only the owner can start it. Nothing here places orders.

Spec (the "rules" part of an import; see docs/IMPORT_FORMAT.md):
    {"tf": "1h",                                  signal timeframe: 5m 15m 30m 1h 2h 4h 1d
     "long":  ["close > ema(200)", "rsi(14) crosses_above 30"],    every condition must hold
     "short": ["close < ema(200)", "rsi(14) crosses_below 70"],    optional; leave out for long only
     "exit_long":  ["rsi(14) > 70"],             optional; any one true closes the trade
     "exit_short": ["rsi(14) < 30"],
     "stop_atr": 2.0,                             stop = entry -/+ stop_atr x ATR(14) on tf (required)
     "target_r": 2.0,                             optional take-profit in multiples of the stop distance
     "max_hold_bars": 48}                         optional, in tf bars

A condition is "<value> <op> <value>". Ops: > < >= <= crosses_above crosses_below.
A value is a number or an indicator: close open high low volume, ema(n) sma(n) rsi(n) atr(n) atr_pct(n) adx(n)
plus_di(n) minus_di(n) roc(n) donchian_high(n) donchian_low(n) bb_upper(n,k) bb_lower(n,k) macd(f,s,g)
macd_signal(f,s,g) macd_hist(f,s,g) supertrend(n,mult) vwap volume_sma(n) highest(n) lowest(n).
Add "@4h" for another timeframe (higher than or equal to the base bars), "[2]" for two bars ago, and
"*1.5" to scale: "close > ema(50)@4h", "volume > volume_sma(20)*1.5", "close[1] < donchian_low(20)".
supertrend(...) is +1 (up) or -1 (down).
"""
import re

from . import indicators as I
from .strategies import Strategy

TF = {"5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "2h": 7200, "4h": 14400, "1d": 86400}
OPS = (">=", "<=", ">", "<", "crosses_above", "crosses_below")
# name -> (number of numeric args allowed, default args)
INDS = {
    "close": (0, ()), "open": (0, ()), "high": (0, ()), "low": (0, ()), "volume": (0, ()), "vwap": (0, ()),
    "ema": (1, (20,)), "sma": (1, (20,)), "rsi": (1, (14,)), "atr": (1, (14,)), "atr_pct": (1, (14,)),
    "adx": (1, (14,)), "plus_di": (1, (14,)), "minus_di": (1, (14,)), "roc": (1, (10,)),
    "donchian_high": (1, (20,)), "donchian_low": (1, (20,)), "highest": (1, (20,)), "lowest": (1, (20,)),
    "volume_sma": (1, (20,)), "bb_upper": (2, (20, 2.0)), "bb_lower": (2, (20, 2.0)),
    "macd": (3, (12, 26, 9)), "macd_signal": (3, (12, 26, 9)), "macd_hist": (3, (12, 26, 9)),
    "supertrend": (2, (10, 3.0)),
}
MAX_N = 500
_VAL = re.compile(r"^\s*(?P<name>[a-z_]+)\s*(?:\((?P<args>[^)]*)\))?\s*(?:@(?P<tf>\d+[mhd]))?\s*"
                  r"(?:\[(?P<shift>\d+)\])?\s*(?:\*\s*(?P<mult>[0-9.]+))?\s*$")
_NUM = re.compile(r"^\s*-?[0-9]+(\.[0-9]+)?\s*$")


def parse_value(s):
    """'ema(50)@4h[1]*1.02' -> dict; '30' -> float. Raises ValueError with a plain message."""
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip().lower()
    if _NUM.match(s):
        return float(s)
    m = _VAL.match(s)
    if not m or m.group("name") not in INDS:
        raise ValueError("unknown value '%s' (known: %s)" % (s, ", ".join(sorted(INDS))))
    name = m.group("name")
    nargs, dflt = INDS[name]
    raw = [a.strip() for a in (m.group("args") or "").split(",") if a.strip()]
    if len(raw) > nargs:
        raise ValueError("%s takes at most %d numbers" % (name, nargs))
    args = []
    for k in range(nargs):
        if k < len(raw):
            if not _NUM.match(raw[k]):
                raise ValueError("'%s' in %s is not a number" % (raw[k], s))
            args.append(float(raw[k]))
        else:
            args.append(float(dflt[k]))
    for k, a in enumerate(args):
        if name.startswith("bb_") and k == 1 or name == "supertrend" and k == 1:
            if not 0.1 <= a <= 10:
                raise ValueError("%s multiplier must be 0.1-10" % name)
        elif not 1 <= a <= MAX_N:
            raise ValueError("%s length must be 1-%d" % (name, MAX_N))
    tf = m.group("tf")
    if tf and tf not in TF:
        raise ValueError("timeframe @%s not supported (use %s)" % (tf, " ".join(TF)))
    return {"name": name, "args": tuple(int(a) if a == int(a) else a for a in args), "tf": TF.get(tf),
            "shift": int(m.group("shift") or 0), "mult": float(m.group("mult") or 1.0)}


def parse_cond(s):
    s = str(s).strip().lower()
    for op in sorted(OPS, key=len, reverse=True):
        pat = " %s " % op if op.isalpha() or "_" in op else op
        if pat in s:
            a, b = s.split(pat, 1)
            return {"l": parse_value(a), "op": op, "r": parse_value(b), "text": s}
    raise ValueError("no comparison in '%s' (use one of: %s)" % (s, ", ".join(OPS)))


def validate(rules, base):
    """Check a rules dict; returns a clean copy. base = base bar seconds (300 fast, 3600 slow)."""
    if not isinstance(rules, dict):
        raise ValueError("'rules' must be an object")
    tf = TF.get(str(rules.get("tf", "1h")).lower())
    if not tf:
        raise ValueError("tf must be one of %s" % " ".join(TF))
    if tf < base:
        raise ValueError("tf %s is faster than this cadence's %d-second bars; use cadence 'fast'" % (rules["tf"], base))
    out = {"tf": rules.get("tf", "1h").lower()}
    for k in ("long", "short", "exit_long", "exit_short"):
        v = rules.get(k) or []
        if isinstance(v, str):
            v = [v]
        if len(v) > 8:
            raise ValueError("at most 8 conditions in %s" % k)
        for c in v:
            pc = parse_cond(c)
            for side in ("l", "r"):
                x = pc[side]
                if isinstance(x, dict) and x["tf"] and x["tf"] < base:
                    raise ValueError("'%s' uses a timeframe faster than the base bars" % c)
        out[k] = [str(c).strip() for c in v]
    if not out["long"] and not out["short"]:
        raise ValueError("give at least one 'long' or 'short' condition")
    try:
        out["stop_atr"] = float(rules.get("stop_atr"))
    except (TypeError, ValueError):
        raise ValueError("stop_atr (stop distance in ATRs) is required: every trade needs a stop")
    if not 0.3 <= out["stop_atr"] <= 10:
        raise ValueError("stop_atr must be 0.3-10")
    if rules.get("target_r") not in (None, "", 0):
        out["target_r"] = float(rules["target_r"])
        if not 0.3 <= out["target_r"] <= 20:
            raise ValueError("target_r must be 0.3-20")
    if rules.get("max_hold_bars") not in (None, "", 0):
        out["max_hold_bars"] = int(rules["max_hold_bars"])
        if not 1 <= out["max_hold_bars"] <= 5000:
            raise ValueError("max_hold_bars must be 1-5000")
    return out


def describe(rules):
    """Plain-English explanation for the account screen."""
    def j(xs):
        return " and ".join(xs) if xs else ""
    stop = "%.1f x the average bar size (ATR 14) beyond the entry" % rules["stop_atr"]
    tgt = " Takes profit at %.1f times the stop distance." % rules["target_r"] if rules.get("target_r") else ""
    hold = " Closes after %d %s bars at most." % (rules["max_hold_bars"], rules["tf"]) if rules.get("max_hold_bars") else ""
    ex = []
    if rules.get("exit_long"):
        ex.append("longs when " + " or ".join(rules["exit_long"]))
    if rules.get("exit_short"):
        ex.append("shorts when " + " or ".join(rules["exit_short"]))
    return {
        "entry": " ".join(x for x in ("Long when %s." % j(rules["long"]) if rules["long"] else "",
                                      "Short when %s." % j(rules["short"]) if rules["short"] else "") if x) +
        " Checked when each %s bar closes." % rules["tf"],
        "exit": ("Closes " + "; ".join(ex) + "." if ex else "Exits only at the stop or target.") + tgt + hold,
        "stop": "Stop: " + stop + ".",
    }


class RuleStrategy(Strategy):
    id = "rules"
    name = "Imported rule strategy"
    family = "imported"
    source = "Imported from the phone"
    defaults = {"rules": {}}
    grid = {}

    def prepare(self):
        r = self.p["rules"]
        self.tf = TF[r["tf"]]
        self.f = self.m.frame(self.tf)
        self.conds = {k: [parse_cond(c) for c in r.get(k, [])] for k in ("long", "short", "exit_long", "exit_short")}
        self.a = self.atr_tf(self.tf)
        if r.get("max_hold_bars"):
            self.max_bars = int(r["max_hold_bars"]) * max(1, self.tf // self.m.base)

    # --------------------------------------------------------------- values
    def _series(self, name, args, gran):
        f = self.m.frame(gran)
        key = ("rule", name, args)

        def build():
            h, l, c, v = f.h, f.l, f.c, f.v
            if name in ("close", "open", "high", "low", "volume"):
                return {"close": c, "open": f.o, "high": h, "low": l, "volume": v}[name]
            n = int(args[0]) if args else 0
            if name == "ema":
                return I.ema(c, n)
            if name == "sma":
                return I.sma(c, n)
            if name == "volume_sma":
                return I.sma(v, n)
            if name == "rsi":
                return I.rsi(c, n)
            if name == "atr":
                return I.atr(h, l, c, n)
            if name == "atr_pct":
                a = I.atr(h, l, c, n)
                return [None if a[k] is None or not c[k] else a[k] / c[k] for k in range(len(c))]
            if name in ("adx", "plus_di", "minus_di"):
                out = I.adx(h, l, c, n)
                return out[{"adx": 0, "plus_di": 1, "minus_di": 2}[name]]
            if name == "roc":
                return [None if k < n or not c[k - n] else c[k] / c[k - n] - 1 for k in range(len(c))]
            if name in ("donchian_high", "donchian_low"):
                hi, lo = I.donchian(h, l, n)
                return hi if name == "donchian_high" else lo
            if name in ("highest", "lowest"):  # includes the current bar
                fn = max if name == "highest" else min
                src = h if name == "highest" else l
                return [None if k + 1 < n else fn(src[k + 1 - n:k + 1]) for k in range(len(c))]
            if name in ("bb_upper", "bb_lower"):
                m, sd = I.sma(c, n), I.stdev(c, n)
                sg = 1 if name == "bb_upper" else -1
                return [None if m[k] is None or sd[k] is None else m[k] + sg * args[1] * sd[k] for k in range(len(c))]
            if name in ("macd", "macd_signal", "macd_hist"):
                out = I.macd(c, int(args[0]), int(args[1]), int(args[2]))
                return out[{"macd": 0, "macd_signal": 1, "macd_hist": 2}[name]]
            if name == "supertrend":
                return I.supertrend(h, l, c, n, float(args[1]))
            if name == "vwap":
                return I.daily_vwap(f.t, h, l, c, v)
            raise ValueError(name)
        return f.memo(key, build)

    def _val(self, x, i, back):
        if not isinstance(x, dict):
            return x
        gran = x["tf"] or self.tf
        arr = self._series(x["name"], x["args"], gran)
        j = self.m.maps[gran][i] - x["shift"] - back
        if j < 0 or j >= len(arr) or arr[j] is None:
            return None
        return arr[j] * x["mult"]

    def _holds(self, c, i):
        a, b = self._val(c["l"], i, 0), self._val(c["r"], i, 0)
        if a is None or b is None:
            return False
        op = c["op"]
        if op == ">":
            return a > b
        if op == "<":
            return a < b
        if op == ">=":
            return a >= b
        if op == "<=":
            return a <= b
        pa, pb = self._val(c["l"], i, 1), self._val(c["r"], i, 1)
        if pa is None or pb is None:
            return False
        return a > b and pa <= pb if op == "crosses_above" else a < b and pa >= pb

    def _all(self, k, i):
        cs = self.conds[k]
        return bool(cs) and all(self._holds(c, i) for c in cs)

    # --------------------------------------------------------------- trading
    def entry(self, i):
        m = self.m
        if not m.closes_tf(self.tf, i):
            return None
        j = m.maps[self.tf][i]
        if j < 1 or self.a[j] is None:
            return None
        side = 1 if self._all("long", i) else -1 if self._all("short", i) else 0
        if not side or not self.gates_ok(i, side, self.tf):
            return None
        c = self.f.c[j]
        dist = self.p["rules"]["stop_atr"] * self.a[j]
        tr = self.p["rules"].get("target_r")
        return {"side": side, "stop": c - side * dist, "target": c + side * tr * dist if tr else None}

    def exit(self, i, pos):
        if not self.m.closes_tf(self.tf, i):
            return False
        k = "exit_long" if pos["side"] == 1 else "exit_short"
        return any(self._holds(c, i) for c in self.conds[k])
