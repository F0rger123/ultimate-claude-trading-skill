"""The phone kit: a whole paper desk on someone's own computer from one command, with a page for their phone.

  python -m tradedesk kit

The first run makes a private folder (~/TradingKit), a random key, a $50,000 pretend account split over our five
steadiest strategies, and a 60-day replay on real prices so the page is not empty. Every run then keeps the paper
accounts up to date and serves the page on this computer. With Tailscale the owner's phone can open it too.

Paper only. The kit never imports the broker code, ignores the live switch and holds no exchange keys.
"""
import json
import os
import secrets
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

from . import data as D
from . import paper as PA
from . import risk as RK

PORT, REPLAY_DAYS = 8788, 60
HOME = os.path.join(os.path.expanduser("~"), "TradingKit")
SLOW_DAYS, FAST_DAYS = 900, 765  # two test years plus warm-up
DATA = os.path.join(PA.ROOT, "data")
SPOTS = [D.PERPS[s]["spot"] for s in PA.SYMS]
MAIN = "pb_best_five"


def is_kit(state):
    return os.path.exists(os.path.join(state, "kit.json"))


def info(state):
    try:
        with open(os.path.join(state, "kit.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _put(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    PA._write_whole(path, obj)


def library():
    with open(os.path.join(os.path.dirname(__file__), "kit_strategies.json"), encoding="utf-8") as f:
        return json.load(f)


def _spec(b, now):
    note = b["about"] + " " + (b.get("honest") or "Long tests with fees, a year: %+.0f%% on the main coins, %+.0f%% in older years, "
                               "%+.0f%% on other coins." % (b["tests"]["main"], b["tests"]["old"], b["tests"]["other"]))
    out = dict({k: b[k] for k in ("id", "name", "cls", "params", "cadence", "mode", "equity")}, added=now, note=note,
               category="From the kit", protected=True)
    if b["cls"] == "rules":
        from . import rules as RU
        d = RU.describe(RU.validate(b["params"]["rules"], 3600 if b["cadence"] == "slow" else 300))
        out["explain"] = dict(d, summary=b["about"], why="A quiet market that breaks out often keeps going for a while.",
                              struggles="Sideways weeks: the breaks fail and small losses add up.", source="The desk's own research")
    return out


def token(state):
    with open(os.path.join(state, "api-token.txt"), encoding="utf-8") as f:
        return f.read().strip()


def setup(state, now=None):
    """Make the folder once. A second call changes nothing, so results and the key survive restarts and updates."""
    if is_kit(state):
        return False
    if os.path.isdir(state) and os.listdir(state):
        raise SystemExit("%s already holds something else. Pick an empty folder with --state." % state)
    now = int(now or time.time())
    os.makedirs(state, exist_ok=True)
    p = os.path.join(state, "api-token.txt")
    with open(os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(secrets.token_urlsafe(24))
    RK.save_rules(os.path.join(state, "rules.json"), {"risk_pct": 0.01, "live_enabled": False})
    first = now - now % 86400 - REPLAY_DAYS * 86400
    _put(os.path.join(state, "paper", "start.json"), {"start": first, "backfill_v": 1})
    best = [b for b in library() if b["best"]]
    PA.save_roster(state, [_spec(b, now) for b in best])
    parts = [b["id"] for b in best]
    text = {"entry": "Each strategy gets $10,000 and takes its own trades.", "exit": "Each strategy closes its own trades by its own rules.",
            "stop": "Each trade risks about 1% of that strategy's share.", "source": "The desk's own research"}
    _put(os.path.join(state, "paper", "combos.json"), [
        {"id": MAIN, "name": "Best five", "equity": 50000, "parts": parts, "added": now, "main": True,
         "note": "$50,000 of pretend money, split evenly over the five strategies that made money on all three long tests.",
         "explain": dict(text, summary="Five slower trend strategies share one budget. They follow prices that break out and keep going.",
                         why="With fees they made about 31%, 28% and 5% a year on three sets of prices.",
                         struggles="Sideways markets. The five often lose together; the worst drop in the tests was 29%.")},
        {"id": "pb_best_five_market", "name": "Best five + market direction", "equity": 50000, "parts": parts, "added": now,
         "market_days": 30, "note": "The same five, but trades against the market's last 30 days are skipped.",
         "explain": dict(text, summary="The same five strategies, but no trade goes against the whole market.",
                         why="With fees it made about 29%, 27% and 10% a year, with smaller worst drops.",
                         struggles="Turning points: the 30-day reading changes late.")}])
    _put(os.path.join(state, "kit.json"), {"made": now, "replay_from": first})
    return True


# ------------------------------------------------------------------ strategies on and off
def shelf(state):
    on, soon = {b["id"] for b in PA.roster(state)}, info(state).get("waiting", [])
    return [{k: b.get(k) for k in ("id", "name", "about", "honest", "tests", "cadence", "best")} |
            {"running": b["id"] in on, "waiting": b["id"] in soon} for b in library()]


_WAIT = threading.Lock()


def _waiting(state, change):
    """Strategies turned on before their 5-minute prices are here. They join the desk once those are downloaded, so the
    totals never miss a share in between."""
    with _WAIT:
        k = info(state)
        k["waiting"] = change(k.get("waiting", []))
        _put(os.path.join(state, "kit.json"), k)


def _fast_ready():
    return all(os.path.exists(D.cache_path(DATA, s, 300)) for s in SPOTS)


def add(state, i, now=None):
    b = next((b for b in library() if b["id"] == i), None)
    if not b:
        raise ValueError("unknown strategy")
    run = PA.roster(state)
    if any(x["id"] == i for x in run):
        raise ValueError("already running")
    if b["cadence"] == "fast" and not _fast_ready():
        _waiting(state, lambda w: w + [i] if i not in w else w)
        return {"ok": True, "waiting": True}
    old = os.path.join(state, "paper", "retired", i + ".json")
    if os.path.exists(old):
        os.remove(old)  # it starts again under the same name
    PA.save_roster(state, run + [_spec(b, int(now or time.time()))])
    return {"ok": True, "account": i}


def stop(state, i):
    run = PA.roster(state)
    if i in info(state).get("waiting", []):
        _waiting(state, lambda w: [x for x in w if x != i])
        return {"ok": True}
    if not any(b["id"] == i for b in run):
        raise ValueError("unknown account")
    if i in {b["id"] for b in library() if b["best"]}:
        raise ValueError("this one is part of Best five, so it stays on")
    if len(run) < 2:
        raise ValueError("keep at least one strategy running")
    PA.save_roster(state, [b for b in run if b["id"] != i])
    if PA.load_book(state, i):
        PA.retire(state, i, "Stopped by the owner")
    _forget_import(state, i)
    return {"ok": True}


def _forget_import(state, i):
    """An imported strategy that was stopped can be started again from the Lab."""
    from . import imports as IM
    for r in IM.listing(state)["imports"]:
        if r.get("account") == i and r.get("status") == "started":
            r["status"] = "passed"
            IM._save(state, r)


# ------------------------------------------------------------------ the loop that keeps the accounts up to date
class Keeper(threading.Thread):
    def __init__(self, state, log=print):
        super().__init__(daemon=True)
        self.state, self.log, self.quit = state, log, threading.Event()
        self.note, self.error, self.fast_job = "Starting", None, None

    def _prices(self, gran, days, what):
        def tell(share):
            self.note = "Downloading %s prices: %d%%" % (what, min(99, 100 * share))
        D.ensure(DATA, SPOTS, gran, days, log=tell)

    def _fast(self):
        try:
            self._prices(300, FAST_DAYS, "5-minute")
            self.note = ""
        except Exception as e:
            self.error = "Could not download prices (%s). Trying again soon." % str(e)[:120]

    def run(self):
        from .journal import Journal
        j, hour, five, seen = Journal(os.path.join(self.state, "journal.sqlite")), 0, 0, None
        roster = os.path.join(self.state, "paper", "roster.json")
        while not self.quit.is_set():
            try:
                t = int(time.time())
                soon = info(self.state).get("waiting", [])
                if soon and _fast_ready():
                    for i in soon:
                        if i not in {b["id"] for b in PA.roster(self.state)}:
                            add(self.state, i)
                    _waiting(self.state, lambda w: [x for x in w if x not in soon])
                    soon = []
                changed = os.path.getmtime(roster) != seen
                fast = bool(soon) or any(b["cadence"] == "fast" for b in PA.roster(self.state))
                if changed or (hour != t - t % 3600 and t % 3600 >= 120):
                    mark = os.path.getmtime(roster)
                    self._prices(3600, SLOW_DAYS, "hourly")
                    self.note = "Working out the trades" if changed else ""
                    PA.update(self.state, j, RK.load_rules(os.path.join(self.state, "rules.json")), cadence="slow")
                    hour, seen, self.error = t - t % 3600, mark, None
                    five = 0 if changed else five
                    self.note = ""
                if fast and _fast_ready():
                    if five != t - t % 300 and (five == 0 or t % 300 >= 60):
                        PA.update(self.state, j, RK.load_rules(os.path.join(self.state, "rules.json")), cadence="fast")
                        five, self.error, self.note = t - t % 300, None, ""
                elif fast and not (self.fast_job and self.fast_job.is_alive()):
                    self.fast_job = threading.Thread(target=self._fast, daemon=True)
                    self.fast_job.start()
            except Exception as e:  # no internet, or the computer just woke up: say so and try again
                self.error, self.note = "Update failed, trying again (%s)" % str(e)[:140], ""
                self.quit.wait(20)
            self.quit.wait(5)

    def status(self):
        return {"busy": self.note, "error": self.error}


# ------------------------------------------------------------------ the phone link
def _tailscale():
    for p in (shutil.which("tailscale"), r"C:\Program Files\Tailscale\tailscale.exe", "/Applications/Tailscale.app/Contents/MacOS/Tailscale"):
        if p and os.path.exists(p):
            return p
    return None


def _run(cmd, secs):
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=secs, text=True, encoding="utf-8", errors="replace")
        return r.returncode, r.stdout
    except subprocess.TimeoutExpired as e:
        out = e.stdout or b""
        return 1, out.decode("utf-8", "replace") if isinstance(out, bytes) else out
    except OSError as e:
        return 1, str(e)


def phone_link(port):
    """(address or None, what to do next). Shares the page with the owner's own Tailscale devices only."""
    ts = _tailscale()
    if not ts:
        return None, "Install Tailscale (free) from tailscale.com/download on this computer and on your phone, sign in to both with the same account, then start the kit again."
    code, out = _run([ts, "status", "--json"], 15)
    try:
        me = json.loads(out[out.index("{"):])
    except ValueError:
        me = {}
    if code or me.get("BackendState") != "Running":
        return None, "Tailscale is installed but not signed in. Open it, sign in, then start the kit again."
    name = (me.get("Self") or {}).get("DNSName", "").rstrip(".")
    code, out = _run([ts, "serve", "--bg", "--http=%d" % port, "http://127.0.0.1:%d" % port], 20)
    if code:
        link = next((w for w in out.split() if w.startswith("https://login.tailscale.com/")), None)
        return None, ("Tailscale needs one click: open %s, turn on Serve, then start the kit again." % link) if link else \
            "Tailscale could not share the page: %s" % " ".join(out.split())[:200]
    return "http://%s:%d" % (name, port), ""


def phone_view(state):
    from . import qr
    k = info(state)
    if not k.get("phone"):
        return {"link": None, "help": k.get("phone_help", "Start the kit again to set up the phone link.")}
    link = "%s/#k=%s" % (k["phone"], token(state))
    return {"link": link, "qr": ["".join(map(str, r)) for r in qr.matrix(link)]}


# ------------------------------------------------------------------ start
def _internet():
    try:
        urllib.request.urlopen(urllib.request.Request("https://api.exchange.coinbase.com/products/BTC-USD", headers={"User-Agent": D.UA}), timeout=20).close()
        return None
    except urllib.error.URLError as e:
        if isinstance(e.reason, ssl.SSLError):
            return ("Python on this Mac can't check secure sites yet. In Finder open Applications, then the Python folder, and double-click "
                    "\"Install Certificates.command\". Then start the kit again.")
        return "Can't reach Coinbase for prices (%s). Check the internet connection, then start the kit again." % e.reason
    except OSError as e:
        return "Can't reach Coinbase for prices (%s). Check the internet connection, then start the kit again." % e


def _answers(port):
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/health" % port, timeout=2).close()
        return True
    except urllib.error.HTTPError:
        return True
    except OSError:
        return False


def _stay_awake():
    """Ask the computer not to fall asleep while the kit runs. Closing a laptop's lid still puts it to sleep."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    elif sys.platform == "darwin":
        subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])


def main(state=None, port=None, phone=True, browser=True):
    from .server import make_handler, Api
    from http.server import ThreadingHTTPServer
    if sys.version_info < (3, 10):
        raise SystemExit("The kit needs Python 3.10 or newer. Get it from python.org/downloads.")
    state, port = os.path.abspath(state or HOME), port or PORT
    if _answers(port):
        raise SystemExit("Something already runs on port %d. If it is the kit, it is already on. Otherwise add --port 8790." % port)
    bad = _internet()
    if bad:
        raise SystemExit(bad)
    print("Made your private folder: %s" % state if setup(state) else "Using your folder: %s" % state)
    k = info(state)
    if phone:
        k["phone"], k["phone_help"] = phone_link(port)
        _put(os.path.join(state, "kit.json"), k)
    keeper = Keeper(state)
    api = Api(state, keeper)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(api, token(state)))
    keeper.start()
    try:
        _stay_awake()
    except Exception:
        pass
    here = "http://127.0.0.1:%d/#k=%s" % (port, token(state))
    print("\nYour paper desk is on. Pretend money only.\n")
    if browser and webbrowser.open(here + "&s=phone"):
        print("The page just opened in your browser. It shows the code to scan with your phone.")
    else:
        print("Open the page: http://127.0.0.1:%d and paste the key from %s" % (port, os.path.join(state, "api-token.txt")))
    if phone and not k.get("phone"):
        print("\nPhone: " + k["phone_help"])
    print("\nKeep this window open. Press Ctrl+C to stop. After a break it catches up by itself.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Stopped. Start it again any time with the same command.")
    keeper.quit.set()
    return 0
