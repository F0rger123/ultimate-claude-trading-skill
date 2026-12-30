"""Phone API. Standard library HTTP server with a bearer token.

Run: TRADEDESK_API_TOKEN=<long random string> python -m tradedesk serve --host <tailscale ip>
Bind it to your Tailscale address (100.x.y.z), not 0.0.0.0, so only your own devices reach it.
"""
import calendar
import hmac
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import ladder as L
from . import risk as R
from . import paper as PAPER
from . import strategies as S
from .journal import Journal

LIVE_CONFIRM = "I understand real money is at risk"


class Api:
    def __init__(self, state_dir, keeper=None):
        self.dir = state_dir
        self.keeper = keeper  # the phone kit's update loop (tradedesk/kit.py), or None on a normal desk
        self.j = Journal(os.path.join(state_dir, "journal.sqlite"))
        self.rules_path = os.path.join(state_dir, "rules.json")

    def mode(self, rules):
        return "live" if rules["live_enabled"] and os.environ.get("TRADEDESK_LIVE") == "1" else "paper"

    def _account(self, q):
        """A paper account (book) selected in the app, or None for 'All accounts'."""
        a = (q.get("account") or [""])[0]
        return PAPER.load_book(self.dir, a) if a else None

    def accounts(self, q):
        rules = R.load_rules(self.rules_path)
        ps = PAPER.load_summary(self.dir) or {}
        return {"total_start": ps.get("total_start"), "total_equity": ps.get("total_equity"),
                "kill_switch": rules["kill_switch"], "accounts": PAPER.accounts(self.dir),
                # shown apart: their trades are already counted in the accounts above
                "combos": PAPER.accounts(self.dir, PAPER.CB.specs(self.dir))}

    def rotation(self, q):
        from . import rotation as ROT
        return ROT.summary(self.dir)

    def summary(self, q):
        rules = R.load_rules(self.rules_path)
        bk = self._account(q)
        if bk:
            return PAPER.account_summary(bk, rules["kill_switch"])
        mode = self.mode(rules)
        closed = self.j.closed_trades(mode)
        pnl = sum(t["pnl_usd"] or 0 for t in closed)
        start = rules["paper_equity_usd"]
        now = int(time.time())
        today, _ = self.j.realized_since(mode, now - now % 86400)
        wins = [t for t in closed if (t["pnl_usd"] or 0) > 0]
        gw = sum(t["pnl_usd"] for t in wins)
        gl = -sum(t["pnl_usd"] or 0 for t in closed if (t["pnl_usd"] or 0) <= 0)
        curve = [r["equity"] for r in self.j.equity_curve(mode)]
        peak, mdd = (curve[0] if curve else start), 0.0
        for e in curve:
            peak = max(peak, e)
            mdd = max(mdd, (peak - e) / peak if peak else 0)
        lad = L.Ladder(os.path.join(self.dir, "ladder.json"))
        running = sum(1 for v in lad.d.values() if v.get("stage") in ("shadow", "forward", "paper", "small_live", "scaled"))
        ps = PAPER.load_summary(self.dir) if mode == "paper" else None
        balance = start + pnl
        if ps:
            start, balance = ps["total_start"], ps["total_equity"]
            pnl = balance - start
            day0 = now - now % 86400
            prior = [r["equity"] for r in self.j.q("SELECT equity FROM equity WHERE mode='paper' AND t<? ORDER BY t DESC LIMIT 1", (day0,))]
            today = balance - prior[0] if prior else pnl
        return {"mode": mode, "balance": balance, "pnl_all": pnl, "pnl_all_pct": pnl / start if start else 0,
                "pnl_today": today, "win_rate": len(wins) / len(closed) if closed else None,
                "profit_factor": (gw / gl) if gl > 0 else None, "max_drawdown": mdd,
                "open_trades": self.trades({"status": ["open"]})["trades"], "strategies_running": running,
                "kill_switch": rules["kill_switch"], "events": self.j.events(10)}

    def trades(self, q):
        status = (q.get("status") or ["closed"])[0]
        bk = self._account(q)
        if bk:
            return {"mode": "paper", "status": status, "trades": PAPER.account_trades(bk, status)}
        rules = R.load_rules(self.rules_path)
        mode = (q.get("mode") or [self.mode(rules)])[0]
        rows = self.j.open_trades(mode) if status == "open" else self.j.closed_trades(mode, limit=200)
        names = {s.id: s.name for s in S.ALL}
        names.update(PAPER.names(self.dir))
        for r in rows:
            r["strategy_name"] = names.get(r["strategy"], r["strategy"])
            r.pop("feat", None)
        return {"mode": mode, "status": status, "trades": rows}

    def equity(self, q):
        rules = R.load_rules(self.rules_path)
        mode = self.mode(rules)
        rng = (q.get("range") or ["1M"])[0]
        secs = {"1D": 86400, "1W": 7 * 86400, "1M": 30 * 86400, "ALL": 10 ** 10}.get(rng.upper(), 30 * 86400)
        bk = self._account(q)
        if bk:
            return {"mode": "paper", "range": rng, "points": PAPER.account_equity(bk, secs)}
        pts = self.j.equity_curve(mode, int(time.time()) - secs)
        step = max(1, len(pts) // 200)
        return {"mode": mode, "range": rng, "points": pts[::step] + (pts[-1:] if pts and len(pts) % step else [])}

    def account(self, q):
        a = (q.get("account") or [""])[0]
        d = PAPER.account_detail(self.dir, a)
        if d is None:
            raise ValueError("unknown account")
        return d

    def charts(self, q):
        """Every chart in one reply, so the phone can switch account and range without waiting:
        {"all": {"1D": [...], ...}, "<account id>": {...}}, plus the all-accounts projection."""
        out = {"all": {r: self.equity({"range": [r]})["points"] for r in PAPER.RANGES}}
        proj = {"per_day": 0.0, "month": 0.0, "year": 0.0}
        start = 0.0
        for b in PAPER.roster(self.dir):
            bk = PAPER.load_book(self.dir, b["id"])
            if not bk:
                continue
            out[b["id"]] = {r: PAPER.account_equity(bk, s, 150) for r, s in PAPER.RANGES.items()}
            p = PAPER.projection(bk)
            start += bk["start_equity"]
            for k in proj:
                proj[k] += p[k]
        for b in PAPER.CB.specs(self.dir):
            bk = PAPER.load_book(self.dir, b["id"])
            if bk:
                out[b["id"]] = {r: PAPER.account_equity(bk, s, 150) for r, s in PAPER.RANGES.items()}
        if start:
            proj.update(month_pct=proj["month"] / start, year_pct=proj["year"] / start)
        return {"charts": out, "projection": proj}

    def calendar(self, q):
        rules = R.load_rules(self.rules_path)
        mode = self.mode(rules)
        ym = (q.get("month") or [time.strftime("%Y-%m", time.gmtime())])[0]
        y, m = int(ym[:4]), int(ym[5:7])
        a = calendar.timegm((y, m, 1, 0, 0, 0))
        b = calendar.timegm((y + (m == 12), m % 12 + 1, 1, 0, 0, 0))
        days = {}
        bk = self._account(q)
        src = ([{"t1": x["t1"], "pnl_usd": x["pnl"], "strategy": x["sym"]} for x in bk["trades"] if a <= x["t1"] < b]
               if bk else self.j.q("SELECT t1, pnl_usd, strategy FROM trades WHERE mode=? AND status='closed' AND t1>=? "
                                   "AND t1<?", (mode, a, b)))
        for t in src:
            d = time.gmtime(t["t1"]).tm_mday
            e = days.setdefault(d, {"day": d, "pnl": 0.0, "trades": 0, "wins": 0, "by": {}})
            e["pnl"] += t["pnl_usd"] or 0
            e["trades"] += 1
            e["wins"] += 1 if (t["pnl_usd"] or 0) > 0 else 0
            e["by"][t["strategy"]] = e["by"].get(t["strategy"], 0) + (t["pnl_usd"] or 0)
        names = PAPER.names(self.dir)
        out = []
        for d in sorted(days):
            e = days[d]
            e["best"] = max(e["by"], key=e["by"].get) if e["by"] else None
            e["best"] = names.get(e["best"], e["best"])
            e.pop("by")
            out.append(e)
        return {"mode": mode, "month": ym, "first_weekday": calendar.weekday(y, m, 1),
                "days_in_month": calendar.monthrange(y, m)[1], "days": out}

    def strategies(self, q):
        lad = L.Ladder(os.path.join(self.dir, "ladder.json"))
        out = []
        ps = PAPER.load_summary(self.dir)
        for b in (ps or {}).get("books", []):
            out.append({"id": b["id"], "symbol": "BTC/ETH/SOL", "name": b["name"], "family": b["mode"],
                        "stage": "paper", "stage_index": 2, "backtest": b.get("backtest"),
                        "tracked_trades": b["closed"] + len(b["open"]), "tracked_pnl": b["pnl"],
                        "history": [], "params": b.get("params")})
        for cls in S.ALL:
            for k, v in sorted(lad.d.items()):
                sid, sym = k.split(":")
                if sid != cls.id:
                    continue
                live = self.j.q("SELECT COUNT(*) AS n, COALESCE(SUM(pnl_usd),0) AS p FROM trades WHERE strategy=? "
                                "AND symbol=? AND status='closed' AND mode IN ('forward','paper','live')", (sid, sym))[0]
                out.append({"id": sid, "symbol": sym, "name": cls.name, "family": cls.family,
                            "stage": v.get("stage"), "stage_index": L.STAGES.index(v["stage"]) if v.get("stage") in L.STAGES else 0,
                            "backtest": v.get("backtest"), "tracked_trades": live["n"], "tracked_pnl": live["p"],
                            "history": v.get("history", [])[-5:]})
        return {"stages": L.STAGES, "gates": L.GATES, "strategies": out}

    def alerts(self, q):
        from . import alerts as AL
        try:
            after = int((q.get("after") or ["0"])[0])
        except ValueError:
            after = 0
        return AL.since(self.dir, after)

    def weekly(self, q):
        """A finished week by key ("2026-W49"), or the list of weeks, the latest one and this week so far."""
        from . import alerts as AL
        wk = (q.get("week") or [""])[0]
        if wk:
            r = AL.weekly_load(self.dir, wk)
            if r is None:
                raise ValueError("no summary for that week")
            return r
        weeks = AL.weekly_list(self.dir)
        return {"weeks": weeks, "latest": AL.weekly_load(self.dir, weeks[0]) if weeks else None,
                "so_far": AL.week_so_far(self.dir)}

    def trade_chart(self, q):
        from . import livechart as LC
        g = lambda k: (q.get(k) or [""])[0]  # noqa: E731
        return LC.trade_chart(self.dir, g("account"), g("sym"), int(g("t0") or 0))

    def signals(self, q):
        from . import livechart as LC
        g = lambda k: (q.get(k) or [""])[0]  # noqa: E731
        return LC.signal_chart(self.dir, g("account") or "all", g("sym") or "BTC", int(g("gran") or 300),
                               int(g("end") or 0) or None)

    def price(self, q):
        from . import livechart as LC
        sym = (q.get("sym") or [""])[0]
        return {"sym": sym, "price": LC.price(sym), "t": int(time.time())}

    # ---- imported strategies (paper only; starting one needs the owner's tap on the phone)
    def imports(self, q):
        from . import imports as IM
        return IM.listing(self.dir)

    def catalog(self, q):
        from . import imports as IM
        return IM.catalog()

    def post_import(self, body):
        from . import imports as IM
        try:
            return 200, IM.submit(self.dir, body.get("payload", body))
        except ValueError as e:
            return 400, {"error": str(e)}

    def post_import_action(self, body, action):
        from . import imports as IM
        try:
            iid = str(body.get("id", ""))
            if action == "start":
                out = IM.start(self.dir, iid)
                self.journal_event("info", "Owner started imported strategy %s as paper account %s" % (iid, out["account"]))
                return 200, out
            if action == "retest":
                rec = IM.load(self.dir, iid)
                if rec.get("status") in ("error", "failed"):
                    rec.update(status="queued", error=None)
                    IM._save(self.dir, rec)
                    IM._spawn(self.dir)
                return 200, {"ok": True}
            return 200, IM.remove(self.dir, iid)
        except ValueError as e:
            return 400, {"error": str(e)}

    # ---- the phone kit (tradedesk/kit.py) and the fair test (tradedesk/fairtest.py)
    def kit(self, q):
        from . import kit as K
        if not self.keeper:
            return {"kit": False}
        return dict(self.keeper.status(), kit=True, replay_from=K.info(self.dir).get("replay_from"), made=K.info(self.dir).get("made"),
                    shelf=K.shelf(self.dir), have_phone=bool(K.info(self.dir).get("phone")))

    def phone(self, q):
        from . import kit as K
        if not self.keeper:
            raise ValueError("not found")
        return K.phone_view(self.dir)

    def fair(self, q):
        from . import fairtest as FT
        return FT.listing(self.dir)

    def post_kit(self, body, action):
        from . import fairtest as FT
        from . import kit as K
        if not self.keeper:
            return 404, {"error": "not found"}
        i = str(body.get("id", ""))
        try:
            return 200, {"add": lambda: K.add(self.dir, i), "stop": lambda: K.stop(self.dir, i), "fair": lambda: FT.ask(self.dir, i)}[action]()
        except ValueError as e:
            return 400, {"error": str(e)}

    # ---- the owner's own paper trades (never a real order: see tradedesk/manual.py)
    def post_trade_close(self, body):
        from . import livechart as LC
        from . import manual as MAN
        book, sym = str(body.get("account", "")), str(body.get("sym", ""))
        bk = PAPER.load_book(self.dir, book)
        if bk and bk.get("parts"):
            return 400, {"error": "this account adds up several strategies, so its trades close by their own rules"}
        if bk and bk.get("own_rules_only"):
            return 400, {"error": "this account changes its coins once a day by its own rules, so its trades cannot be closed by hand"}
        if not bk or not any(x["sym"] == sym for x in bk.get("open", [])):
            return 400, {"error": "that trade is not open any more"}
        try:
            out = MAN.add_close(self.dir, book, sym, LC.price(sym))
        except ValueError as e:
            return 400, {"error": str(e)}
        self.journal_event("info", "Owner closed paper %s in %s at %.2f" % (sym, bk.get("name", book), out["px"]))
        return 200, dict(out, books_on=("5-minute" if bk.get("cadence") == "fast" else "hourly"))

    def post_trade_open(self, body):
        from . import livechart as LC
        from . import manual as MAN
        sym = str(body.get("sym", ""))
        try:
            side = int(body.get("side", 0))
        except (TypeError, ValueError):
            side = 0
        bk = PAPER.load_book(self.dir, MAN.MANUAL)
        if bk and any(x["sym"] == sym for x in bk.get("open", [])):
            return 400, {"error": "you already have a %s trade open; close it first" % sym}
        now = int(time.time())
        if any(o["sym"] == sym and o["t"] > now - 600 and (not bk or o["t"] >= bk.get("updated", 0))
               for o in MAN.load(self.dir)["orders"]):
            return 400, {"error": "a %s order is already on its way" % sym}
        try:
            o = MAN.add_order(self.dir, sym, side, body.get("stop_pct", 0), body.get("target_pct"), LC.price(sym), now)
        except (ValueError, TypeError) as e:
            return 400, {"error": str(e)}
        PAPER.ensure_manual(self.dir, now)
        self.journal_event("info", "Owner opened paper %s %s at %.2f (stop %.1f%%)"
                           % ("long" if side == 1 else "short", sym, o["px"], o["stop_pct"]))
        return 200, o

    def journal_event(self, kind, msg):
        try:
            from .journal import Journal
            Journal(os.path.join(self.dir, "journal.sqlite")).event(kind, msg)
        except Exception:
            pass

    def get_rules(self, q):
        r = R.load_rules(self.rules_path)
        r["exchange_max_leverage"] = R.EXCHANGE_MAX_LEV
        return r

    def post_rules(self, body):
        cur = R.load_rules(self.rules_path)
        new = dict(cur)
        new.update(body.get("rules", body))
        if self.keeper and new.get("live_enabled"):
            return 400, {"error": "this kit is paper only"}
        if new.get("live_enabled") and not cur["live_enabled"] and body.get("confirm") != LIVE_CONFIRM:
            return 400, {"error": "to unlock live, send confirm: '%s'" % LIVE_CONFIRM}
        R.save_rules(self.rules_path, new)
        self.j.event("info", "rules changed from the app")
        return 200, R.load_rules(self.rules_path)

    def kill(self, on):
        r = R.load_rules(self.rules_path)
        r["kill_switch"] = on
        R.save_rules(self.rules_path, r)
        self.j.event("warn" if on else "info", "kill switch %s from the app" % ("ON" if on else "off"))
        return 200, {"kill_switch": on}


_SEEN = {}
# The phone page. These files hold no data and no key, so they load without one; every /api call still needs it.
WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
PAGES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"),
         "/app.css": ("app.css", "text/css; charset=utf-8"), "/icon.png": ("icon.png", "image/png"),
         "/apple-touch-icon.png": ("icon.png", "image/png"), "/favicon.ico": ("icon.png", "image/png")}


def make_handler(api, token):
    routes = {"/api/summary": api.summary, "/api/trades": api.trades, "/api/equity": api.equity,
              "/api/calendar": api.calendar, "/api/strategies": api.strategies, "/api/rules": api.get_rules,
              "/api/accounts": api.accounts, "/api/rotation": api.rotation,
              "/api/charts": api.charts, "/api/account": api.account, "/api/alerts": api.alerts,
              "/api/weekly": api.weekly, "/api/trade_chart": api.trade_chart, "/api/price": api.price, "/api/signals": api.signals,
              "/api/imports": api.imports, "/api/catalog": api.catalog, "/api/kit": api.kit, "/api/phone": api.phone,
              "/api/fair": api.fair}

    class H(BaseHTTPRequestHandler):
        def _auth(self):
            got = self.headers.get("Authorization", "")
            return bool(token) and hmac.compare_digest(got.encode(), ("Bearer " + token).encode())

        def _seen(self):
            """Remember which phone last connected (device and time only; never the token), so the owner can
            check a new phone is set up. Stored in state/app/clients.json, at most once a minute per device."""
            try:
                ua = self.headers.get("User-Agent", "")[:160]
                who = self.headers.get("Tailscale-User-Login", "")[:80]
                ip = (self.headers.get("X-Forwarded-For", "") or self.client_address[0]).split(",")[0].strip()[:60]
                key = ua + "|" + ip
                now = int(time.time())
                if now - _SEEN.get(key, 0) < 60:
                    return
                _SEEN[key] = now
                p = os.path.join(api.dir, "app", "clients.json")
                d = {}
                if os.path.exists(p):
                    with open(p, encoding="utf-8") as f:
                        d = json.load(f)
                d[key] = {"device": ua, "from": ip, "user": who, "last": now, "first": d.get(key, {}).get("first", now)}
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "w", encoding="utf-8") as f:
                    json.dump(d, f, indent=1)
            except Exception:
                pass

        def _send(self, code, obj):
            b = json.dumps(obj, default=str).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def _page(self, name, kind):
            with open(os.path.join(WEB, name), "rb") as f:
                b = f.read()
            self.send_response(200)
            for k, v in (("Content-Type", kind), ("Content-Length", str(len(b))), ("Cache-Control", "no-cache"),
                         ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"),
                         ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                          "img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            u = urlparse(self.path)
            if u.path == "/health":
                return self._send(200, {"ok": True})
            if u.path in PAGES:
                return self._page(*PAGES[u.path])
            if not self._auth():
                return self._send(401, {"error": "bad token"})
            self._seen()
            if u.path == "/app/latest":  # in-app updater: version info published by desk/publish-app.ps1
                p = os.path.join(api.dir, "app", "latest.json")
                if not os.path.exists(p):
                    return self._send(404, {"error": "no app published"})
                with open(p, encoding="utf-8-sig") as f:  # PowerShell 5 writes a BOM
                    return self._send(200, json.load(f))
            if u.path == "/app/apk":
                p = os.path.join(api.dir, "app", "TradingDesk.apk")
                if not os.path.exists(p):
                    return self._send(404, {"error": "no app published"})
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.android.package-archive")
                self.send_header("Content-Length", str(os.path.getsize(p)))
                self.end_headers()
                with open(p, "rb") as f:
                    while True:
                        chunk = f.read(1 << 16)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                return
            fn = routes.get(u.path)
            if not fn:
                return self._send(404, {"error": "not found"})
            try:
                self._send(200, fn(parse_qs(u.query)))
            except ValueError as e:  # bad or unknown id from the phone: say what, keep the connection
                self._send(404, {"error": str(e)[:200]})
            except Exception as e:  # never drop the connection silently: the app shows "empty response"
                self._send(503, {"error": "desk busy, retrying (%s)" % e.__class__.__name__})

        def do_POST(self):
            u = urlparse(self.path)
            if not self._auth():
                return self._send(401, {"error": "bad token"})
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(min(n, 262144)) or b"{}")
            except ValueError:
                return self._send(400, {"error": "bad json"})
            if u.path == "/api/rules":
                return self._send(*api.post_rules(body))
            if u.path == "/api/kill":
                return self._send(*api.kill(True))
            if u.path == "/api/resume":
                return self._send(*api.kill(False))
            if u.path == "/api/import":
                return self._send(*api.post_import(body))
            if u.path == "/api/trade/close":
                return self._send(*api.post_trade_close(body))
            if u.path == "/api/trade/open":
                return self._send(*api.post_trade_open(body))
            if u.path in ("/api/kit/add", "/api/kit/stop", "/api/kit/fair"):
                return self._send(*api.post_kit(body, u.path.rsplit("/", 1)[1]))
            if u.path in ("/api/import/start", "/api/import/delete", "/api/import/retest"):
                return self._send(*api.post_import_action(body, u.path.rsplit("/", 1)[1]))
            self._send(404, {"error": "not found"})

        def log_message(self, fmt, *args):  # quiet; never log headers (token)
            pass

    return H


def serve(state_dir="state", host="127.0.0.1", port=8787, token_file=None):
    token = os.environ.get("TRADEDESK_API_TOKEN", "")
    if not token and token_file and os.path.exists(token_file):
        with open(token_file, encoding="utf-8") as f:
            token = f.read().strip()
    if len(token) < 24:
        raise SystemExit("set TRADEDESK_API_TOKEN (or --token-file) to a random string of 24+ characters first")
    httpd = ThreadingHTTPServer((host, port), make_handler(Api(state_dir), token))
    print("tradedesk API on http://%s:%d (token required)" % (host, port))
    httpd.serve_forever()
