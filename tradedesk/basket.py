"""A basket account: several slow strategies share one account's money.

Built 2026-12-01 at the owner's request. Seven daily and 4-hour strategies had each held a full share of
the paper budget, but they trade only a few times a year, so most of that money sat idle. As one basket
they share a single share. On each coin, the first member that signals opens the trade. That member's own
exit rule, stop and time limit then manage it. While a trade is open on a coin, the other members wait on
that coin (one position per coin, as in every account).
"""
from .strategies import Strategy


class Basket(Strategy):
    id = "basket"
    name = "Basket of slow strategies"
    family = "basket"
    cadence = "slow"
    defaults = {"members": []}  # [[strategy id, params], ...] in priority order

    def prepare(self):
        from . import paper as PA  # late import: paper's registry includes this class
        self.subs = [PA.REGISTRY[c](self.m, **(p or {})) for c, p in self.p["members"]]
        self.cur = None

    def entry(self, i):
        for k, s in enumerate(self.subs):
            sig = s.entry(i)
            if sig is not None:
                self.cur = k
                sig = dict(sig)
                sig["feat"] = dict(sig.get("feat") or {}, member=k)
                return sig
        return None

    def exit(self, i, pos):
        if self.cur is None:
            return True
        s = self.subs[self.cur]
        held = i - pos["i0"]
        return bool(s.exit(i, pos)) or bool(s.max_bars and held >= s.max_bars)
