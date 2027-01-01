"""5-minute candles of XRP, DOGE, ADA from Binance's public price service: a set no earlier test has used.

    python research/small_changes_prices.py FILES_DIR
"""
import json,sys,time,os,urllib.request,concurrent.futures as cf
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from tradedesk import data as D
O=sys.argv[1]; Z=int(time.time())//86400*86400; A=Z-(4*365+490)*86400
def g(a):
    c,t=a
    for k in range(6):
        try: return c,[[int(x[0])//1000]+[float(v) for v in x[1:6]] for x in json.load(urllib.request.urlopen("https://data-api.binance.vision/api/v3/klines?symbol=%sUSDT&interval=5m&limit=1000&startTime=%d&endTime=%d"%(c,t*1000,(t+300000)*1000-1),timeout=30))]
        except Exception as e: err=e; time.sleep(2+3*k)
    raise err
R={}
with cf.ThreadPoolExecutor(10) as ex:
    for c,r in ex.map(g,[(c,t) for c in("XRP","DOGE","ADA") for t in range(A,Z,300000)]): R.setdefault(c,{}).update({x[0]:x for x in r if x[0]<Z})
for c,r in R.items(): D.save(os.path.join(O,"new-%s-USD.csv.gz"%c),[tuple(r[t]) for t in sorted(r)]); print(c,len(r),(Z-A)//300)
