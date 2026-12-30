"""The fair test: is a strategy good, or did it get lucky on the prices it was built on? Paper research only.

One strategy, unchanged, on three price sets of four separate years each, with fees and slippage:
  main   BTC, ETH, SOL over the last 4 years
  old    BTC, ETH, LTC over the 4 years before that
  other  LTC, LINK, AVAX over the last 4 years
Fees are 0.06% a side on main and 0.10% on the other two, where whole-contract rounding is also off.
Six checks, fixed before any result:
  money   main makes at least 15% a year (the desk's bar)
  old     old makes money
  other   other makes money
  trades  at least 30 trades on every set
  luck    the same trades moved to random dates 2,000 times: the real dates beat 95% of them on every set
  sturdy  every number in the rules moved at random by up to 25%, 20 times: on every set 90% of those versions make
          money and the middle one keeps two thirds of the return
A pass is not a promise. Trying many strategies and keeping the best one makes its result look better than it is.

  python -m tradedesk fairtest --file my_strategy.json      test one strategy (docs/IMPORT_FORMAT.md) and print a report
  python -m tradedesk fairtest --state DIR                  work through the tests queued from the phone
"""
import json
import math
import os
import random
import re
import statistics
import subprocess
import sys
import time
from array import array
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed

from . import data as D
from . import paper as PA
from . import portfolio as P
from . import rotation as ROT
from .market import Market

DAY, H = 86400, 3600
SETS = {"main": ("BTC", "ETH", "SOL"), "old": ("BTC", "ETH", "LTC"), "other": ("LTC", "LINK", "AVAX")}
LABEL = {"main": "Bitcoin, Ethereum and Solana, last 4 years", "old": "Bitcoin, Ethereum and Litecoin, the 4 years before",
         "other": "Litecoin, Chainlink and Avalanche, last 4 years"}
WARM, CHUNK = 120 * DAY, 100 * DAY
VERSIONS, FLIPS, MIN_TRADES = 20, 2000, 30
ROOT = os.path.join(PA.ROOT, "data", "fair")


def month_end(now):
    t = time.gmtime(now)
    return int(now) - int(now) % DAY - (t.tm_mday - 1) * DAY


def window(which, year, end):
    """(start, end) of one test year; year 0 is the latest."""
    z = end - (4 * 365 * DAY if which == "old" else 0) - year * 365 * DAY
    return z - 365 * DAY, z


# ------------------------------------------------------------------ prices, kept in 100-day files so a download can resume
def _file(coin, gran, k):
    return os.path.join(ROOT, "%s-%d-%d.csv.gz" % (coin, gran, k))


def _chunks(which, end):
    return range((window(which, 3, end)[0] - WARM) // CHUNK, (window(which, 0, end)[1] - 1) // CHUNK + 1)


def _missing(gran, end, now):
    out = set()
    for w, coins in SETS.items():
        for k in _chunks(w, end):
            for c in coins:
                p = _file(c, gran, k)
                full = (k + 1) * CHUNK
                # the newest file is fetched again when it was saved before its last day was over
                if not os.path.exists(p) or os.path.getmtime(p) < min(full, end):
                    out.add((c, k, min(full, now - now % gran)))
    return sorted(out)


def download(gran, end, now, tell):
    todo = _missing(gran, end, now)
    if not todo:
        return
    os.makedirs(ROOT, exist_ok=True)

    def one(j):
        c, k, z = j
        D.save(_file(c, gran, k), D.fetch_spot(c + "-USD", gran, k * CHUNK, z))
    with ThreadPoolExecutor(3) as ex:
        jobs = [ex.submit(one, j) for j in todo]
        for n, f in enumerate(as_completed(jobs)):
            f.result()
            tell("Downloading old prices (once): %d of %d" % (n + 1, len(todo)), 0.4 * (n + 1) / len(todo))


def bars(coin, gran, a, z):
    out = []
    for k in range(a // CHUNK, (z - 1) // CHUNK + 1):
        p = _file(coin, gran, k)
        if os.path.exists(p):
            out += [b for b in D.load(p) if a <= b[0] < z]
    return out


# ------------------------------------------------------------------ moving the numbers in the rules
_SWITCH = {"exit_tf", "side_only", "chop_mode", "chop_flips", "weekday_only", "exit_confirm", "entry_confirm", "trend_gate_h",
           "friday_cutoff_utc", "tf"}
_ARG = re.compile(r"\(([^)]*)\)")


def _whole(x, f):
    return min(500, max(1, int(round(x * f()))))


def _side(s, f):
    s = s.strip()
    if re.fullmatch(r"-?\d+(\.\d+)?", s):
        return "%.6g" % (float(s) * f())
    loose = re.match(r"(bb_upper|bb_lower|supertrend)\b", s)

    def args(m):
        v = [x.strip() for x in m.group(1).split(",") if x.strip()]
        return "(%s)" % ",".join("%.4g" % min(10, max(0.1, float(x) * f())) if loose and i == 1 else str(_whole(float(x), f))
                                 for i, x in enumerate(v))
    s = _ARG.sub(args, s)
    return re.sub(r"\*\s*([\d.]+)$", lambda m: "*%.4g" % (float(m.group(1)) * f()), s)


def _cond(c, f):
    m = re.match(r"^(.*?)\s+(>=|<=|>|<|crosses_above|crosses_below)\s+(.*)$", c)
    return "%s %s %s" % (_side(m.group(1), f), m.group(2), _side(m.group(3), f)) if m else c


def nudge(spec, f):
    """The same strategy with every number multiplied by f(), a new value each call. Switches and timeframes stay."""
    p = dict(getattr(PA.REGISTRY[spec["cls"]], "defaults", {}) or {}, **(spec.get("params") or {}))
    out = {}
    for k, v in p.items():
        if k == "rules":
            r = dict(v)
            for key in ("long", "short", "exit_long", "exit_short"):
                if r.get(key):
                    r[key] = [_cond(c, f) for c in r[key]]
            for key in ("stop_atr", "target_r"):
                if r.get(key):
                    r[key] = round(r[key] * f(), 4)
            if r.get("max_hold_bars"):
                r["max_hold_bars"] = max(1, int(round(r["max_hold_bars"] * f())))
            out[k] = r
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or v in (0, 1) and isinstance(v, int) or k in _SWITCH:
            out[k] = v
        else:
            out[k] = max(1, int(round(v * f()))) if isinstance(v, int) else round(v * f(), 6)
    return dict(spec, params=out)


# ------------------------------------------------------------------ one year on one price set
_M = {}


def _market(which, year, end, gran):
    key = which, year, end, gran
    if key not in _M:
        _M.clear()  # one year at a time keeps memory small
        a, z = window(which, year, end)
        _M[key] = {s: Market(bars(c, gran, a - WARM, z), s, gran) for s, c in zip(PA.SYMS, SETS[which])}
    return _M[key]


def year_run(which, year, end, specs, keep):
    """[(growth, highest balance path, trades)] for each spec: daily balances as a multiple of the start."""
    gran = 300 if specs[0]["cadence"] == "fast" else H
    ms, (a, z), out = _market(which, year, end, gran), window(which, year, end), []
    for s in specs:
        book = {"id": "fair", "cls": PA.REGISTRY[s["cls"]], "mode": s["mode"], "equity": 10000.0, "cadence": s["cadence"],
                "params": s["params"], "market_days": s.get("market_days")}
        cfg = PA._cfg(book)
        cfg.dd_policy = False
        if which != "main" and s["mode"] == "perp":
            cfg.contracts = {}
            cfg.costs["taker"] = cfg.costs["maker"] = 0.001
        r = P.run(ms, PA._variants(ms, book, s["params"]), cfg, start_t=a, end_t=z, close_at_end=True)
        day = {}
        for t, e in r["curve"]:
            day[int((t - a) // DAY)] = e / 10000.0
        path, last = [], 1.0
        for i in range(365):
            last = day.get(i, last)
            path.append(round(last, 6))
        tr = []
        if keep:
            eq = dict(r["curve"])
            for x in r["trades"]:
                q = eq.get(x["t0"] - gran) or 10000.0
                tr.append((x["sym"], x["side"], int(x["t0"]), int(x["t1"]), x["qty"] * x["entry"] / q, x["pnl"] > 0))
        out.append((path, len(r["trades"]), tr))
    hold = [m.b.c[-1] / next(b[1] for b in m.b.bars if b[0] >= a) for m in ms.values() if m.b.bars] if keep else []
    return which, year, out, sum(hold) / len(hold) if hold else None


def yearly(paths):
    """(% a year, worst drop %) of four yearly paths joined end to end."""
    e, peak, dd = 1.0, 1.0, 0.0
    for p in paths:
        for x in p:
            v = e * x
            peak = max(peak, v)
            dd = max(dd, 1 - v / peak)
        e *= max(p[-1], 1e-6)
    return round(100 * (e ** (1 / len(paths)) - 1), 1), round(100 * dd, 1)


def luck(which, end, gran, trades, fee, seed=1, runs=FLIPS):
    """How many of the random-date runs the real dates beat (0-100), and the middle random run in % a year."""
    a, z = window(which, 3, end)[0], window(which, 0, end)[1]
    n, week = (z - a) // gran, 7 * DAY // gran
    lp, vol = {}, {}
    for s, c in zip(PA.SYMS, SETS[which]):
        o = {(b[0] - a) // gran: b[1] for b in bars(c, gran, a, z)}
        if not o:
            continue
        cum, sq, last = array("d", [0.0]), array("d", [0.0]), o[min(o)]
        r = array("d")
        for i in range(1, n + 1):
            v = o.get(i, last)
            r.append(math.log(v / last))
            last = v
        for _ in (0, 1):  # the four years joined end to start
            for x in r:
                cum.append(cum[-1] + x)
                sq.append(sq[-1] + x * x)
        lp[s] = cum
        vol[s] = array("d", (math.sqrt(max(0.0, sq[k] - sq[max(0, k - week)]) / max(k - max(0, k - week), 24)) + 1e-6 for k in range(2 * n)))
    rnd, rows, same = random.Random(seed), [], 0.0
    per_bar = PA.FUNDING * gran / H
    for s, side, t0, t1, lev, _ in trades:
        i, h = min(n - 1, max(0, (t0 - a) // gran)), max(1, (t1 - t0) // gran)
        h = min(h, n - 1)
        cost = fee + side * per_bar * h
        same += math.log1p(max(-.95, side * lev * (math.exp(lp[s][i + h] - lp[s][i]) - 1) - lev * cost))
        rows.append((i, h, side, lev * vol[s][i + n if i < week else i], cost, lp[s], vol[s]))
    tot = []
    for _ in range(runs):
        off, g = rnd.randrange(week, n - week), 0.0
        for i, h, side, lv, cost, p, v in rows:
            k = (i + off) % n
            if k < week:
                k += n
            if k + h > 2 * n:
                k -= n
            q = min(1.5, lv / v[k])
            g += math.log1p(max(-.95, side * q * (math.exp(p[k + h] - p[k]) - 1) - q * cost))
        tot.append(g)
    return round(100 * sum(x < same for x in tot) / runs, 1), round(100 * (math.exp(statistics.median(tot) / 4) - 1), 1)


# ------------------------------------------------------------------ the whole test
def run(spec, now=None, tell=lambda text, share: None, workers=None):
    """spec: {name, cls, params, cadence, mode} as imports.check returns it. Returns the full result."""
    now = int(now or time.time())
    end, gran = month_end(now), 300 if spec["cadence"] == "fast" else H
    download(gran, end, now, tell)
    rnd = random.Random(27)
    versions = [spec] + [nudge(spec, lambda: rnd.uniform(.75, 1.25)) for _ in range(VERSIONS)]
    groups = [versions[:1]] + [versions[i:i + 5] for i in range(1, len(versions), 5)]
    cpu = os.cpu_count() or 2
    workers = workers or max(1, min(3 if gran == 300 else 8, cpu // 2))
    got, trades, hold = {}, {w: [] for w in SETS}, {}
    with ProcessPoolExecutor(workers) as ex:
        jobs = {ex.submit(year_run, w, y, end, g, gi == 0): gi for w in SETS for y in range(4) for gi, g in enumerate(groups)}
        for n, f in enumerate(as_completed(jobs)):
            gi = jobs[f]
            w, y, res, hd = f.result()
            for k, (path, count, tr) in enumerate(res):
                got[w, y, k + (0 if gi == 0 else 1 + 5 * (gi - 1))] = path, count
                trades[w] += tr
            if hd:
                hold[w, y] = hd
            tell("Replaying %d years of prices" % (4 * len(SETS)), 0.4 + 0.5 * (n + 1) / len(jobs))
        sets = {}
        for w in SETS:
            ret, dd = yearly([got[w, y, 0][0] for y in (3, 2, 1, 0)])
            hd = [hold[w, y] for y in range(4) if (w, y) in hold]
            sets[w] = {"label": LABEL[w], "yearly": ret, "dd": dd, "trades": sum(got[w, y, 0][1] for y in range(4)),
                       "win": round(100 * sum(t[5] for t in trades[w]) / max(1, len(trades[w]))),
                       "years": [{"from": window(w, y, end)[0], "to": window(w, y, end)[1], "ret": round(100 * (got[w, y, 0][0][-1] - 1), 1)}
                                 for y in (3, 2, 1, 0)],
                       "hold": round(100 * (math.prod(hd) ** (1 / len(hd)) - 1), 1) if hd else None}
            v = sorted(yearly([got[w, y, k][0] for y in (3, 2, 1, 0)])[0] for k in range(1, len(versions)))
            sets[w]["nudged"] = {"made_money": sum(x > 0 for x in v), "of": len(v), "middle": round(statistics.median(v), 1),
                                 "worst": v[0], "best": v[-1]}
        tell("Comparing with random dates", 0.92)
        spot = spec["mode"] == "spot"
        lk = {w: ex.submit(luck, w, end, gran, trades[w], (.0255 if spot else 2 * (.0006 if w == "main" else .001) + .0004))
              for w in SETS if trades[w]}
        for w in SETS:
            sets[w]["beats_random"], sets[w]["random_middle"] = lk[w].result() if w in lk else (0.0, 0.0)
    out = {"tested": now, "to": end, "sets": sets, "bar": ROT.MIN_YEARLY_PCT}
    out.update(judge(sets))
    return out


def judge(sets):
    m, o, x = sets["main"], sets["old"], sets["other"]
    bar = ROT.MIN_YEARLY_PCT

    def pc(v):
        return "%+.1f%%" % v
    few = min(s["trades"] for s in sets.values())
    low = min(s["beats_random"] for s in sets.values())
    soft = [s for s in sets.values() if s["nudged"]["made_money"] < .9 * s["nudged"]["of"] or s["yearly"] <= 0
            or s["nudged"]["middle"] < s["yearly"] * 2 / 3]
    checks = [
        ("money", m["yearly"] >= bar, "Makes enough on the main coins", "%s a year after fees. It needs %+.0f%%." % (pc(m["yearly"]), bar)),
        ("old", o["yearly"] > 0, "Made money in older years", "%s a year in the four years before." % pc(o["yearly"])),
        ("other", x["yearly"] > 0, "Works on other coins", "%s a year on Litecoin, Chainlink and Avalanche." % pc(x["yearly"])),
        ("trades", few >= MIN_TRADES, "Enough trades to judge", "The smallest set has %d trades. It needs %d." % (few, MIN_TRADES)),
        ("luck", low >= 95, "Better than random dates",
         "The same trades on random days did worse %s of the time on the weakest set. It needs 95%%." % ("%.0f%%" % low)),
        ("sturdy", not soft, "Still works when the settings change",
         "Settings moved by up to 25%%: %s versions made money (main, older, other coins)." % ", ".join(
             "%d of %d" % (s["nudged"]["made_money"], s["nudged"]["of"]) for s in (m, o, x)))]
    checks = [{"key": k, "ok": bool(ok), "title": t, "text": s} for k, ok, t, s in checks]
    ok = {c["key"]: c["ok"] for c in checks}
    if all(ok.values()):
        v = "strong", "Passed every check. Next: 30 or more days on paper with the rules frozen."
    elif ok["money"] and ok["old"] and ok["other"] and ok["trades"]:
        v = "promising", "Made money on all three sets, but it could still be luck or lucky settings. Watch it on paper."
    else:
        v = "failed", "Didn't hold up. Good results on one set of prices are not enough."
    return {"checks": checks, "passed": sum(ok.values()), "of": len(checks), "verdict": v[0], "verdict_text": v[1]}


def report(name, r):
    out = ["", name, "=" * len(name), "%s  (%d of %d checks passed)" % (r["verdict_text"], r["passed"], r["of"]), ""]
    for w, s in r["sets"].items():
        out += ["%s" % s["label"],
                "  %+.1f%% a year after fees, worst drop %.1f%%, %d trades, %d%% winners. Just holding: %s a year"
                % (s["yearly"], s["dd"], s["trades"], s["win"], "%+.1f%%" % s["hold"] if s["hold"] is not None else "unknown"),
                "  Year by year, oldest first: " + ", ".join("%+.1f%%" % y["ret"] for y in s["years"])]
    out += [""] + ["%s %s: %s" % ("PASS" if c["ok"] else "FAIL", c["title"], c["text"]) for c in r["checks"]]
    return "\n".join(out + ["", "Past results do not promise future ones. Paper only."])


# ------------------------------------------------------------------ tests asked for from the phone
def _dir(state):
    d = os.path.join(state, "fair")
    os.makedirs(d, exist_ok=True)
    return d


def _path(state, i):
    if not re.fullmatch(r"(imp|pb)_[a-z0-9_]{1,60}", i or ""):
        raise ValueError("unknown strategy")
    return os.path.join(_dir(state), i + ".json")


def _write(state, rec):
    PA._write_whole(_path(state, rec["id"]), rec)


def listing(state):
    out = []
    for n in os.listdir(_dir(state)):
        if n.endswith(".json"):
            try:
                with open(os.path.join(_dir(state), n), encoding="utf-8") as f:
                    out.append(json.load(f))
            except (OSError, ValueError):
                continue
    busy = _alive(os.path.join(_dir(state), "running.lock"))
    for r in out:  # the computer was switched off in the middle of a test
        if r["status"] in ("queued", "running") and not busy and time.time() - r.get("touched", 0) > 120:
            r.update(status="error", error="The test was interrupted. Tap to run it again.")
    return {"tests": sorted(out, key=lambda r: -r.get("asked", 0))}


def spec_of(state, i):
    """A strategy to test, by import id or account id."""
    if i.startswith("imp_"):
        from . import imports as IM
        c = IM.load(state, i)["spec"]
        return {k: c[k] for k in ("name", "cls", "params", "cadence", "mode")}
    b = next((b for b in PA.roster(state) if b["id"] == i), None)
    if not b or b["cls"].id == "manual":
        raise ValueError("unknown strategy")
    return {"name": b["name"], "cls": b["cls"].id, "params": b.get("params") or {}, "cadence": b["cadence"], "mode": b["mode"]}


def ask(state, i, spawn=True):
    p, s = _path(state, i), spec_of(state, i)
    if os.path.exists(p) and any(r["id"] == i and r["status"] in ("queued", "running") for r in listing(state)["tests"]):
        return {"ok": True}
    now = int(time.time())
    _write(state, {"id": i, "name": s["name"], "status": "queued", "asked": now, "touched": now, "step": "Waiting its turn", "share": 0})
    if spawn and not _alive(os.path.join(_dir(state), "running.lock")):
        flags = 0x08004000 if os.name == "nt" else 0  # no window, below-normal priority
        subprocess.Popen([sys.executable, "-m", "tradedesk", "fairtest", "--state", os.path.abspath(state)], cwd=PA.ROOT,
                         creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"ok": True}


def _alive(lock):
    return os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 600


def work(state, log=print):
    lock = os.path.join(_dir(state), "running.lock")
    if _alive(lock):
        return
    try:
        while True:
            with open(lock, "w") as f:
                f.write(str(os.getpid()))
            q = [r for r in listing(state)["tests"] if r["status"] == "queued"]
            if not q:
                break
            rec, last = q[-1], [0.0]
            rec["status"] = "running"

            def tell(text, share):
                if time.time() - last[0] > 1:
                    last[0] = time.time()
                    os.utime(lock)
                    rec.update(step=text, share=round(share, 3), touched=int(last[0]))
                    _write(state, rec)
            try:
                tell("Starting", 0)
                rec.update(result=run(spec_of(state, rec["id"]), tell=tell), status="done", step="", share=1, error=None)
                log("%s: %s" % (rec["name"], rec["result"]["verdict"]))
            except Exception as e:
                rec.update(status="error", error="The test could not finish: %s" % str(e)[:200])
                log("%s: %s" % (rec["name"], e))
            rec["touched"] = int(time.time())
            _write(state, rec)
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def main(state, file=None):
    if not file:
        return work(state)
    from . import imports as IM
    with open(file, encoding="utf-8-sig") as f:
        todo = [IM.check(s) for s in IM._specs(json.load(f))]
    for c in todo:
        seen = [""]

        def tell(text, share):
            if text.split(":")[0] != seen[0]:
                seen[0] = text.split(":")[0]
                print("  %s..." % seen[0], file=sys.stderr, flush=True)
        print(report(c["name"], run(c, tell=tell)), flush=True)
