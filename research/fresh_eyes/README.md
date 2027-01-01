# Fresh eyes: seven agents that knew nothing about earlier audits (Jan 1, 2027)

Five agents invented trading rules and two audited the desk. None was told what had been tried before.
The inventors only had prices up to the end of 2024. Each finished rule was then run on 2025 and 2026, which they had not seen.
All results are after costs. Past results do not promise future ones.

## Rules, and how they did on the years they had not seen

| Rule | File | Practice years, a year | 2025-26, a year | Worst drop 2025-26 | Verdict |
|---|---|---|---|---|---|
| Short coins with the biggest one-day jumps, hold Bitcoin, only while most coins are falling | `hype_short.py` | +23.5% | +50.4% | 17% | Survived, on coins that are hard to short from the US |
| Coin league: chess-style ratings, buy the top 6, short the bottom 6 | `coin_league.py` | +56.5% | +36.4% | 24% | Survived, but 2026 made only +3% |
| US closed-end funds far from their published value | `fund_discounts.py` | +21.4% | +11.6% | 10% | Real but under the 15% bar |
| Best five rebuilt as three books | `three_books.py` | +30.6% | +9.4% | 11% | Worse than the best five (+21.8%, drop 20%) |
| Volume surge ride | `volume_surge.py` | +32.9% | +0.4% | 31% | Failed |
| Calm, steadily bought coins | `calm_buying.py` | +32.3% | -8.2% | 27% | Failed |
| Weekend follow-through | `weekend_follow.py` | +29.6% | -15.6% | 29% | Failed |

## Read this before trusting them

- **One data fix came after grading.** `hype_short.py` first scored +33.6% a year with a 37% drop. A stock token (SNXXB) split its shares on Dec 8, 2026 and looked like a 732% jump. Stock tokens are now left out, because the rule is about coins. If shorts also cost 0.1% a day, 2025-26 falls to +32.8% a year.
- **Large coins only:** on 29 large coins, a rough guess at what a US account can trade, the hype short made +12.5% a year in 2025-26 and the coin league lost 3.7% a year. Most of the profit comes from small coins.
- **Since Nov 9, 2026:** hype short -14.4%, coin league -12.5%, funds -0.4%, best five +7.6%.
- **Mixed together** (half best five, a quarter hype short, a quarter coin league): +34.6% a year in 2025-26 with an 8% worst drop. The mix was chosen after the grading, so it is a hint and not a test.
- The coin league moves with "Coins near their high" (link 0.62), which already runs on paper.
- The funds were picked from names known today, and borrowing them to short may cost a lot or be impossible. With double costs and 15% a year to borrow, 2025-26 falls to +5.3% a year.
- Half-size shorts in the best five: +18.1% a year and a 15% drop in 2025-26, against +21.8% and 20%. That is only a smaller bet.

## What the auditors found, rechecked afterwards

- Of the desk's profit since Nov 9, about +$5,300 was replayed from before each account joined. Since joining, the accounts together lost about $2,000, and 28 of 33 later accounts were down.
- The main account was -0.5% since it was made on Dec 27. Its +7.8% is mostly replay.
- Account size matters because contracts cannot be split. The main account since Nov 9: $50,000 +7.8%, $15,000 +7.9%, $10,000 +0.8%, $5,000 +0.2%, $2,000 no trades.
- Fast accounts load 30 days of history, but the 4-hour trend filter needs 33. With enough history, 12 of 24 accounts end lower by 0.2 to 3.4 points, 11 do not change, and shorts only v2 ends 8.5 points higher. Not changed yet, because it alters the past results of frozen accounts.
- Several accounts are copies of each other, and there are about 2 to 3 separate bets on the whole desk.
- The bookkeeping is right: 286 trades rebuilt with separate code matched to the cent, and no rule looked ahead.

## Running one

Each file has `run(data_dir)`, which returns `[(day, return)]`. `data_dir` holds `daily.npz` (one array per coin: time, open, high, low, close, dollars traded) and `hourly/<coin>.npy`. numpy is needed. `fund_discounts.py` reads `data_dir/extra/yahoo.npz`, made by `fund_discounts_fetch.py`.
