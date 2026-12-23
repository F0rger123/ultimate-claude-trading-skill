"""UT Bot Alerts against Supertrend inside the breakout versions, 4 years with fees: python research/ut_bot_breakouts.py DATA_DIR"""
import multiprocessing as mp
import sys
import regime_test as R
W={"range_break_d":10,"exit_tf":1800,"weekday_only":1,"stop_atr":2.0}
B={"breakouts":R.BREAK,"breakouts weekdays stop2":W}
I_={"Supertrend":{}}
for k in(1.0,2.0,3.0):
    I_["UT key %g"%k]={"kind":"ut_bot","st_mult":k};I_["UT key %g HA"%k]={"kind":"ut_bot_ha","st_mult":k}
def init(d,y):
    R.init(d,y);R.T.BASES,R.T.IDEAS=B,I_
if __name__=='__main__':
    o={}
    for y in range(4):
        with mp.Pool(5,initializer=init,initargs=(sys.argv[1],y)) as p:
            for (b,k,_),v in p.imap_unordered(R.T.one,[(b,k,y) for b in B for k in I_]):o.setdefault((b,k),[None]*4)[y]=v
    for q,v in sorted(o.items(),key=lambda z:(z[0][0],-R.T.yr(z[1]))):print("%-26s %-12s %+6.1f%%/yr %s drop %2.0f%% %4d"%(*q,R.T.yr(v)," ".join("%+4.0f"%x["pct"] for x in v),max(x["dd"] for x in v),sum(x["n"] for x in v)))
