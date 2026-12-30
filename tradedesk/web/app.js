"use strict";
/* The phone page. No outside code, no tracking: it only talks to the computer it was opened from. */
const $ = s => document.querySelector(s);
const S = { key: "", tab: "home", page: null, acct: null, range: "ALL", trades: "closed", month: null, day: null, draft: "", idea: "", note: null,
  form: { kind: "breakout", tf: "4h", dir: "both", stop: "3", name: "" }, d: {}, open: {} };
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const usd = (v, sign, big) => (v < -0.004 ? "−" : sign && v > 0.004 ? "+" : "") + "$" + Math.abs(v || 0).toLocaleString("en-US",
  { minimumFractionDigits: big ? 0 : 2, maximumFractionDigits: big ? 0 : 2 });
const pc = (v, dp = 1) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v || 0).toFixed(dp) + "%";
const tone = v => v > 0.004 ? "up" : v < -0.004 ? "down" : "";
const when = (t, o) => new Date(t * 1000).toLocaleString("en-US", o || { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const day = t => when(t, { month: "short", day: "numeric" });
const NAME = { BTC: "Bitcoin", ETH: "Ethereum", SOL: "Solana" };
const store = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private mode */ } } };

async function api(path, body) {
  let r;
  try {
    r = await fetch(path, { method: body ? "POST" : "GET", headers: { Authorization: "Bearer " + S.key }, body: body ? JSON.stringify(body) : undefined, cache: "no-store" });
  } catch { throw Object.assign(new Error("Can't reach your computer. Check that it is on and awake, the kit is running, and Tailscale is on for both devices."), { off: true }); }
  const j = await r.json().catch(() => ({}));
  if (r.status === 401) throw Object.assign(new Error("That key doesn't match."), { auth: true });
  if (!r.ok) throw new Error(j.error || "Something went wrong.");
  return j;
}

/* ---------------------------------------------------------------- data */
async function load() {
  if (!S.key) return draw();
  try {
    const [kit, ac] = await Promise.all([api("/api/kit"), api("/api/accounts")]);
    Object.assign(S.d, { kit, ac });
    const all = [...ac.combos, ...ac.accounts];
    if (S.acct === null || (S.acct && !all.some(a => a.id === S.acct))) S.acct = (all.find(a => a.main) || { id: "" }).id;
    const q = "account=" + encodeURIComponent(S.acct);
    const [sum, ch, tr, op, cal, im, fair] = await Promise.all([api("/api/summary?" + q), api("/api/charts"), api("/api/trades?status=closed&" + q),
      api("/api/trades?status=open&" + q), api("/api/calendar?" + q + (S.month ? "&month=" + S.month : "")), api("/api/imports"), api("/api/fair")]);
    Object.assign(S.d, { sum, charts: ch.charts, closed: tr.trades, opened: op.trades, cal, imports: im, fair: fair.tests });
    S.month = cal.month; S.err = null; S.at = Date.now();
  } catch (e) {
    if (e.auth) { S.key = ""; S.bad = true; }
    S.err = e.message;
  }
  draw();
}
let timer;
function tick() {
  clearTimeout(timer);
  const k = S.d.kit || {}, busy = (S.d.fair || []).some(f => f.status === "queued" || f.status === "running") ||
    (S.d.imports?.imports || []).some(i => i.status === "queued" || i.status === "testing") || k.busy || (S.d.ac && !S.d.ac.combos.length && !S.d.ac.accounts.length);
  timer = setTimeout(async () => { if (!document.hidden) await load(); tick(); }, busy ? 4000 : 45000);
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - (S.at || 0) > 15000) load(); });

/* ---------------------------------------------------------------- pieces */
const ICON = {
  home: "M3 11l9-8 9 8v10h-6v-6H9v6H3z", trades: "M4 7h14m-4-4 4 4-4 4M20 17H6m4-4-4 4 4 4", calendar: "M4 6h16v15H4zM4 11h16M8 3v5M16 3v5",
  accounts: "M4 20V10M10 20V4M16 20v-7M21 20H3", lab: "M9 3h6M10 3v7l-6 10h16l-6-10V3M7 15h10", power: "M12 3v9M6.5 7a8 8 0 1 0 11 0" };
const ico = n => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ICON[n]}"/></svg>`;
const tickMark = ok => ok ? `<svg viewBox="0 0 22 22" aria-label="Passed"><circle cx="11" cy="11" r="11" fill="#1fa34a"/><path d="M6 11.4l3.4 3.4L16 8" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>`
  : `<svg viewBox="0 0 22 22" aria-label="Failed"><circle cx="11" cy="11" r="11" fill="#dc2626"/><path d="M7.5 7.5l7 7m0-7l-7 7" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/></svg>`;
const stat = (l, v, c = "") => `<div><span>${l}</span><b class="${c}">${v}</b></div>`;
const btn = (act, arg, text, cls = "") => `<button class="pill ${cls}" data-act="${act}" data-arg="${esc(arg)}">${text}</button>`;

function line(vals, w, h, pad = 3) {
  const lo = Math.min(...vals), hi = Math.max(...vals), sp = hi - lo || 1;
  return vals.map((v, i) => [i * w / Math.max(1, vals.length - 1), pad + (h - 2 * pad) * (1 - (v - lo) / sp)]);
}
const d = p => p.map((q, i) => (i ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1)).join("");
function spark(v) {
  if (!v || v.length < 2) return "";
  return `<svg width="96" height="36" viewBox="0 0 96 36" aria-hidden="true"><path d="${d(line(v, 96, 36))}" fill="none" stroke="${v.at(-1) >= v[0] ? "#1fa34a" : "#0a0a0a"}" stroke-width="2" stroke-linejoin="round"/></svg>`;
}
function heroCurve(pts) {
  if (!pts || pts.length < 2) return `<div style="height:18px"></div>`;
  const p = line(pts.map(x => x.equity), 400, 84, 5), c = pts.at(-1).equity >= pts[0].equity ? "#1fa34a" : "#fff";
  return `<svg viewBox="0 0 400 84" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="hg" x1="0" y1="0" x2="0" y2="1"><stop stop-color="${c}" stop-opacity=".3"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></linearGradient></defs>
  <path d="${d(p)}L400 84L0 84Z" fill="url(#hg)"/><path d="${d(p)}" fill="none" stroke="${c}" stroke-width="2.5" vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>`;
}
function growth(id) {
  const c = S.d.charts?.[id || "all"], pts = c?.[S.range] || [], n = pts.length;
  const seg = `<div class="seg" role="group" aria-label="Time range">${[["1D", "1D"], ["1W", "1W"], ["1M", "1M"], ["ALL", "All"]].map(([k, t]) => `<button class="${S.range === k ? "on" : ""}" aria-pressed="${S.range === k}" data-act="range" data-arg="${k}">${t}</button>`).join("")}</div>`;
  if (n < 2) return `<div class="card"><h3>Growth</h3><p class="sub">The chart fills in as time passes.</p>${seg}</div>`;
  const v = pts.map(p => p.equity), ch = v[n - 1] - v[0], p = line(v, 340, 180, 8), col = ch >= 0 ? "#1fa34a" : "#0a0a0a";
  return `<div class="card"><div class="row"><h3 class="grow">Growth</h3><b class="${tone(ch)}">${usd(ch, 1)} (${pc(100 * ch / v[0])})</b></div>
  <div class="chart" data-chart="${esc(id || "all")}"><svg viewBox="0 0 340 180" preserveAspectRatio="none" role="img" aria-label="Balance from ${usd(v[0])} to ${usd(v[n - 1])}">
  <path d="${d(p)}L340 180L0 180Z" fill="${col}" opacity=".08"/><path d="${d(p)}" fill="none" stroke="${col}" stroke-width="2.2" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>
  <line class="cur" y1="0" y2="180" stroke="#6b6b6b" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" visibility="hidden"/></svg></div>
  <div class="read"><span>${day(pts[0].t)}</span><span class="mid"></span><span>${day(pts[n - 1].t)}</span></div>${seg}</div>`;
}
const pickers = () => {
  const a = S.d.ac; if (!a) return "";
  const l = [...a.combos, ...(a.accounts.length > 1 ? [{ id: "", name: "All strategies" }] : []), ...a.accounts];
  return `<div class="chips" role="group" aria-label="Account">${l.map(x => `<button class="chip ${x.id === S.acct ? "on" : ""}" aria-pressed="${x.id === S.acct}" data-act="acct" data-arg="${esc(x.id)}">${esc(x.name)}</button>`).join("")}</div>`;
};
const notices = () => {
  const k = S.d.kit || {}, o = [];
  if (S.err) o.push(`<p class="note bad" role="alert">${esc(S.err)}</p>`);
  else if (k.error) o.push(`<p class="note bad">${esc(k.error)}</p>`);
  if (S.d.ac?.kill_switch) o.push(`<div class="note bad row"><span class="grow">New trades are stopped.</span>${btn("resume", "", "Resume")}</div>`);
  if (k.busy) o.push(`<p class="note">${esc(k.busy)}. This page updates by itself.</p>`);
  return o.join("");
};

/* ---------------------------------------------------------------- pages */
function home() {
  const s = S.d.sum, k = S.d.kit || {};
  if (s && Math.abs(s.pnl_today) < 0.05) s.pnl_today = 0; // balances are stored in whole cents
  if (!s || !(S.d.ac.combos.length + S.d.ac.accounts.length))
    return `<h1>Getting ready</h1>${notices()}<p class="sub">Your computer is downloading real prices and working out the trades. The first time takes about a minute.</p>`;
  const o = s.open_trades || [], cur = [...S.d.ac.combos, ...S.d.ac.accounts].find(a => a.id === S.acct), start = s.balance - s.pnl_all;
  return `${pickers()}${notices()}
  <section class="hero"><div class="row"><span class="tag">PAPER</span><span class="sub grow">${s.kill_switch ? "Stopped" : `${s.strategies_running || S.d.ac.accounts.length} strategies on`}</span>
  <button class="icon" data-act="go" data-arg="rules" aria-label="Safety and stop button">${ico("power")}</button></div>
  <p class="sub" style="margin-top:14px">${esc(cur?.name || "All strategies")}</p><div class="big">${usd(s.balance)}</div>
  <p class="${tone(s.pnl_all)}" style="font-weight:650">${usd(s.pnl_all, 1)} (${pc(100 * s.pnl_all_pct)}) <span class="sub">from ${usd(start, 0, 1)}</span></p>${heroCurve(S.d.charts?.[S.acct || "all"]?.ALL)}</section>
  ${k.kit ? `<p class="sub">Pretend money, real prices, fees included. Results before ${day(k.made)} are a replay: how these rules would have traded since ${day(k.replay_from)}.</p>` : ""}
  ${growth(S.acct)}
  <div class="card stats">${stat("Today", usd(s.pnl_today, 1), tone(s.pnl_today))}${stat("Win rate", s.win_rate == null ? "–" : Math.round(100 * s.win_rate) + "%")}${stat("Worst drop", (100 * (s.max_drawdown || 0)).toFixed(1) + "%")}</div>
  <h2>Open trades</h2>${o.length ? o.map((t, i) => trade(t, i, "sum")).join("") : `<p class="sub">None right now. These strategies often wait for days.</p>`}
  ${k.kit && !matchMedia("(max-width:700px)").matches ? `<h2>On your phone</h2>${btn("go", "phone", "Show the code for your phone", "dark")}` : ""}`;
}
const WHY = { stop: "hit its stop", signal: "exit rule", target: "hit its target", time: "time limit", manual: "closed by hand", end: "end of test" };
function trade(t, i, src) {
  const p = t.pnl_usd || 0;
  return `<button class="card" data-act="trade" data-arg="${src}:${i}"><div class="row"><div class="grow"><h3>${NAME[t.symbol] || esc(t.symbol)} <span class="badge">${t.side === 1 ? "Buy" : "Short"}</span></h3>
  <p class="sub">${t.t1 ? `Closed ${when(t.t1)} · ${esc(WHY[t.why] || t.why)}` : `Since ${when(t.t0)}`}</p></div><b class="${tone(p)}">${usd(p, 1)}</b></div></button>`;
}
function trades() {
  const l = S.trades === "open" ? S.d.opened || [] : S.d.closed || [], sum = l.reduce((a, t) => a + (t.pnl_usd || 0), 0), w = l.filter(t => t.pnl_usd > 0).length;
  return `<h1>Trades</h1>${pickers()}${notices()}<div class="seg">${["open", "closed"].map(k => `<button class="${S.trades === k ? "on" : ""}" aria-pressed="${S.trades === k}" data-act="tr" data-arg="${k}">${k === "open" ? "Open" : "Closed"} · ${(k === "open" ? S.d.opened : S.d.closed || [])?.length || 0}</button>`).join("")}</div>
  <div class="card stats">${stat(S.trades === "open" ? "Right now" : "Total", usd(sum, 1), tone(sum))}${stat("Win rate", l.length ? Math.round(100 * w / l.length) + "%" : "–")}${stat("Trades", l.length)}</div>
  ${l.length ? l.slice(0, S.more || 30).map((t, i) => trade(t, i, S.trades)).join("") : `<p class="sub">Nothing here yet.</p>`}${l.length > (S.more || 30) ? btn("more", "", "Show more") : ""}`;
}
function calendar() {
  const c = S.d.cal; if (!c) return `<h1>Calendar</h1>${notices()}`;
  const by = Object.fromEntries(c.days.map(x => [x.day, x])), tot = c.days.reduce((a, x) => a + x.pnl, 0), [y, m] = c.month.split("-").map(Number);
  const mx = Math.max(1, ...c.days.map(x => Math.abs(x.pnl))), sel = by[S.day];
  const title = new Date(Date.UTC(y, m - 1, 15)).toLocaleString("en-US", { month: "long", year: "numeric", timeZone: "UTC" });
  return `<h1>Calendar</h1>${pickers()}${notices()}<div class="row"><button class="sq" data-act="month" data-arg="-1" aria-label="Month before">‹</button><div class="grow" style="text-align:center"><b>${title}</b>
  <p class="sub ${tone(tot)}">${usd(tot, 1)} · ${c.days.filter(x => x.pnl > 0).length} green, ${c.days.filter(x => x.pnl < 0).length} red days</p></div><button class="sq" data-act="month" data-arg="1" aria-label="Next month">›</button></div>
  <div class="cal">${["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map(x => `<span class="sub">${x}</span>`).join("")}${"<i></i>".repeat(c.first_weekday)}${Array.from({ length: c.days_in_month }, (_, i) => {
    const x = by[i + 1], v = x?.pnl || 0, a = .16 + .4 * Math.abs(v) / mx;
    return `<button class="d ${S.day === i + 1 ? "on" : ""}" data-act="day" data-arg="${i + 1}" aria-label="Day ${i + 1}, ${x ? usd(v, 1) : "no closed trades"}" style="${x ? `background:rgba(${v >= 0 ? "31,163,74" : "220,38,38"},${a.toFixed(2)})` : ""}">${i + 1}<small>${x ? (v > 0 ? "+" : "−") + Math.abs(Math.round(v)) : "–"}</small></button>`;
  }).join("")}</div>${S.day ? `<div class="card"><h3>${title.split(" ")[0]} ${S.day}</h3>${sel ? `<div class="stats">${stat("Result", usd(sel.pnl, 1), tone(sel.pnl))}${stat("Trades", sel.trades)}${stat("Winners", sel.wins)}</div>` : `<p class="sub">No trades closed that day.</p>`}</div>` : ""}<p class="sub">Days follow UTC time.</p>`;
}
const acctCard = a => `<button class="card ${a.main ? "main" : ""}" data-act="open" data-arg="${esc(a.id)}"><div class="row"><div class="grow"><h3>${esc(a.name)}</h3><p class="sub">${a.closed} closed, ${a.open} open${a.win_rate == null ? "" : ` · ${Math.round(100 * a.win_rate)}% winners`}</p></div>${a.main ? `<span class="badge ink">Main</span>` : ""}</div>
  <div class="row"><div class="grow"><b style="font-size:20px">${usd(a.equity)}</b><p class="${tone(a.pnl)}" style="font-weight:600">${usd(a.pnl, 1)} (${pc(100 * a.pnl_pct)})</p></div>${spark(a.spark)}</div></button>`;
function accounts() {
  const a = S.d.ac, k = S.d.kit || {}; if (!a) return `<h1>Accounts</h1>${notices()}`;
  const off = (k.shelf || []).filter(x => !x.running);
  return `<h1>Accounts</h1>${notices()}<p class="sub">Tap one to see its rules, chart and trades.</p>${a.combos.map(acctCard).join("")}
  <h2>Each strategy on its own</h2><p class="sub">The $50,000 is shared evenly, so adding one makes every share smaller. Percentages stay the same.</p>${[...a.accounts].sort((x, y) => y.pnl_pct - x.pnl_pct).map(acctCard).join("")}
  ${off.length ? `<h2>More strategies you can turn on</h2>${off.map(x => `<div class="card"><h3>${esc(x.name)}</h3><p>${esc(x.about)}</p><p class="sub">${esc(x.honest)}</p>${x.waiting ? `<p><b>Starts when its prices are downloaded.</b></p>${btn("cancel", x.id, "Cancel")}` : btn("add", x.id, "Turn on")}</div>`).join("")}<p class="sub">The first time you turn one of these on, your computer downloads 5-minute prices for a few minutes.</p>` : ""}`;
}
function account(id) {
  const x = S.d.detail; if (!x || x.id !== id) return `<button class="back" data-act="back">‹ Back</button><p class="sub">Loading…</p>`;
  const s = x.stats, e = x.explain || {}, k = S.d.kit || {}, combo = !S.d.ac.accounts.some(a => a.id === id), core = (k.shelf || []).some(b => b.id === id && b.best);
  const f = (S.d.fair || []).find(t => t.id === id), set = Object.entries(x.settings || {}).filter(([, v]) => typeof v !== "object");
  return `<button class="back" data-act="back">‹ Back</button><h1>${esc(x.name)}</h1>${notices()}<p>${esc(e.summary)}</p>
  <div><b style="font-size:34px;letter-spacing:-1px">${usd(s.equity)}</b><p class="${tone(s.pnl)}" style="font-weight:650">${usd(s.pnl, 1)} (${pc(100 * s.pnl / s.start_equity)})</p></div>${growth(id)}
  <div class="card stats">${stat("Closed", s.closed)}${stat("Win rate", s.win_rate == null ? "–" : Math.round(100 * s.win_rate) + "%")}${stat("Worst drop", (100 * s.max_drawdown).toFixed(1) + "%")}${stat("Average win", s.avg_win == null ? "–" : usd(s.avg_win))}${stat("Average loss", s.avg_loss == null ? "–" : usd(s.avg_loss))}${stat("Fees paid", usd(s.fees))}</div>
  <div class="card"><h3>The rules</h3><dl>${[["Gets in", e.entry], ["Gets out", e.exit], ["Stop", e.stop], ["Why it might work", e.why], ["When it loses", e.struggles]].filter(r => r[1]).map(r => `<div><dt>${r[0]}</dt><dd>${esc(r[1])}</dd></div>`).join("")}</dl>
  ${set.length ? `<details><summary>Exact settings</summary><dl>${set.map(([a, b]) => `<div><dt>${esc(a.replace(/_/g, " "))}</dt><dd>${esc(b)}</dd></div>`).join("")}</dl></details>` : ""}</div>
  <div class="card"><h3>By coin</h3>${x.by_coin.length ? `<table><tr><th>Coin</th><th>Trades</th><th>Wins</th><th>Result</th></tr>${x.by_coin.map(c => `<tr><td>${NAME[c.name] || esc(c.name)}</td><td>${c.trades}</td><td>${c.wins}</td><td class="${tone(c.pnl)}">${usd(c.pnl, 1)}</td></tr>`).join("")}</table>` : `<p class="sub">No closed trades yet.</p>`}</div>
  ${k.kit && !combo ? `<h2>Is it good or lucky?</h2>${fairCard(id, f)}` : ""}
  <h2>Latest trades</h2>${x.recent.length ? x.recent.map((t, i) => trade(t, i, "detail")).join("") : `<p class="sub">None yet.</p>`}<p class="sub">${esc(x.note)}</p>
  ${k.kit && !combo && !core ? btn("stop", id, "Stop this strategy", "warn") : ""}`;
}

/* ---------------------------------------------------------------- fair test */
const VERD = { strong: ["good", "Passed"], promising: ["", "Promising, not proven"], failed: ["bad", "Didn't hold up"] };
function fairCard(id, f) {
  if (!f) return `<div class="card"><h3>Fair test</h3><p>Runs the strategy on 12 separate years, including older prices and other coins. Then it checks random dates and changed settings.</p>${btn("fair", id, "Run the fair test", "dark")}<p class="sub">Takes a few minutes. 5-minute strategies take up to an hour the first time. You can close this page.</p></div>`;
  if (f.status === "error") return `<div class="card"><h3>Fair test</h3><p class="down">${esc(f.error)}</p>${btn("fair", id, "Run it again", "dark")}</div>`;
  if (f.status !== "done") return `<div class="card"><h3>Fair test running</h3><div class="meter" role="progressbar" aria-valuenow="${Math.round(100 * f.share)}" aria-valuemin="0" aria-valuemax="100"><i style="width:${Math.max(3, 100 * f.share)}%"></i></div><p class="sub">${esc(f.step)}</p></div>`;
  const r = f.result, v = VERD[r.verdict], s = r.sets;
  return `<div class="card"><div class="row"><h3 class="grow">Fair test: ${r.passed} of ${r.of} checks</h3><span class="badge ${v[0]}">${v[1]}</span></div><p>${esc(r.verdict_text)}</p>
  <table><tr><th>A year, after fees</th><th>Result</th><th>Worst drop</th><th>Just holding</th></tr>${[["main", "Main coins"], ["old", "Older years"], ["other", "Other coins"]].map(([k, t]) => `<tr><td>${t}</td><td class="${tone(s[k].yearly)}"><b>${pc(s[k].yearly)}</b></td><td>${s[k].dd.toFixed(0)}%</td><td>${s[k].hold == null ? "–" : pc(s[k].hold, 0)}</td></tr>`).join("")}</table>
  <ul class="checks">${r.checks.map(c => `<li>${tickMark(c.ok)}<div><h3>${esc(c.title)}</h3><p class="sub">${esc(c.text)}</p></div></li>`).join("")}</ul>
  <details><summary>Every year on its own</summary><table><tr><th>Year ending</th><th>Main</th><th>Other</th></tr>${s.main.years.map((y, i) => `<tr><td>${when(y.to, { month: "short", year: "numeric" })}</td><td class="${tone(y.ret)}">${pc(y.ret)}</td><td class="${tone(s.other.years[i].ret)}">${pc(s.other.years[i].ret)}</td></tr>`).join("")}</table>
  <table><tr><th>Year ending</th><th>Older years</th></tr>${s.old.years.map(y => `<tr><td>${when(y.to, { month: "short", year: "numeric" })}</td><td class="${tone(y.ret)}">${pc(y.ret)}</td></tr>`).join("")}</table></details>
  <p class="sub">Tested ${day(r.tested)}. If you try many ideas and keep the best one, expect less than it shows here.</p>${btn("fair", id, "Run it again")}</div>`;
}

/* ---------------------------------------------------------------- lab */
const KINDS = { breakout: ["Breakout", "Buys when price breaks above its recent high."], cross: ["Moving-average cross", "Buys when a fast average crosses above a slow one."],
  dip: ["Buy the dip in an uptrend", "Buys a quick drop while the bigger trend is up."], super: ["Supertrend flip", "Buys when the Supertrend line turns up."] };
function built() {
  const f = S.form, both = f.dir === "both", up = "ema(200)", r = { tf: f.tf, stop_atr: Number(f.stop), max_hold_bars: 240 };
  const L = { breakout: [["close > highest(30)[1]", "close > " + up], ["close < lowest(30)[1]", "close < " + up], ["close < lowest(10)[1]"], ["close > highest(10)[1]"]],
    cross: [["ema(20) crosses_above ema(50)"], ["ema(20) crosses_below ema(50)"], ["ema(20) crosses_below ema(50)"], ["ema(20) crosses_above ema(50)"]],
    dip: [["close > " + up, "rsi(14) crosses_above 35"], ["close < " + up, "rsi(14) crosses_below 65"], ["rsi(14) > 65"], ["rsi(14) < 35"]],
    super: [["supertrend(10,3) crosses_above 0", "close > " + up], ["supertrend(10,3) crosses_below 0", "close < " + up], ["supertrend(10,3) crosses_below 0"], ["supertrend(10,3) crosses_above 0"]] }[f.kind];
  r.long = L[0]; r.exit_long = L[2]; if (both) { r.short = L[1]; r.exit_short = L[3]; }
  return { format: "tradedesk-strategy/1", name: f.name.trim() || `${KINDS[f.kind][0]} ${f.tf}`, description: KINDS[f.kind][1], cadence: f.tf === "15m" ? "fast" : "slow", mode: "perp", rules: r, source: "the phone page" };
}
const prompt = () => `Turn my trading strategy into the exact format my paper-trading desk reads.

MY STRATEGY, in my own words (or a TradingView script):
${S.idea.trim() || "(I will describe it in my next message. Ask me about it first.)"}

If anything is unclear (when to get in, when to get out, where the stop goes, which chart timeframe), ask me before you write it. Keep my rules as I said them. If the format can't express a part, tell me which part and why.

The desk trades BTC, ETH and SOL with pretend money. Fees are charged. Then reply with ONE JSON block in this format:
{"strategies": [{
  "format": "tradedesk-strategy/1",
  "name": "short name",
  "description": "one sentence: what it does",
  "why": "why it should work", "struggles": "when it loses",
  "cadence": "fast" (timeframe under 1h) or "slow" (1h and up),
  "mode": "perp" (can buy and short) or "spot" (buy only),
  "rules": {
    "tf": "5m|15m|30m|1h|2h|4h|1d",
    "long": ["close > ema(200)@4h", "rsi(14) crosses_above 35"],
    "short": ["close < ema(200)@4h", "rsi(14) crosses_below 65"],
    "exit_long": ["rsi(14) > 70"], "exit_short": ["rsi(14) < 30"],
    "stop_atr": 2.5, "target_r": 3, "max_hold_bars": 96
  },
  "filters": {"adx_min": 25, "weekday_only": 1}
}]}

Format rules: every "long" or "short" condition must be true to get in. Any exit condition closes the trade. stop_atr is required (the stop, in average bar sizes). short, target_r, max_hold_bars and filters are optional.
A condition is "<value> <op> <value>". Ops: > < >= <= crosses_above crosses_below.
Values: numbers or close open high low volume vwap, ema(n) sma(n) rsi(n) atr(n) atr_pct(n) adx(n) plus_di(n) minus_di(n) roc(n) highest(n) lowest(n) donchian_high(n) donchian_low(n) volume_sma(n) bb_upper(n,k) bb_lower(n,k) macd(f,s,g) macd_signal(f,s,g) macd_hist(f,s,g) supertrend(n,mult) (+1 up, -1 down).
Add @4h for a bigger timeframe, [1] for one bar ago, *1.5 to scale. Example: "volume > volume_sma(20)*1.5".
Never promise profits.`;
function results() {
  const I = S.d.imports, k = S.d.kit || {}; if (!I) return "";
  return I.imports.map(r => {
    const st = { queued: ["", "Waiting"], testing: ["", "Testing"], passed: ["good", "Passed"], failed: ["bad", "Below the bar"], started: ["ink", "Running"], error: ["bad", "Error"] }[r.status] || ["", r.status], t = r.result;
    return `<div class="card"><div class="row"><h3 class="grow">${esc(r.name)}</h3><span class="badge ${st[0]}">${esc(st[1])}</span></div>${r.spec.description ? `<p class="sub">${esc(r.spec.description)}</p>` : ""}
    ${r.status === "queued" || r.status === "testing" ? `<p>Trading the last two years with fees. ${r.spec.cadence === "fast" ? "The first 5-minute strategy takes several minutes." : "About a minute."}</p>` : ""}${r.error ? `<p class="down">${esc(r.error)}</p>` : ""}
    ${t ? `<div class="stats">${stat("Average a year", pc(t.yearly), tone(t.yearly))}${stat("Last year", pc(t.y1.ret), tone(t.y1.ret))}${stat("Year before", pc(t.y0.ret), tone(t.y0.ret))}${stat("Trades", t.y1.n + t.y0.n)}</div><p class="sub">It needs ${pc(I.bar_pct, 0)} a year to start, because simply owning the stock market has made about 10%.</p>` : ""}
    ${r.status === "passed" ? btn("begin", r.id, "Start it on paper", "dark") : ""}${r.status === "error" ? btn("retest", r.id, "Test it again") : ""}
    ${k.kit && t ? fairCard(r.id, (S.d.fair || []).find(f => f.id === r.id)) : ""}${r.status === "started" ? "" : r.status === "testing" ? "" : btn("remove", r.id, "Remove")}</div>`;
  }).join("") || `<p class="sub">Nothing tested yet.</p>`;
}
const opt = (o, v) => Object.entries(o).map(([k, t]) => `<option value="${k}" ${k === v ? "selected" : ""}>${t}</option>`).join("");
function lab() {
  const f = S.form;
  return `<h1>Test a strategy</h1><div id="live">${notices()}</div>
  <div class="card"><h3>Describe it in your own words</h3><label>When does it buy, when does it sell, which chart?<textarea id="idea" placeholder="Example: on the 1-hour chart I buy when price breaks yesterday's high and volume is high. I get out when it closes under the 20 average.">${esc(S.idea)}</textarea></label>
  ${btn("prompt", "", "Copy for ChatGPT or Claude", "dark")}<p class="sub">Paste it into ChatGPT or Claude. It answers with a block of text. Copy that block and paste it below. A TradingView script works too.</p></div>
  <div class="card"><h3>Paste the answer</h3><label class="hide" for="draft">Strategy text</label><textarea id="draft" class="code" spellcheck="false" autocapitalize="off" autocorrect="off" placeholder="Paste here">${esc(S.draft)}</textarea>
  <div class="pair"><button class="pill" data-act="file">Open a file</button>${btn("clear", "", "Clear")}</div><input type="file" id="file" class="hide" accept=".json,.txt,application/json,text/plain" tabindex="-1" aria-label="Strategy file">${btn("submit", "", "Test it", "dark")}</div>
  <div class="card"><details ${S.open.build ? "open" : ""} data-keep="build"><summary>Or build a simple one here</summary>
  <label>Idea<select data-f="kind">${opt(Object.fromEntries(Object.entries(KINDS).map(([k, v]) => [k, v[0]])), f.kind)}</select></label><p class="sub" id="kindtext">${KINDS[f.kind][1]}</p>
  <label>Chart<select data-f="tf">${opt({ "15m": "15 minutes", "1h": "1 hour", "4h": "4 hours", "1d": "1 day" }, f.tf)}</select></label>
  <label>Direction<select data-f="dir">${opt({ both: "Buy and short", long: "Buy only" }, f.dir)}</select></label>
  <label>Stop<select data-f="stop">${opt({ 1.5: "Tight", 2: "Medium", 3: "Wide", 4: "Very wide" }, f.stop)}</select></label>
  <label>Name<input data-f="name" maxlength="50" placeholder="Optional" value="${esc(f.name)}"></label>${btn("build", "", "Test it", "dark")}</details></div>
  <div id="note" role="status">${noteHtml()}</div><h2>Your tests</h2><div id="results" style="display:grid;gap:14px">${results()}</div>
  <p class="sub">Paper only. Nothing here can place a real order. Past results don't promise future ones.</p>`;
}
const noteHtml = () => S.note ? `<p class="note ${S.note[0]}">${esc(S.note[1])}</p>` : "";
async function submit(payload) {
  try {
    const r = await api("/api/import", { payload });
    S.note = [r.refused.length ? "bad" : "good", [r.added.length ? `Testing ${r.added.map(a => a.name).join(", ")}.` : "", ...r.refused.map(x => `${x.name}: ${x.error}.`)].join(" ").trim()];
    if (r.added.length && !r.refused.length) { S.draft = ""; if ($("#draft")) $("#draft").value = ""; }
  } catch (e) { S.note = ["bad", e.message]; }
  $("#note").innerHTML = noteHtml(); $("#note").scrollIntoView({ block: "center" }); await load(); tick();
}

/* ---------------------------------------------------------------- phone, rules, key */
function phone() {
  const p = S.d.phone;
  if (!p) return `<h1>On your iPhone</h1><p class="sub">Loading…</p>`;
  if (!p.link) return `<button class="back" data-act="back">‹ Back</button><h1>On your iPhone</h1><p class="note">${esc(p.help)}</p><p class="sub">Tailscale is a free private network between your own devices. Nobody else can open the page.</p>`;
  const n = p.qr.length + 8, path = p.qr.map((r, y) => [...r].map((c, x) => c === "1" ? `M${x + 4} ${y + 4}h1v1h-1z` : "").join("")).join("");
  return `<button class="back" data-act="back">‹ Back</button><h1>On your iPhone</h1><ol><li>On the iPhone, install <b>Tailscale</b> from the App Store. Sign in with the same account as on this computer and turn it on.</li>
  <li>Open the Camera and point it at this code. Tap the link.</li><li>In Safari tap <b>Share</b>, then <b>Add to Home Screen</b>, then <b>Add</b>.</li></ol>
  <svg class="qr" viewBox="0 0 ${n} ${n}" role="img" aria-label="Code for your phone" shape-rendering="crispEdges"><path fill="#fff" d="M0 0h${n}v${n}H0z"/><path d="${path}"/></svg>
  <p class="note">This code is your private key. Don't post it or send a picture of it to anyone.</p>${btn("copylink", "", "Copy the link instead")}<p class="sub">If the page doesn't open on the iPhone, check that Tailscale says Connected there. On Android use Chrome, then Install app.</p>`;
}
function rules() {
  const k = S.d.ac?.kill_switch;
  return `<button class="back" data-act="back">‹ Back</button><h1>Safety</h1>${notices()}<div class="card"><h3>${k ? "New trades are stopped" : "Stop all trading"}</h3><p class="sub">${k ? "Nothing new opens until you resume." : "No strategy opens a new trade until you resume. This is pretend money, so it is only for practice."}</p>${k ? btn("resume", "", "Resume", "dark") : btn("kill", "", "Stop all trading", "warn")}</div>
  <div class="card"><h3>Built-in limits</h3><dl><div><dt>Risk on each trade</dt><dd>1% of that strategy's share</dd></div><div><dt>Biggest position</dt><dd>1.5 times that strategy's share</dd></div><div><dt>Desk stops itself</dt><dd>When everything together is down 15% from its high</dd></div><div><dt>Real money</dt><dd>Not possible here. The kit can't connect to an exchange account.</dd></div></dl></div>
  ${S.d.kit?.kit ? btn("go", "phone", "Set up a phone") : ""}${btn("forget", "", "Sign this device out")}`;
}
function login() {
  return `<div style="padding-top:12vh"><h1>Trading Pilot</h1></div><p>Paste the private link or key from your computer.</p>${S.bad ? `<p class="note bad" role="alert">That key doesn't match. Scan the code on your computer again.</p>` : ""}
  <label>Link or key<input id="key" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false"></label>${btn("login", "", "Open", "dark")}
  <p class="sub">On the computer that runs the kit, open the page and tap the round button at the top, then Set up a phone.</p>`;
}

/* ---------------------------------------------------------------- one trade */
async function openTrade(arg) {
  const [src, i] = arg.split(":"), t = { sum: S.d.sum?.open_trades, open: S.d.opened, closed: S.d.closed, detail: src === "detail" ? S.d.detail?.recent : null }[src]?.[+i];
  if (!t) return;
  S.d.trade = { t }; go("trade", t.strategy);
  try { S.d.trade.c = await api(`/api/trade_chart?account=${encodeURIComponent(t.strategy)}&sym=${t.symbol}&t0=${t.t0}`); } catch (e) { S.d.trade.e = e.message; }
  if (S.page?.[0] === "trade") draw();
}
function tradePage() {
  const { t, c, e } = S.d.trade || {}; if (!t) return "";
  const p = t.pnl_usd || 0;
  return `<button class="back" data-act="back">‹ Back</button><h1>${NAME[t.symbol] || esc(t.symbol)} ${t.side === 1 ? "buy" : "short"}</h1><p class="sub">${esc(t.strategy_name)}</p><b class="${tone(p)}" style="font-size:34px;letter-spacing:-1px">${usd(p, 1)}</b>
  <div class="card">${c ? candles(c) : e ? `<p class="sub">${esc(e)}</p>` : `<p class="sub">Loading the chart…</p>`}</div>
  <div class="card stats">${stat("Got in", usd(t.entry))}${stat(t.t1 ? "Got out" : "Now", t.t1 ? usd(t.exit) : c ? usd(c.price) : "–")}${stat("Stop", usd(t.stop))}</div>
  <div class="card"><dl><div><dt>Opened</dt><dd>${when(t.t0)}</dd></div>${t.t1 ? `<div><dt>Closed</dt><dd>${when(t.t1)}, ${esc(WHY[t.why] || t.why)}</dd></div>` : ""}<div><dt>Result against the risk taken</dt><dd>${(t.R || 0).toFixed(2)} times the amount at risk</dd></div></dl></div>`;
}
function candles(c) {
  const k = c.candles.slice(-160), W = 340, H = 220; if (k.length < 2) return `<p class="sub">No candles for this trade.</p>`;
  const ys = [...k.flatMap(b => [b[2], b[3]]), c.entry, c.stop], lo = Math.min(...ys), hi = Math.max(...ys), y = v => 8 + (H - 16) * (1 - (v - lo) / (hi - lo || 1)), w = W / k.length;
  const up = k.map((b, i) => b[4] >= b[1] ? [b, i] : null).filter(Boolean), dn = k.map((b, i) => b[4] < b[1] ? [b, i] : null).filter(Boolean);
  const path = l => l.map(([b, i]) => { const x = i * w + w * .15, m = i * w + w / 2, a = y(Math.max(b[1], b[4])), z = y(Math.min(b[1], b[4])); return `M${m.toFixed(1)} ${y(b[2]).toFixed(1)}V${y(b[3]).toFixed(1)}M${x.toFixed(1)} ${a.toFixed(1)}h${(w * .7).toFixed(1)}v${Math.max(.8, z - a).toFixed(1)}h${(-w * .7).toFixed(1)}z`; }).join("");
  const at = t => Math.max(0, k.findIndex(b => b[0] + (c.gran || 900) > t)) * w + w / 2, hl = (v, col, dash) => `<line x1="0" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="${col}" stroke-width="1.4" ${dash ? 'stroke-dasharray="4 4"' : ""}/>`;
  return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;display:block" role="img" aria-label="Candles around this trade"><path d="${path(up)}" fill="#1fa34a" stroke="#1fa34a" stroke-width=".7"/><path d="${path(dn)}" fill="#0a0a0a" stroke="#0a0a0a" stroke-width=".7"/>
  ${hl(c.entry, "#0a0a0a")}${hl(c.stop, "#dc2626", 1)}<circle cx="${at(c.t0)}" cy="${y(c.entry)}" r="5" fill="#fff" stroke="#0a0a0a" stroke-width="2.5"/>${c.t1 ? `<circle cx="${at(c.t1)}" cy="${y(c.exit)}" r="5" fill="#0a0a0a" stroke="#fff" stroke-width="1.5"/>` : ""}</svg>
  <p class="sub">Black line: price it got in. Red dashes: stop. White dot in, black dot out.</p>`;
}

/* ---------------------------------------------------------------- drawing and taps */
const PAGES = { home, trades, calendar, accounts, lab }, SUB = { account, phone, rules, trade: tradePage };
function draw() {
  const v = $("#view");
  if (!S.key) { if (!$("#key") || S.bad) v.innerHTML = login(); $("#tabs").innerHTML = ""; return; }
  $("#tabs").innerHTML = ["home", "trades", "calendar", "accounts", "lab"].map(t => `<button class="${S.tab === t ? "on" : ""}" ${S.tab === t ? 'aria-current="page"' : ""} data-act="tab" data-arg="${t}">${ico(t)}${t[0].toUpperCase() + t.slice(1)}</button>`).join("");
  if (!S.page && S.tab === "lab" && $("#results")) { // keep what is being typed; only the results change
    const open = [...document.querySelectorAll("#results details")].map(x => x.open);
    $("#live").innerHTML = notices(); $("#results").innerHTML = results();
    document.querySelectorAll("#results details").forEach((x, i) => { x.open = !!open[i]; });
    return;
  }
  const open = [...v.querySelectorAll("details")].map(x => x.open), same = S.last === S.tab + (S.page || ""), sx = v.querySelector(".chips")?.scrollLeft || 0;
  v.innerHTML = S.page ? SUB[S.page[0]](S.page[1]) : PAGES[S.tab]();
  if (same) v.querySelectorAll("details").forEach((x, i) => { x.open = open[i]; });
  if (v.querySelector(".chips")) v.querySelector(".chips").scrollLeft = sx;
  S.last = S.tab + (S.page || "");
}
const go = (p, a) => { S.back = [...(S.back || []), [S.page, scrollY]]; S.page = [p, a]; draw(); scrollTo(0, 0); };
let tt; const toast = m => { $("#toast").textContent = m; $("#toast").classList.add("on"); clearTimeout(tt); tt = setTimeout(() => $("#toast").classList.remove("on"), 2600); };
async function copy(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* a plain http page needs the older way */ }
  const t = Object.assign(document.createElement("textarea"), { value: text, readOnly: true }); t.style.cssText = "position:fixed;top:0;opacity:0;font-size:16px";
  document.body.append(t); t.focus(); t.setSelectionRange(0, text.length); const ok = document.execCommand("copy"); t.remove(); return ok;
}
function ask(title, text, yes, run) {
  const was = document.activeElement, s = $("#sheet"); s.hidden = false;
  s.innerHTML = `<div role="alertdialog" aria-modal="true" aria-label="${esc(title)}"><h2 style="margin:0">${esc(title)}</h2><p>${esc(text)}</p><button class="pill dark" id="yes">${esc(yes)}</button><button class="pill" id="no">Cancel</button></div>`;
  const close = () => { s.hidden = true; s.innerHTML = ""; was?.focus?.(); };
  $("#no").onclick = close; $("#yes").onclick = () => { close(); run(); }; s.onclick = e => { if (e.target === s) close(); }; s.onkeydown = e => { if (e.key === "Escape") close(); }; $("#no").focus();
}
const post = async (path, body, ok) => { try { await api(path, body); if (ok) toast(ok); } catch (e) { toast(e.message); } await load(); tick(); };
const fragment = s => { const m = /[#&]k=([A-Za-z0-9_-]{20,})/.exec(s); return m ? m[1] : /^[A-Za-z0-9_-]{20,}$/.test(s.trim()) ? s.trim() : ""; };
const unfence = s => { const a = s.search(/[[{]/), z = Math.max(s.lastIndexOf("}"), s.lastIndexOf("]")); return a >= 0 && z > a ? s.slice(a, z + 1) : s; };
const ACT = {
  tab: a => { S.page = null; S.back = []; S.tab = a; S.more = 0; $("#view").innerHTML = ""; draw(); scrollTo(0, 0); }, range: a => { S.range = a; draw(); }, acct: a => { S.acct = a; S.day = null; S.more = 0; load(); },
  tr: a => { S.trades = a; draw(); }, more: () => { S.more = (S.more || 30) + 30; draw(); }, day: a => { S.day = +a; draw(); }, trade: openTrade,
  month: a => { const [y, m] = S.month.split("-").map(Number), x = new Date(Date.UTC(y, m - 1 + +a, 1)); S.month = x.toISOString().slice(0, 7); S.day = null; load(); },
  back: () => { const [p, y] = (S.back || []).pop() || [null, 0]; S.page = p; $("#view").innerHTML = ""; draw(); scrollTo(0, y); },
  open: async a => { S.d.detail = null; go("account", a); try { S.d.detail = await api("/api/account?account=" + encodeURIComponent(a)); } catch (e) { toast(e.message); } draw(); },
  go: async a => { go(a); if (a === "phone") { try { S.d.phone = await api("/api/phone"); } catch (e) { S.d.phone = { link: null, help: e.message }; } draw(); } },
  copylink: async () => toast(await copy(S.d.phone.link) ? "Copied. Send it only to yourself." : "Couldn't copy. Scan the code instead."),
  kill: () => ask("Stop all trading?", "No strategy opens a new trade until you resume.", "Stop all trading", () => post("/api/kill", {}, "Stopped")), resume: () => post("/api/resume", {}, "Trading again"),
  add: a => post("/api/kit/add", { id: a }, "Turning on"), cancel: a => post("/api/kit/stop", { id: a }, "Cancelled"), fair: a => post("/api/kit/fair", { id: a }, "Fair test started"),
  stop: a => ask("Stop this strategy?", "Its account closes and its results leave the total.", "Stop it", async () => { await post("/api/kit/stop", { id: a }, "Stopped"); ACT.tab("accounts"); }),
  begin: a => ask("Start it on paper?", "It gets its own pretend account. The $50,000 is shared one more way, so every share gets a little smaller.", "Start it", () => post("/api/import/start", { id: a }, "Started. Its first results show in a minute.")),
  retest: a => post("/api/import/retest", { id: a }, "Testing again"), remove: a => ask("Remove this test?", "The strategy and its test result are deleted.", "Remove", () => post("/api/import/delete", { id: a }, "Removed")),
  prompt: async () => toast(await copy(prompt()) ? "Copied. Now paste it into ChatGPT or Claude." : "Couldn't copy. Select the text by hand."),
  clear: () => { S.draft = ""; $("#draft").value = ""; $("#draft").focus(); }, file: () => $("#file").click(), build: () => submit(built()),
  submit: () => S.draft.trim() ? submit(unfence(S.draft)) : ($("#draft").focus(), toast("Paste a strategy first.")),
  login: () => { const k = fragment($("#key").value); S.bad = !k; if (k) { S.key = k; store.set("key", k); history.replaceState(null, "", "#k=" + k); S.err = null; $("#view").innerHTML = ""; load().then(tick); } else draw(); },
  forget: () => ask("Sign this device out?", "You need the code or link from your computer to open it again.", "Sign out", () => { store.set("key", ""); location.replace(location.pathname); }),
};
document.addEventListener("click", e => { const b = e.target.closest("[data-act]"); if (b && !b.disabled) ACT[b.dataset.act](b.dataset.arg); });
document.addEventListener("input", e => {
  const t = e.target; if (t.id === "draft") S.draft = t.value; if (t.id === "idea") S.idea = t.value;
  if (t.dataset?.f) { S.form[t.dataset.f] = t.value; if (t.dataset.f === "kind") $("#kindtext").textContent = KINDS[t.value][1]; }
});
document.addEventListener("change", async e => { if (e.target.id === "file" && e.target.files[0]) { S.draft = (await e.target.files[0].text()).slice(0, 200000); $("#draft").value = S.draft; e.target.value = ""; toast("File loaded. Tap Test it."); } });
document.addEventListener("keydown", e => { if (e.key === "Enter" && e.target.id === "key") ACT.login(); });
document.addEventListener("toggle", e => { if (e.target.dataset?.keep) S.open[e.target.dataset.keep] = e.target.open; }, true);
document.addEventListener("pointermove", scrub); document.addEventListener("pointerdown", scrub);
function scrub(e) {
  const c = e.target.closest?.(".chart"); if (!c) return;
  const pts = S.d.charts?.[c.dataset.chart]?.[S.range]; if (!pts?.length) return;
  const r = c.getBoundingClientRect(), f = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)), p = pts[Math.round(f * (pts.length - 1))], l = c.querySelector(".cur");
  l.setAttribute("x1", f * 340); l.setAttribute("x2", f * 340); l.setAttribute("visibility", "visible"); c.parentNode.querySelector(".mid").textContent = `${when(p.t)} · ${usd(p.equity)}`;
}

/* The key sits after the # in the link, a part browsers never send to a server. It stays there so that
   "Add to Home Screen" saves it: on iPhone a home-screen app can't see what Safari stored. */
S.key = fragment(location.hash) || store.get("key") || "";
if (S.key) store.set("key", S.key);
const first = /[&#]s=(\w+)/.exec(location.hash)?.[1];
load().then(() => { if (S.key && first === "phone") ACT.go("phone"); tick(); });
