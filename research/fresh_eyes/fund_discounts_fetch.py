"""python fetch_extra.py OUT_DIR END_DATE(YYYY-MM-DD, inclusive)   rebuilds all outside data up to END_DATE."""
import sys,os,json,time,urllib.request,urllib.parse,datetime as D,ctypes
import numpy as np
UA={'User-Agent':'Mozilla/5.0 research-client'}
def get(u,tries=3):
    for i in range(tries):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=30).read())
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            time.sleep(2+4*i)
        except Exception: time.sleep(2+2*i)
    return None
def ts(s): return int(D.datetime.strptime(s[:10],'%Y-%m-%d').replace(tzinfo=D.timezone.utc).timestamp())
CEF='''ADX GAM TY CET GDV GAB USA ASG RVT RMT STK BDJ BOE BGR BME BST CII ETG ETO ETV ETW ETY ETB ETJ EXG EVT EOS EOI ETX
HTD UTF UTG RQI RNP RFI PDT HPS HPI HPF PFD PFO FFC FLC DNP GUT JPC DIAX SPXX QQQX BXMX JCE JRI JRS PDI PTY PCN PHK PFL PFN PCM RCS
HYT DSU FRA BIT BTZ BKT EVV EFR EFT EFT VVR HIO HIX MHY DHY CIK AWF ACP KIO FTF GOF GHY ISD PHD HNW NHS BGT BGH MMT MIN MCR
NEA NVG NZF NAD NUV NXP NAC NAN NRK MYI MUI MQY MVF MUC MHD MUA BLE BFK BKN EIM EVN VMO VKQ VGM IIM VKI NMZ MMD PMM PML PMF PCQ
IIF IFN MXF CEE KF TWN CHN JEQ GF SWZ TDF EEA APB IAF AEF MSD EDD EMD TEI JOF MIY HQH HQL THQ BCX GGN BUI KYN TYG NML CHI CHY CSQ CHW CGO AVK NCV NCZ ZTR CRF CLM
AOD AGD NIE IGR IGD IGA IAE IHD RGT SOR SPE PEO'''.split()
OTHER=['SPY']   # the rule needs only SPY (trading calendar) and the funds
RESEARCH='VIXY UVXY SVXY ^VIX ^VIX3M ^VIX9D ^VVIX SPY TLT HYG LQD GLD UUP COPX MSTR GBTC MARA RIOT'.split()
def yahoo(s,end,start='2005-01-01'):
    j=get(f'https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(s)}?period1={ts(start)}&period2={end+86400}&interval=1d&events=div%7Csplit')
    try: r=j['chart']['result'][0]; q=r['indicators']['quote'][0]; t=r['timestamp']; a=r['indicators'].get('adjclose',[{}])[0].get('adjclose') or q['close']
    except Exception: return None
    f=lambda v:np.nan if v is None else v
    x=np.array([[ti//86400*86400,f(o),f(h),f(l),f(c),f(v),f(ad)] for ti,o,h,l,c,v,ad in zip(t,q['open'],q['high'],q['low'],q['close'],q['volume'],a)],float)
    x=x[(x[:,0]<=end)&np.isfinite(x[:,4])]
    if len(x)==0: return None
    return x[np.unique(x[:,0],return_index=True)[1]]   # day, o,h,l,c,vol,adjclose
def fetch_yahoo(out,end,research=False):
    d={}
    for s in (RESEARCH if research else OTHER): 
        x=yahoo(s,end)
        if x is not None: d[s]=x
        time.sleep(.15)
    for s in dict.fromkeys(CEF):
        p=yahoo(s,end); n=yahoo('X'+s+'X',end); time.sleep(.15)
        if p is not None and n is not None and len(n)>300: d['P_'+s]=p; d['N_'+s]=n
        else: print('skip',s,None if p is None else len(p),None if n is None else len(n))
    np.savez_compressed(os.path.join(out,'yahoo.npz'),**d); print('yahoo',len(d))
if __name__=='__main__':
    try: ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x40)
    except Exception: pass
    out,end=sys.argv[1],ts(sys.argv[2]); os.makedirs(out,exist_ok=True)
    fetch_yahoo(out,end,'--research' in sys.argv)
