"""Strategies imported from the phone: check them, test them over two years, start the good ones on paper.

Paper only. Nothing here touches money, live settings or risk rules.
1. Submit. The phone sends one or more strategy specs (JSON, see docs/IMPORT_FORMAT.md). Each is checked
   at once: an existing engine strategy with new settings ("base" + "params"), or a new strategy written
   as rules ("rules", tradedesk/rules.py). A bad spec is refused with a plain reason.
2. Test. A background process replays each one over the last two years with fees, the same way paper
   accounts run, on a $10,000 test account: last year and the year before.
3. Verdict. It passes only if it averages at least the S&P bar (rotation.MIN_YEARLY_PCT, 15% a year)
   over the two years. The owner's rule (2026-12-01): no strategy that makes about what the S&P does.
4. Start. Only the owner can start a passed import, from the phone. It joins the paper roster as its own
   account and the $50,000 paper budget splits one more way. Never real money.
"""
import json
import os
import re
import subprocess
import sys
import time

from . import data as D
from . import paper as PA
from . import portfolio as P
from . import rotation as ROT
from . import rules as RU

FORMAT = "tradedesk-strategy/1"
FILTERS = {"adx_min": (5, 60), "min_atr_frac": (0.0005, 0.05), "weekday_only": (0, 1), "trend_gate_h": (1, 24),
           "daily_fast_ema": (2, 100)}
MAX_PER_SUBMIT = 20
NOT_IMPORTABLE = {"basket", "rules", "manual"}
DAY = 86400
_ID = re.compile(r"^imp_[a-z0-9_]{1,60}$")


def _dir(state_dir):
    d = os.path.join(state_dir, "imports")
    os.makedirs(d, exist_ok=True)
    return d


def _path(state_dir, iid):
    if not _ID.match(iid or ""):
        raise ValueError("unknown import")
    return os.path.join(_dir(state_dir), iid + ".json")


def _save(state_dir, rec):
    p = _path(state_dir, rec["id"])
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1)
    os.replace(tmp, p)


def load(state_dir, iid):
    p = _path(state_dir, iid)
    if not os.path.exists(p):
        raise ValueError("unknown import")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def listing(state_dir):
    out = []
    for n in sorted(os.listdir(_dir(state_dir)), reverse=True):
        if n.endswith(".json"):
            try:
                with open(os.path.join(_dir(state_dir), n), encoding="utf-8") as f:
                    out.append(json.load(f))
            except (OSError, ValueError):
                continue
    out.sort(key=lambda r: -r.get("submitted", 0))
    return {"imports": out, "bar_pct": ROT.MIN_YEARLY_PCT, "format": FORMAT}


# ------------------------------------------------------------------ checking
def _num(v, name):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("%s must be a number" % name)
    return v


def check(spec):
    """One spec -> clean dict {name, cls, params, cadence, mode, explain}. Raises ValueError (plain words)."""
    if not isinstance(spec, dict):
        raise ValueError("each strategy must be a JSON object")
    name = str(spec.get("name") or "").strip()[:60]
    if not name:
        raise ValueError("every strategy needs a 'name'")
    cadence = spec.get("cadence", "fast")
    if cadence not in ("fast", "slow"):
        raise ValueError("cadence must be 'fast' (5-minute bars) or 'slow' (hourly bars)")
    mode = spec.get("mode", "perp")
    if mode not in ("perp", "spot"):
        raise ValueError("mode must be 'perp' (futures, can short) or 'spot' (buy only)")
    filters = spec.get("filters") or {}
    if not isinstance(filters, dict):
        raise ValueError("'filters' must be an object")
    params = {}
    for k, v in filters.items():
        if k not in FILTERS:
            raise ValueError("unknown filter '%s' (known: %s)" % (k, ", ".join(FILTERS)))
        lo, hi = FILTERS[k]
        if not lo <= _num(v, k) <= hi:
            raise ValueError("filter %s must be %s-%s" % (k, lo, hi))
        params[k] = v
    base = 300 if cadence == "fast" else 3600
    desc = str(spec.get("description") or "").strip()[:600]
    if spec.get("rules") is not None:
        if spec.get("base"):
            raise ValueError("give either 'base' or 'rules', not both")
        rules = RU.validate(spec["rules"], base)
        if mode == "spot" and rules.get("short"):
            raise ValueError("spot mode can only buy: remove the 'short' rules or use mode 'perp'")
        params["rules"] = rules
        cls_id = "rules"
        d = RU.describe(rules)
        explain = {"summary": desc or "Imported rule strategy.", "entry": d["entry"], "exit": d["exit"], "stop": d["stop"],
                   "why": str(spec.get("why") or "")[:600], "struggles": str(spec.get("struggles") or "")[:600],
                   "source": "Imported " + time.strftime("%b %d, %Y") + (" from " + str(spec["source"])[:120] if spec.get("source") else "")}
    else:
        cls_id = str(spec.get("base") or "")
        if cls_id not in PA.REGISTRY or cls_id in NOT_IMPORTABLE:
            raise ValueError("unknown base strategy '%s' (see the catalog in the app)" % cls_id)
        cls = PA.REGISTRY[cls_id]
        known = set(cls.defaults) | set(getattr(cls, "grid", {}) or {}) | set(getattr(cls, "improve", {}) or {})
        for k, v in (spec.get("params") or {}).items():
            if k not in known:
                raise ValueError("%s has no setting '%s' (it has: %s)" % (cls_id, k, ", ".join(sorted(known)) or "none"))
            if isinstance(v, (dict, list)):
                raise ValueError("setting %s must be a single value" % k)
            params[k] = v
        explain = None
        if desc:
            from . import explain as EX
            explain = dict(EX.explain(cls), summary=desc)
    return {"name": name, "cls": cls_id, "params": params, "cadence": cadence, "mode": mode, "explain": explain,
            "description": desc}


def _specs(payload):
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError as e:
            raise ValueError("that is not valid JSON (%s)" % str(e)[:80])
    if isinstance(payload, dict) and isinstance(payload.get("strategies"), list):
        payload = payload["strategies"]
    if isinstance(payload, dict):
        payload = [payload]
    if not isinstance(payload, list) or not payload:
        raise ValueError("send one strategy object, a list of them, or {\"strategies\": [...]}")
    if len(payload) > MAX_PER_SUBMIT:
        raise ValueError("at most %d strategies at once" % MAX_PER_SUBMIT)
    return payload


def submit(state_dir, payload, now=None, spawn=True):
    """Check every spec; queue the good ones for testing. Returns {"added": [...], "refused": [...]}."""
    now = int(now or time.time())
    added, refused = [], []
    for k, raw in enumerate(_specs(payload)):
        try:
            c = check(raw)
        except ValueError as e:
            refused.append({"name": (raw.get("name") if isinstance(raw, dict) else None) or "strategy %d" % (k + 1),
                            "error": str(e)})
            continue
        slug = re.sub(r"[^a-z0-9]+", "_", c["name"].lower()).strip("_")[:30] or "strategy"
        iid = "imp_%s_%d_%d" % (slug, now, k)
        rec = {"id": iid, "name": c["name"], "submitted": now, "status": "queued", "spec": c, "raw": raw}
        _save(state_dir, rec)
        added.append({"id": iid, "name": c["name"]})
    if added and spawn:
        _spawn(state_dir)
    return {"added": added, "refused": refused}


def remove(state_dir, iid):
    rec = load(state_dir, iid)
    if rec.get("status") == "testing":
        raise ValueError("still testing; try again in a minute")
    os.remove(_path(state_dir, iid))
    return {"ok": True}


# ------------------------------------------------------------------ testing
def _spawn(state_dir):
    """Start the background tester unless one is already running (lock younger than 30 minutes)."""
    lock = os.path.join(_dir(state_dir), "tester.lock")
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 1800:
        return
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    subprocess.Popen([sys.executable, "-m", "tradedesk", "import-test", "--state", os.path.abspath(state_dir)],
                     cwd=PA.ROOT, creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _window(markets, book, params, a, z):
    cfg = PA._cfg(book)
    cfg.dd_policy = False
    r = P.run(markets, PA._variants(markets, book, params), cfg, start_t=a, end_t=z, close_at_end=True)
    cv, tr = r["curve"], r["trades"]
    if not cv:
        return {"ret": 0.0, "dd": 0.0, "n": 0, "win": 0, "fees": 0.0}
    pk, dd = book["equity"], 0.0
    for _, e in cv:
        pk = max(pk, e)
        dd = max(dd, (pk - e) / pk if pk else 0.0)
    w = [t for t in tr if t["pnl"] > 0]
    return {"ret": round(100 * (cv[-1][1] / book["equity"] - 1), 2), "dd": round(100 * dd, 1), "n": len(tr),
            "win": round(100 * len(w) / max(1, len(tr))), "fees": round(sum(t["fees"] for t in tr), 2)}


def test_one(c, markets, now):
    """Two-year test with fees. Returns the result dict with 'yearly' and 'passed'."""
    book = {"id": "imp_test", "cls": PA.REGISTRY[c["cls"]], "mode": c["mode"], "equity": 10000.0,
            "cadence": c["cadence"], "params": c["params"]}
    y1 = _window(markets, book, c["params"], now - 365 * DAY, now)
    y0 = _window(markets, book, c["params"], now - 730 * DAY, now - 365 * DAY)
    g = max(0.0, (1 + y1["ret"] / 100) * (1 + y0["ret"] / 100))
    yearly = round(100 * (g ** 0.5 - 1), 2)
    return {"y1": y1, "y0": y0, "yearly": yearly, "bar": ROT.MIN_YEARLY_PCT, "passed": yearly >= ROT.MIN_YEARLY_PCT,
            "tested": now}


def run_tests(state_dir, log=print, markets_for=None):
    """Test every queued import. Holds a lock so only one tester runs."""
    lock = os.path.join(_dir(state_dir), "tester.lock")
    with open(lock, "w") as f:
        f.write(str(os.getpid()))
    mk = {}
    try:
        while True:
            queued = [r for r in listing(state_dir)["imports"] if r.get("status") == "queued"]
            if not queued:
                break
            rec = queued[-1]  # oldest first
            rec["status"] = "testing"
            _save(state_dir, rec)
            os.utime(lock)
            now = int(time.time())
            c = rec["spec"]
            try:
                if not markets_for and os.path.exists(os.path.join(state_dir, "kit.json")):  # a new kit has no 5-minute prices yet
                    from . import kit as K
                    D.ensure(K.DATA, K.SPOTS, 300 if c["cadence"] == "fast" else 3600, K.FAST_DAYS if c["cadence"] == "fast" else K.SLOW_DAYS,
                             log=lambda share: os.utime(lock))
                if c["cadence"] not in mk:
                    mk[c["cadence"]] = markets_for(c["cadence"]) if markets_for else (
                        PA._markets(300, now, False, now - (730 + PA.FAST_WARMUP_DAYS) * DAY)[0] if c["cadence"] == "fast"
                        else PA._markets(3600, now, False, None)[0])
                res = test_one(c, mk[c["cadence"]], now)
                rec.update(status="passed" if res["passed"] else "failed", result=res)
                log("%s: %+.1f%% a year -> %s" % (rec["name"], res["yearly"], rec["status"]))
            except Exception as e:
                rec.update(status="error", error="The test could not run: %s" % str(e)[:200])
                log("%s: error %s" % (rec["name"], e))
            _save(state_dir, rec)
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


# ------------------------------------------------------------------ starting (owner only, from the phone)
def start(state_dir, iid, now=None):
    """Add a passed import to the paper roster. Called only when the owner taps Start on the phone."""
    now = int(now or time.time())
    rec = load(state_dir, iid)
    if rec.get("status") != "passed":
        raise ValueError("only a strategy that passed its 2-year test can start")
    c = rec["spec"]
    roster = PA.roster(state_dir)
    k = ROT.key(c["cls"], c["params"])
    if any(ROT.key(b["cls"].id, b.get("params") or {}) == k for b in roster):
        raise ValueError("an account with these exact rules is already running")
    taken = {b["id"] for b in roster} | {b["id"] for b in PA.retired_books(state_dir)}
    slug = re.sub(r"[^a-z0-9]+", "_", c["name"].lower()).strip("_")[:32] or "imported"
    bid, n = "pb_imp_%s" % slug, 2
    while bid in taken:
        bid, n = "pb_imp_%s_%d" % (slug, n), n + 1
    r = rec["result"]
    spec = {"id": bid, "name": c["name"], "cls": c["cls"], "mode": c["mode"], "equity": 10000.0, "cadence": c["cadence"],
            "params": c["params"], "category": "Imported", "added": now, "imported": iid,
            "note": "Imported %s. 2-year test with fees: %+.1f%% last year, %+.1f%% the year before (%+.1f%% a year). Paper only" % (
                time.strftime("%b %d", time.gmtime(now)), r["y1"]["ret"], r["y0"]["ret"], r["yearly"])}
    if c.get("explain"):
        spec["explain"] = c["explain"]
    raw = [dict(b, cls=b["cls"].id) for b in roster]
    PA.save_roster(state_dir, raw + [spec])
    rec.update(status="started", account=bid, started=now)
    _save(state_dir, rec)
    return {"ok": True, "account": bid}


# ------------------------------------------------------------------ catalog for the phone and for ChatGPT
def catalog():
    out = []
    fast = {c.id for c in ROT.FAST}
    for cid, cls in sorted(PA.REGISTRY.items()):
        if cid in NOT_IMPORTABLE:
            continue
        doc = (cls.__doc__ or "").strip().split("\n")[0]
        out.append({"id": cid, "name": cls.name, "family": getattr(cls, "family", ""),
                    "cadence": "fast" if cid in fast else "slow", "about": doc,
                    "defaults": {k: v for k, v in cls.defaults.items() if isinstance(v, (int, float, str, bool))},
                    "grid": {k: list(v) for k, v in (getattr(cls, "grid", {}) or {}).items()}})
    return {"format": FORMAT, "strategies": out, "filters": {k: list(v) for k, v in FILTERS.items()},
            "rules_help": RU.__doc__, "bar_pct": ROT.MIN_YEARLY_PCT}


# ------------------------------------------------------------------ long-term results of every running account
def refresh_longterm(state_dir, log=print, now=None):
    """Two-year results with fees for every account on the roster ($10k test, no drawdown brake), plus since the
    desk's first day. Written to paper/longterm.json for the account detail screen. Run weekly after the shake-up
    (audit 2026-12-21: the file had not been refreshed since Nov 27)."""
    now = int(now or time.time())
    path = os.path.join(state_dir, "paper", "longterm.json")
    try:
        with open(path, encoding="utf-8") as f:
            out = json.load(f)
    except (OSError, ValueError):
        out = {}
    st_path = os.path.join(state_dir, "paper", "start.json")
    with open(st_path, encoding="utf-8") as f:
        desk0 = json.load(f).get("start") or now
    mk = {}
    keep = {}
    for b in PA.roster(state_dir):
        if b["cls"].id == "manual":
            continue
        try:
            if b["cadence"] not in mk:
                mk[b["cadence"]] = (PA._markets(300, now, False, now - (730 + PA.FAST_WARMUP_DAYS) * DAY)[0]
                                    if b["cadence"] == "fast" else PA._markets(3600, now, False, None)[0])
            m = mk[b["cadence"]]
            book = dict(b, equity=10000.0)
            params = dict(b.get("params") or {})

            def lt(a, z):
                r = _window(m, book, params, a, z)
                return {"ret_pct": r["ret"], "dd_pct": r["dd"], "trades": r["n"], "win_pct": r["win"],
                        "fees_usd": round(r["fees"])}
            keep[b["id"]] = {"asof": now, "y1": lt(now - 365 * DAY, now), "y0": lt(now - 730 * DAY, now - 365 * DAY),
                             "since_start": lt(desk0, now)}
            log("%s: %+.1f%% last year, %+.1f%% the year before" % (b["id"], keep[b["id"]]["y1"]["ret_pct"],
                                                                   keep[b["id"]]["y0"]["ret_pct"]))
        except Exception as e:  # one account failing must not lose the others
            log("%s: long-term test failed: %s" % (b["id"], e))
            if b["id"] in out:
                keep[b["id"]] = out[b["id"]]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(keep, f)
    return keep


def spawn_longterm(state_dir):
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    subprocess.Popen([sys.executable, "-m", "tradedesk", "longterm", "--state", os.path.abspath(state_dir)],
                     cwd=PA.ROOT, creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
