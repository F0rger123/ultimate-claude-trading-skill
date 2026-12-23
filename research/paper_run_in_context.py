import sys, statistics as st, multiprocessing as mp
sys.path.insert(0, 'research')
import luck_test as L
P, PA = L.P, L.PA
W = 43 * 86400
def one(q):
    s0, off = q
    b = {"id": "w", "cls": PA.REGISTRY["mtf_quick"], "mode": "perp", "equity": 10000.0, "cadence": "fast", "params": {}}
    c = PA._cfg(b); c.dd_policy = False
    r = P.run(L._MK, PA._variants(L._MK, b, {}), c, start_t=s0, end_t=s0 + W, close_at_end=True)
    return s0, r["curve"][-1][1] / 100 - 100, len(r["trades"])
if __name__ == "__main__":
    L._load(sys.argv[1]); 
    desk0 = int(sys.argv[2]); end = desk0
    s = [end - W * (k + 1) for k in range(32)]
    with mp.Pool(4, initializer=L._load, initargs=(sys.argv[1],)) as p:
        o = p.map(one, [(x, 0) for x in s], chunksize=8)
    v = [x[1] for x in o]
    print(len(v), 'windows; loss', sum(x < 0 for x in v), 'median %.1f best %.1f worst %.1f' % (st.median(v), max(v), min(v)))
    print('>=46:', sum(x >= 46 for x in v), '>=20:', sum(x >= 20 for x in v)); print([round(x) for x in v]); print('trades', st.mean(x[2] for x in o))
