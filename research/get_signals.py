"""Free outside signals, one number a day, for signal_test.py. Paper research only.

Every value is stamped with the first day it could have been used: the day after it was measured, or two days after
for the FRED series, which are published the next business day.

    python research/get_signals.py OUT.json
"""
import csv
import io
import json
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

DAY = 86400


def get(url):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "tradedesk-research"}), timeout=60) as r:
                return r.read().decode("utf-8")
        except OSError:
            if k == 3:
                raise
            time.sleep(2 ** k)


def day(text):
    return int(datetime.strptime(text[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()) // DAY


def fng():  # stamped at the start of its day, built from the days before
    return {int(x["timestamp"]) // DAY + 1: float(x["value"]) for x in json.loads(get("https://api.alternative.me/fng/?limit=0&format=json"))["data"]}


def fred(series):
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=%s&cosd=2017-01-01" % series  # this site never answers Python's own downloader
    rows = csv.reader(io.StringIO(subprocess.run(["curl", "-sf", "-m", "60", url], capture_output=True, text=True, check=True).stdout))
    return {day(a) + 2: float(b) for a, b in list(rows)[1:] if b not in ("", ".")}


def chain():
    m = "CapMVRVCur,AdrActCnt,FlowInExNtv,FlowOutExNtv"
    d = json.loads(get("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=%s&frequency=1d&start_time=2017-01-01&page_size=10000" % m))["data"]
    f = {k: {day(x["time"]) + 1: float(x[k]) for x in d if x.get(k)} for k in m.split(",")}
    return {"mvrv": f["CapMVRVCur"], "active_addresses": f["AdrActCnt"],
            "exchange_netflow": {k: v - f["FlowOutExNtv"][k] for k, v in f["FlowInExNtv"].items() if k in f["FlowOutExNtv"]}}


def stable():
    return {int(x["date"]) // DAY + 1: float(x["totalCirculatingUSD"]["peggedUSD"]) for x in json.loads(get("https://stablecoins.llama.fi/stablecoincharts/all"))}


def funding():
    """Average 8-hour funding of the BTC perpetual per day (Deribit, since 2019)."""
    a, now, spans = 1556668800, int(time.time()), []
    while a < now:
        spans.append((a, min(now, a + 29 * DAY)))
        a += 29 * DAY
    u = "https://www.deribit.com/api/v2/public/get_funding_rate_history?instrument_name=BTC-PERPETUAL&start_timestamp=%d&end_timestamp=%d"
    by = {}
    with ThreadPoolExecutor(4) as p:
        for t in p.map(lambda s: get(u % (s[0] * 1000, s[1] * 1000)), spans):
            for x in json.loads(t)["result"]:
                by.setdefault(x["timestamp"] // 1000 // DAY, {})[x["timestamp"]] = x["interest_8h"]
    return {d + 1: sum(v.values()) / len(v) for d, v in by.items()}


if __name__ == "__main__":
    jobs = {"fear_greed": fng, "vix": lambda: fred("VIXCLS"), "nasdaq": lambda: fred("NASDAQCOM"), "dollar": lambda: fred("DTWEXBGS"), "stablecoins": stable, "funding": funding, "chain": chain}
    with ThreadPoolExecutor(7) as p:
        got = {k: p.submit(f) for k, f in jobs.items()}
    out = {k: f.result() for k, f in got.items()}
    out.update(out.pop("chain"))
    for k, v in sorted(out.items()):
        print("%-18s %5d days, %s to %s, last %.6g" % (k, len(v), time.strftime("%Y-%m-%d", time.gmtime(min(v) * DAY)), time.strftime("%Y-%m-%d", time.gmtime(max(v) * DAY)), v[max(v)]))
    json.dump(out, open(sys.argv[1], "w"))
