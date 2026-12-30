"""Public Binance spot candles (no key): every USDT coin by day, also dead ones; then hourly for each coin that was ever in the monthly top 20."""
import json,sys,time,os,urllib.request,urllib.error,numpy as np
from concurrent.futures import ThreadPoolExecutor
B="https://data-api.binance.vision/api/v3/"
def get(u):
    for k in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(B+u,headers={"User-Agent":"research"}),timeout=30))
        except urllib.error.HTTPError as e:
            if e.code in(418,429): time.sleep(int(e.headers.get("Retry-After") or 20)); continue
            if e.code==400: return []
            time.sleep(2)
        except OSError: time.sleep(2)
    return []
END=int(time.time())//86400*86400
def series(s,iv,step,a):
    out=[]
    while a<END:
        r=get(f"klines?symbol={s}&interval={iv}&limit=1000&startTime={a*1000}&endTime={END*1000-1}")
        if not r: break
        out+=[(x[0]//1000,float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7]),float(x[10])) for x in r]  # quote volume, taker-buy quote volume
        a=r[-1][0]//1000+step
        if len(r)<1000: break
    return np.array(out)
t0=time.time()
if not os.path.exists("daily.npz"):
    sy=[s["symbol"] for s in get("exchangeInfo?permissions=SPOT")["symbols"] if s["quoteAsset"]=="USDT" and s["symbol"].isascii() and s["symbol"].isalnum()]
    with ThreadPoolExecutor(24) as ex: r=list(ex.map(lambda s:series(s,"1d",86400,1500000000),sy))
    np.savez_compressed("daily.npz",**{s[:-4]:x for s,x in zip(sy,r) if len(x)>30})
    print("daily",len(sy),round(time.time()-t0),flush=True)
D=np.load("daily.npz"); names=D.files
skip={"USDC","BUSD","TUSD","PAX","USDP","FDUSD","DAI","USDS","USDSB","SUSD","UST","USTC","EUR","GBP","AUD","TRY","RUB","BRL","JPY","AEUR","EURI","PAXG","XAUT","WBTC","WBETH","BETH","BNSOL","USD1","USDE","XUSD","BFUSD","RLUSD","U"}
ok=[n for n in names if n not in skip and not any(n.endswith(x) and len(n)>len(x)+1 for x in("UP","DOWN","BULL","BEAR") if n not in("JUP","SYRUP","SUPER"))]
first=1543622400; months=np.arange(first,END,30*86400); uni={}
V={n:D[n] for n in ok}
for m in months:
    sc=[]
    for n in ok:
        x=V[n]; t=x[:,0]; i=np.searchsorted(t,m)
        if i<120 or m-t[i-1]>2*86400: continue
        sc.append((x[i-30:i,5].sum(),n))
    uni[int(m)]=[n for _,n in sorted(sc,reverse=True)[:20]]
json.dump(uni,open("coins.json","w"))
ever=sorted({n for v in uni.values() for n in v}|{"BTC","ETH","SOL","LTC","LINK","AVAX"}); print("months",len(uni),"coins ever in the top 20:",len(ever),{k:len(v) for k,v in list(uni.items())[:3]},flush=True)
os.makedirs("h",exist_ok=True)
def one(n):
    p=f"h/{n}.npy"
    if os.path.exists(p): return
    x=series(n+"USDT","1h",3600,1533081600); np.save(p,x.astype(np.float64))
with ThreadPoolExecutor(24) as ex: list(ex.map(one,ever))
print("done",round(time.time()-t0),"s",sum(os.path.getsize("h/"+f) for f in os.listdir("h"))//2**20,"MB")
