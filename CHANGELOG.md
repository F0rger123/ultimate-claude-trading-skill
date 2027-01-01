# Changelog

## 2027-01-01 (later): seven agents with no memory of earlier audits

Five invented rules on prices up to 2024 and two audited the desk. Every rule was then run on 2025 and 2026, which it had not seen. Full table: [`research/fresh_eyes/README.md`](research/fresh_eyes/README.md). No account changed.

- **Two of seven rules survived:** shorting coins with the biggest one-day jumps while most coins fall (+50.4% a year in 2025-26, after stock tokens were removed from the data), and a chess-style coin league (+36.4%). Both lost money since November 9, and on large coins alone they made +12.5% and -3.7% a year.
- **US closed-end funds** away from their published value made +11.6% a year, under the 15% bar.
- **Rebuilding the best five did not help:** +9.4% a year against +21.8%.
- **Most of the desk's profit is replay** from before each account joined. Since joining, the accounts together lost about $2,000.
- **Account size:** the main account needs about $15,000 to behave like the paper record. At $10,000 it made +0.8% since November 9, and at $2,000 it could not trade.
- **Known, not fixed yet:** fast accounts load 30 days of history where the 4-hour filter needs 33.

## 2027-01-01: about 40 more small changes, and an exam on coins never used before

`research/small_changes_test.py` tries changes no earlier test covered on two versions of the owner's method: breakouts with weekdays, stop 2.0 and the 4-hour trend, and Supertrend 14. Four sets of four separate years; the new one is XRP, DOGE and ADA. Rule written first. Results in `reports/luck/small_changes.json`. No account changed.

- **Nothing passed the full rule. One came close: skip a trade when the coin's last 24 hours had more volume on candles against it.** On the breakout version it beat its starting point on all four sets: +52.0 against +49.2, +15.2 against +13.6, -10.6 against -14.9 and +13.1 against +11.9% a year. Averaged over the sets it beat all 24 coin flips that skip as few trades, but on the usual coins one flip did better, and the rule asked for none. It skips about 1 trade in 20. 30 hours also beats it on all four; 6, 12, 16, 20, 36 and 48 each fail on at least one set.
- **Adding to winners is only a bigger bet.** It raised the return on the usual coins (up to +59.3%), but making every trade 1.25 or 1.5 times as big did as well, and on the older years and other coins it mostly lost more.
- **Selling half early costs a lot:** at twice the starting risk +49.2% becomes +31.3% a year, at four times +39.4%. Break-even at 1R: +21.5%.
- Failed on the usual coins: stops at the Supertrend line, behind the last 12 hours or from the 1-hour range, high volume over the last hour or 4 hours, only fresh signals, waiting for Bitcoin, one trade per direction, sizing by trend strength.
- **The new coins lowered the grade of Supertrend 14:** -9.3% a year there, after -1.3% and -6.9% on the other two exams. The breakout version made +11.9% there and +13.6% in the older years, and lost 14.9% on LTC, LINK and AVAX.

## 2026-12-30 (later): About 90 new ideas, two of them work

The owner asked for ideas unlike the earlier audits. Full table: [`research/new_ideas/README.md`](research/new_ideas/README.md).

- **US buyers paying more** (`tradedesk/premium.py`): holds BTC, ETH and SOL while Bitcoin is dearer on Coinbase than on Binance, compared with the last 60 days. Passes the fair test 6 of 6 (+26.0%, +13.7%, +20.1% a year). All 56 versions made money in both halves of eight years.
- **Coins near their high** (`tradedesk/nearhigh.py`): buys the 4 of the 20 most traded coins nearest their 60-day high and shorts the 4 furthest below. About 23% a year over eight years, worst drop 37%, and almost no link with the best five. The first account that trades coins other than BTC, ETH and SOL, so it brings its own daily replay. The kill switch closes it; its trades can't be closed by hand.
- **Together with the best five:** 22.9% a year against 23.9%, worst drop 12% against 18% (August 2019 to December 2026).
- **Failed:** more coins for the trend accounts, order flow, crash buying, spike fading, calendar and clock effects, new listings, 13 other coin rankings, and 20 rules on stocks, gold, bonds and oil.
- Since November 9 both were behind on paper (about 0% and -8%).
- Trade charts on the phone now work for the extra coins too, from the same prices that account uses.

## 2026-12-30: Phone kit, so a friend can run his own paper desk on an iPhone

- **`python -m tradedesk kit`** (or `start-windows.bat` / `start-mac.command`): makes a private folder and key, starts the best five on a pretend $50,000 with a 60-day replay, and opens a page with a code for the phone. From a clean copy it took 37 seconds. Guide: [`docs/PHONE_KIT.md`](docs/PHONE_KIT.md).
- **Phone page** (`tradedesk/web/`) in the app's look: home, trades with candle charts, calendar, accounts, and a Lab for bringing in your own strategy. Reached over the person's own Tailscale; every request needs the key.
- **Fair test** (`tradedesk/fairtest.py`): 12 separate years on three price sets, 2,000 random-date runs and 20 versions with changed settings. The 4-hour breakout with volume passes 6 of 6. Quiet Break passes 5 of 6: on other coins only 15 of 20 changed versions made money.
- The kit can't trade real money: it never loads the exchange code and refuses the live setting.
- Not tested yet: a real iPhone, a Mac.

## 2026-12-30: The best five become the main number; pausing on 48 other signals tested

- **Main number:** the owner made "Best five" the phone's main balance. The other accounts keep trading on paper as watch-only. Set with `"main": true` in `combos.json`; the weekly summary now leads with it too.
- **Pause when the market is quiet** (`research/pause_test.py`): seven ways, on four fast accounts and the best five. None passed. The original 5-minute method still lost 62% to 87% a year with every pause. Closest: the sturdy version (Supertrend 14) trading only after a straight 14-day move, +49.1%, +1.7% and +0.3% a year against +51.6%, -1.3% and -6.9%.
- **Other signals on the best five** (`research/signal_test.py`, data from `research/get_signals.py`): fear and greed, stock-market fear, Nasdaq, the dollar, stablecoin money, funding, price against average cost, active addresses, exchange flows, volume, coins agreeing, and short pauses after losses. 48 rules, none passed; 38 lowered the return on all three price sets. A likely reason: big moves often start from quiet or losing spells, so a pause misses some of them (not tested directly).
- The 30-day market-direction rule (Dec 27) is still the only sit-out rule here that made the worst drop smaller on every set for almost no lost return. It already runs as "Best five + market direction".

## 2026-12-30: Why the desk keeps losing, and seven days with one winner

- **Not a bug.** 82 trades closed in 7 days and 1 won. Every 5-minute candle and every fast trade matches the exchange. Only about 30 were separate bets; prices ended the week almost where they began.
- **One bet, many accounts.** The 31 accounts move like 2.4 separate ones. Five coin-days made all of the closed profit since Nov 9; without them it is about zero.
- **Where it was lost since Nov 24:** the five accounts that made money on all three price sets lost $85, the other 27 lost $1,911.
- **`research/chop_test.py`** (results in `reports/luck/chop.json`): nine ways to sit out sideways markets, seven sideways-market strategies and eight market-neutral coin pickers. None passed. Sitting out lowered returns because breakouts start from quiet markets; the sideways strategies lost money on every set. Buying the strongest coin of the last 14 days and shorting the weakest came closest, but 7 and 30 days fail, so it looks like luck.
- The best five's last 14 days (-5.2%) equal their worst 14 days in the 2022-2026 test. In the other two tests it was that bad or worse on 1.1% of days.
- Fixed: account files are now swapped in whole, so the phone can't read a half-written one.

## 2026-12-27 (night): Three proof tests on the best five

`research/proof_test.py` (hourly prices from `research/make_hourly.py`), results in `reports/luck/proof.json`. Pass rules written first. No account changed.

- **Cost filter: rejected.** Skipping trades whose stop is closer than 10, 15, 20 or 30 round-trip costs lowered the return on every price set, and was worse than nearly all random skips of the same size. The close-stop trades are among the better ones.
- **10,000 random date moves: narrow fail.** The same trades on random dates did as well as the real five in 0.6% (dev), 1.0% (old) and 6.0% (other coins) of runs, 0.48% over all sets. The bar was 5% on each set and 0.16% overall, strict because the five were picked from 31. Quiet Break v2 Weekdays passed alone (none of 10,000 overall).
- **Every number moved up to 25% at once, 60 versions: fail on the other coins only.** Middle version of the five: +27.3 / +25.2 / +2.8% a year against +30.7 / +27.9 / +5.4%. Worst version on dev and old: +23.7 / +20.9%. The current settings beat 98% of versions on dev, so part of their edge is luck. Donchian and the slower ATR trail passed alone.
- Seen on the way, not applied: a tighter Donchian stop (2.3 to 2.5 against 2.8) earned more on all three sets, also per worst drop. Part of the gain is bigger positions.

## 2026-12-27 (late): market direction as a second combined account

- Owner asked to watch the 30-day market rule side by side. New `tradedesk/gauge.py` skips trades against the average of BTC, ETH and SOL over the last 30 days. Its readings match the tested version on all 1,985 cached days.
- "Best five + market direction", $50,000: private copies of the five accounts with the rule on, replayed from Nov 9 and shown only inside this account. $54,166 (+8.3%) against $54,020 (+8.0%). The market has read "down" the whole time, so the only difference is 8 skipped buys.

## 2026-12-27 (night): does knowing the market's direction fix the losses?

- Owner's idea: the strategies would do well if they knew which way the whole market is moving. `research/market_gauge_test.py` skips trades that go against a daily gauge built from all three coins. Eight gauges on eight accounts, three price sets, next to eight gauges that flip at random each week (`reports/luck/gauge.json`).
- **It makes the original method lose less, but not make money.** Best gauge (the last 30 days up or down): -83% a year becomes -49%, -85% becomes -41%, -95% becomes -82%. This is the only one of 64 combinations that passed the rule.
- **The five slow accounts gain little, because they already follow the trend.** With the 30-day gauge: +29.2%, +27.3% and +10.2% a year against +30.7%, +27.9% and +5.4%. Worst drops were smaller on every set (15%, 15%, 21% against 17%, 17%, 29%). It fails the rule, which asked for higher returns on every set.
- The slowest gauges (200-day average, golden cross) hurt the five in 2022-2026: +16.6% and +11.8% a year. They turn too late.
- No account changed.

## 2026-12-27 (evening): combined accounts, and a guide to the two steadiest strategies

- New `tradedesk/combo.py`: several running accounts shown as one with its own budget (`paper/combos.json`). It adds up trades its parts already make, never trades itself, and is kept out of the desk total. The same trade taken by several parts is shown once.
- First one: "Best five, $50,000", replayed from Nov 9 as if the budget had always been split over the five slow accounts: $54,020 (+8.0%), worst drop 6.6%. The five are now protected from the weekly shake-up. The desk's own record is unchanged.
- `docs/TWO_STRATEGIES.md`: exact rules, results, how to test fairly, what connecting real money takes, and a prompt to paste into Claude Code.

## 2026-12-27: why the desk is losing, and what would help

- The desk is up 8.2% since Nov 9 and down 4.9% from its Dec 5 high. Records checked: all 827 closed trades have correct profit math and prices inside the real candles; every account's balance matches its trades within cents.
- **Cause: one bet, repeated.** 84% of trades are shorts. Prices bounced (BTC +7.0% in the last week) and the shorts were stopped out. In the last 14 days 237 trades were about 59 separate bets; one ETH short on Dec 22 was taken by 23 accounts. Stops cost $2,634 of the desk's $50,000 against $1,005 made on other exits.
- Such drops are normal for this line-up: in the 4-year test about half of all two-week windows lose 1% or more.
- **The line-up is weak over the long run.** All 31 accounts split evenly: +10.2% a year in 2022-2026, -6.1% in 2018-2022, -26.0% on other coins. The five best accounts chosen only on 2018-2022 are the five slow ones; they made +30.7% in 2022-2026 and +5.4% on the other coins.
- `research/steady_test.py`: about 50 small changes to three of those slow accounts. One passed on all sets (Donchian with a 2.5 stop, +3.0, +5.4 and +1.1 points a year), but a tighter stop also means bigger positions, and one pass in 50 can be luck. No account changed.

## 2026-12-23 (late night): a reel's five strategies, and its rule for combining them

- Owner sent a reel (italian_founder): five breakout strategies on gold, dollar-yen and the S&P 500, keeping one only if net profit / worst drop of the whole mix improves. `research/stack_test.py` tests both parts on our coins.
- **Strategies: none passed.** Four were coded, two of them also with 4x wider stops (six versions). None made money after fees on all three sets; three lose on every set. The fifth was left out because its rules are too vague to code.
- **Combining rule: no gain.** Starting from the best account on the usual four years (weekday breakouts with the 4-hour trend, 10.9), no other account improved the mix, so the rule keeps one account. That one scored 2.1 on 2018-2022 and lost on the other coins. The accounts move together (average correlation 0.62).
- **Side result: the slower accounts carry over best.** This is the first time every account ran on the 2018-2022 and other-coin sets. Only "4h volume-confirmed Donchian", "Quiet Break v2 Weekdays" and three versions of "4h ATR trailing" made money on all three. Yearly figures are in `reports/luck/stack.json`. They were picked out after seeing the results, so forward paper results still have to confirm them.
- No account added or changed.

## 2026-12-23 (night): does the method prefer a coin?

- Owner's question: the top accounts seem to earn mostly on Bitcoin. True since Nov 9: 50.7 of the original's 49.2 points came from BTC (ETH -2.1, SOL +0.6), and 35.5 of those from three shorts.
- `research/coin_test.py` runs six versions on one coin at a time, 4 separate years per set, with fees (`reports/luck/coins.json`). For the original, BTC was the worst of the three coins in both 2018-2022 (-63% a year) and 2022-2026 (-59%). It lost on every coin in every set.
- For the weekday breakout version with the 4-hour trend, BTC was the steadiest: +16.0% a year in 2018-2022 and +20.3% in 2022-2026, 6 of 8 years up. ETH was +20.0% in the later set and -0.6% in the earlier one. LTC was +5.0% and -6.9%; LINK and AVAX lost.
- No account added: a BTC-only copy would take the same BTC trades the account already takes, and its by-coin split already measures them forward.

## 2026-12-23 (late): 27 more small changes, and an exam on unused prices

- The usual four years (BTC, ETH, SOL since Dec 2022) have been searched too often to prove anything new. `research/fresh_test.py` therefore adds two sets no earlier test had touched: BTC, ETH and LTC from Dec 2018 to Dec 2022, and LTC, LINK and AVAX from Dec 2022 to Dec 2026. The pass rule was written before the results. Results in `reports/luck/fresh.json`.
- **One change passed everywhere: trade only with the 4-hour trend** (`trend_gate_h` 4) on the weekday breakout version. Usual years +49.8% a year against +45.1%, worst drop 19% against 26%, and above every coin flip. 2018-2022: +13.6% against +5.8%. Other coins: -14.9% against -21.6%.
- **The exam also lowered the grade of what is already on the desk.** At a 0.10% fee, last-four-year averages on 2018-2022 and on the other coins: weekday breakouts with stop 2.0 +5.8% and -21.6%; weekday breakouts with the lean +14.2% and -23.7%; plain breakouts -1.6% and -34.4%; Supertrend 14 -1.3% and -6.9%; the original -84.6% and -94.9%; shorts only -72.4% and -82.2%. At the desk's own 0.06% fee the picture is the same. Holding the coins made +66.6% a year in 2018-2022 and -11.0% on the other coins.
- So +45-50% a year should not be expected live: most of it does not carry over. The filters do reduce losses on every set.
- Failed or no better: fixed profit targets, time stops, leaving when price falls back into the range, breakouts by a margin, tight ranges, needing a second coin, skipping Friday, riding on the 1-hour exit.
- New paper account "breakouts, weekdays, 4-hour trend" with its own freeze (`frozen-break4h.json`). No existing account changed.

## 2026-12-23 (night): UT Bot checked against the original script

- The published "UT Bot Alerts" code was read on TradingView (defaults: key 1, ATR 10, Heikin Ashi off). Its rules were written out separately and compared with `indicators.ut_bot` on BTC, ETH and SOL at 5m, 15m, 30m and 1h, keys 1 to 3, with and without Heikin Ashi: 205,482 signals, none different. The Dec 22 results stand.
- UT Bot inside the breakout versions, 4 years with fees (`research/ut_bot_breakouts.py`). Default key 1 loses 24-29% a year. Key 3 is close to Supertrend: +28.7% against +23.9% on plain breakouts, +41.7% against +45.6% with weekdays and stop 2.0, but only +3% and +7% in its weakest year (Supertrend: +17% and +27%). No account changed.

## 2026-12-23 (evening): leaning with the market, weekday breakouts

- Owner's idea: read bull or bear from the daily chart, then trade mostly longs or mostly shorts. `research/regime_test.py` tests 8 daily signals.
- **As a forecast they are close to a coin toss.** Since Dec 2022 on BTC, ETH and SOL the call was right about 49-51% of the time for the next day, and 40-51% for the next 30 days. The golden cross was the worst.
- **As a lean it helps a little.** Trading only with the signal, or half size against it, was tried on three versions against compasses that flip at random. On the breakout version one of 24 combinations passed: half size against the coin's 30-day direction, +27.5% a year against +23.9%. On Supertrend 14 the gains were about one point or less. It never rescued the original.
- **More small changes to the breakout version** (26 tried): weekdays only passed (+35.8% a year, better in all 4 years) and stop 2.0 passed (+32.2%). Together: +45.6% a year (+54/+29/+27/+79, worst drop 26%). Weekdays plus the 30-day lean: +36.7% (+47/+26/+30/+45, worst drop 23%).
- New engine rules `lean_days` and `lean_size`, also on the lab's list. Two new paper accounts, each with its own freeze: "breakouts, leaning with the market" and "breakouts, weekdays, stop 2.0".
- About 300 combinations were tried in all today on the same four years, so expect live results below these numbers.

## 2026-12-23 (later): one-change ideas, breakout account, forward tests

- `research/idea_test.py`: small one-rule changes to the owner's method, 4 years with fees, each year fresh. Every idea is compared with 24 coin-flip filters, because dropping trades from a losing strategy always looks like an improvement. The pass rule was written before the results: better than its base in both halves, better than every coin flip, and at least 15% a year. About 170 tests in three rounds.
- **Best find: only trade when price breaks out of its last 10 or 20 days' range.** Alone it takes the original from -83% a year to about +9%. With the exit on the 30-minute signal as well: 10 days +23.9% a year (+32/+24/+17/+22, last year first, worst drop 29%), 20 days +25.6%. Lengths from 7 to 30 days made +16% to +26%. Found after many tests, so partly luck; the forward test decides.
- Nothing beat the filtered Supertrend 14 version (+51.6% a year); adding rules to it did not help.
- **Shorts only, backtested** (`research/shorts_test.py`): 32 fresh 43-day stretches, 4 winners, median -11.1%. It won 3 of 5 when coins fell more than 20%, and 1 of the other 27. Before fees it was already slightly negative.
- New engine rule `range_break_d`, also added to the lab's list, so the weekly self-study can try it. New paper account "breakouts only (10-day range)". Longs only is back for reference.
- Forward tests: `freeze` now supports later accounts (`frozen-sides.json`, `frozen-break10.json`). The first freeze is untouched.
- Bug fixed during the work: round 2's coin-flip filters skipped the breakout rule. Rerun; the same versions still passed.

## 2026-12-23: losing accounts reviewed, longs-only retired

- Retired at the owner's request ("cut off the losing strategies"): the original method with longs only. It was down 15.5% since Nov 9 and lost in each of the last 4 years with fees (about -51% a year). Shorts-only stays as the comparison, although it also lost in all 4 years.
- Seven other accounts were slightly negative since Nov 9 (0% to -2%, 8 to 24 trades). Kept: the six on the owner's method made 19% to 67% a year over their last 2 years with fees, and the imported one had been live for 2 days.
- Drop check: the desk lost about $2,600 (4.6%) in 7 days because BTC, ETH and SOL bounced 9% to 15% while the filtered accounts only shorted. All 106 stop-outs that week were reached in fresh Coinbase candles, and the cached closes matched.

## 2026-12-22 (evening): shorts-only and longs-only accounts

- New optional entry filter `side_only` (1 = only buys, -1 = only shorts). Two paper accounts added at the owner's request: the original method with shorts only and with longs only, replayed from the desk's first day and kept out of the weekly shake-up. Supertrend stays the signal.
- `research/side_test.py`, each year fresh with fees, last year first. Original: shorts only -40/-64/-68/-80%, longs only -53/-70/-32/-41%. Supertrend 14: both sides +127/+22/+21/+58% (51.6% a year), longs only +22/+24/+18/+40% (25.9%), shorts only +85/-1/+1/+13% (20.0%).

## 2026-12-22 (later): UT Bot Alerts tested

- The owner thinks their TradingView indicator was UT Bot Alerts. Added as signal kinds `ut_bot` and `ut_bot_ha` (Heikin Ashi), written from its published rules, not yet compared with the original script on a chart. No running account changed.
- `research/ut_bot_test.py`, 4 years with fees, 8 signals in 3 setups (`reports/luck/ut_bot.json`). With the top filters: Supertrend 14 +50.7% a year, Supertrend 10 +35.2%, best UT Bot (key 3, Heikin Ashi) +30.8%, UT Bot at its default key 1 -10.6%. Without filters every signal lost 56-71% a year. The best UT Bot setting is picked after the fact, so its number is flattered.
- `research/paper_run_in_context.py`: the original version is up 51% on paper since Nov 9 (135 trades). In the 32 earlier 43-day periods, each started fresh, it lost in 29 and its best was +19.5%.

## 2026-12-22: luck test, overfitting test, frozen settings

- `research/luck_test.py`: 1,154 versions of the owner's method over 4 years with fees. Results in `reports/luck/luck.json`.
- **Luck test: not passed.** The best version made 59.0% a year. With every version's edge removed, the best of 1,154 still typically made about 51% a year. Chance of a lucky best this good: about 40% on plain returns, 17-20% when adjusted for each version's volatility. The usual bar is under 5%.
- **Overfitting test: passed.** Picking the best version on half the data landed in the bottom half on the other half in 11% of 12,870 splits (3% when picking by risk-adjusted return). The pick's median return fell from 67% a year to 24% on the unseen half.
- Limits: the grid was drawn up after these 4 years had already been studied, and many versions are close copies or clear losers, which makes the overfitting test easier to pass. Only new data is a clean test.
- `tradedesk/freeze.py` and `python -m tradedesk frozen`: the 18 accounts on the owner's method are frozen from 2026-12-22 22:40 UTC. `save_roster` refuses changes to their settings. The main account is Supertrend 14 (named before the results were known), with no verdict before 30 closed trades.
- Correction to the 2026-12-06 stop-loss entry: stop 2.0 beat 2.5 in 3 of 4 years for the top version (all 4 for Supertrend 14), and 1.5 was mixed, not worse in every case.

## 2026-12-21 (later): owner changes, drop check, 4h ATR trailing variants

- Retired at the owner's request: "chop + 4h trend + stop 2.5" (-0.6%/yr over 4 years) and "EMA pullback 1h" (-43%/yr over 4 years). Started "Quiet Break v2 Weekdays" (imported, passed its 2-year test).
- Drop check: all 319 trades of the last 30 days match the candles (entries and stops). The owner's family lost about $1,060 in 30 days for a real reason: a falling market with sharp bounces, shorts only (4h trend gate), 115 of 179 trades stopped out. Sixteen accounts share about 36 distinct entries.
- Library strategies can now use the optional entry filters (`adx_min`, `weekday_only`, `trend_gate_h`, ...); off unless set.
- 4-year screen of 40 library strategies: none new passed the bar. 4h ATR trailing was the steadiest (positive every year). Three variants added: stop 2.5, weekdays only, and slower (16 bars, stop 3.5).
## 2026-12-21: audit — candle data repaired, results corrected

- **Bug: incomplete candles were cached forever.** The paper desk fetched each candle right after it closed, sometimes before Coinbase had finished it, and never fetched it again. Since Nov 1 about 1 in 5 BTC 5-minute candles differed from Coinbase's final data (median 0.01%, worst 2.7%; one zero-volume placeholder). Some stops and entries were judged on wrong highs and lows. Fix in `paper._bars`: the last 6 candles are fetched again on every update, and the last 2 days once an hour (this also covers time the computer was off). Fresh candles replace cached ones (`paper._merge`, `tests/test_candle_refresh.py`).
- **Cache repaired** from Oct 1 with Coinbase's final candles (old files kept in `data/backup-1221/`). Every account was replayed. The desk's open accounts went from +$5,687 to +$4,502; most accounts were flattered by the bad candles, and the original 4-TF account went up.
- **Long-term results refreshed**: new `python -m tradedesk longterm` writes 2-year results with fees for every running account to `paper/longterm.json`. It had not run since Nov 27, so newer accounts showed none. It now runs in the background after each weekly shake-up.
## 2026-12-06: every account from day one, sturdy Supertrend accounts, ChatGPT batch 2

- **Every account now shows results from the desk's first day** (owner's request). Accounts that joined later are replayed from that day on real Coinbase prices with the same fees, risk and leverage. `start.json` keeps each account's real join time under `live`. Account details say which trades are a replay, and the weekly shake-up still counts an account's age from when it really joined. Tests: `tests/test_backfill.py`.
- **4-year study of the owner's method** (2 of the 4 years were never used for tuning). The top account (ADX 30, weekdays) returned +103%, +18%, -6.6% and +51% by year. Its 5 best trades made more than all its profit every year. Volume at 1.8x average roughly doubled returns and cut drawdowns compared with no volume check. Supertrend length 12 to 16 with ADX 25 or 30 had no losing year.
- **Stop study**: winning trades almost never went more than 1x the stop distance against the position (the worst was 0.98x; 90% of winners stayed under 0.77x). Stops of 1.0 and 1.5 ATR did worse, cutting big winners short. A 2.0 ATR stop did better than 2.5 in every year.
- **Two new paper accounts**: "Your method · sturdy (Supertrend 14)" and "sturdy + tighter stop 2.0".
- **ChatGPT batch 2** (15 research-based strategies) was submitted to the import test.
## 2026-12-05 (later): buy and sell chart

- New `/api/signals`: one coin's candles at 5m, 15m, 1h, 6h or 1D, with every paper entry and exit of one account (or all), so the phone can show where each strategy bought and sold. Step back through history with `end`.
- Tests: `tests/test_signals.py`.
## 2026-12-05: your own paper trades, exit study, ChatGPT batch

- **Manual paper trades** (`tradedesk/manual.py`). The owner can close any open paper trade from the app, at the live price seen at the tap. The close is booked on that account's next bar (5 minutes for fast accounts, the next hour for slow ones). The owner can also open a trade in a new "My trades" paper account: pick the coin, long or short, a required stop (1-5%) and an optional take-profit. It fills at the tapped price on the next 5-minute check, with the same 1% risk and 1.5x leverage limits and fees. Requests are stored in `state/paper/manual.json` and replayed, so every account stays a deterministic replay. "My trades" is protected from the weekly shake-up and gets the same share of the budget as every account. API: `POST /api/trade/close`, `POST /api/trade/open`. Paper only: nothing is sent to an exchange.
- **Exit options** in `portfolio.run`, all off unless a strategy's params set them: `be_r` (move the stop to break-even once up that many times the starting risk), `trail_r` + `trail_from_r` (trailing stop), and `giveback` + `giveback_from_r` (exit after giving back a share of the best move). Closed trades now record `mfe` (best move in favour).
- **Exit study** on four of the owner's best accounts: 8 exit styles each, 2 years with fees. Tighter exits mostly did worse. The method makes its money from a few long-running winners, and trailing or giveback exits cut those short. For example, the strong-trend weekdays account made +63%/yr with its own exits and +9% to +32%/yr with trailing or giveback exits. Break-even at 1R kept about the same return and lifted the win rate from about 35% to about 58%. Two forward tests were added as sub-accounts:
  - safe spin-off + skip quiet + wide trailing stop (3x risk, from 2x up): +73.9% / +31.5% vs the parent's +70.8% / +24.4%;
  - strong trend + 2-bar exit + skip quiet + break-even stop: +71.1% / +21.5% vs +68.2% / +24.0%, winning 61% of trades instead of 37%.
  These are the 1-2 best of 32 tests, so they may be luck; the paper forward test decides.
- **ChatGPT batch**: 18 imported strategies tested. One passed the 15% bar: "1h Quiet-to-Channel Break" at 20.1%/yr. Its two years were very uneven (-5.4% last year, +52.5% the year before), so treat it with care. It waits for the owner's Start tap. The other 17 made between -16.6% and +11.8% a year.
- Tests: `tests/test_manual.py` (owner close, close never hits a later trade, order fill and stop, store checks, break-even, trailing stop, giveback). 84 pass.

## 2026-12-01: S&P 500 bar (owner)

- The owner does not want strategies that make about what the S&P 500 does (~10% a year) for crypto's extra risk.
- `tradedesk/rotation.py`: every weekly pick, fast or slow, must now average at least `MIN_YEARLY_PCT` (15%) a year over the last two years with fees. `long_check` now runs two years and returns the compounded yearly rate. Before this, only fast picks were checked, and only for a positive last year.
- All accounts were re-tested over two years with fees. Nine averaged under 15% a year and were retired (their paper P&L, about +$100 in total, leaves the totals):
  - month-boundary continuation 0.7%;
  - vol-managed trend 1.0%;
  - trend ensemble 2.4%;
  - vol-filtered breakout 2.7%;
  - hourly momentum 4.4%;
  - US-hours follow-through 8.0%;
  - the 7-strategy basket 11.9%;
  - your method with chop + 4h trend + wide stop + exit confirm 12.0%;
  - 4h Donchian 13.6%.
- Not cut, and flagged to the owner instead:
  - the owner's original 5-minute method (-83% a year in the test);
  - EMA pullback (-55% a year), which the owner chose to restore;
  - the $100 pilot mirror (3% a year), which is outside the budget split.
- With 19 accounts sharing the $50,000 instead of 28, each account's dollar figures scale up by about 1.47x. Percentages are unchanged.
- Tests: two new rotation tests (an S&P-like 12% a year is rejected; slow picks face the same bar). 67 pass.

## 2026-12-01: rebound plan (basket account, quiet-market filters, stop-streak pause)

- The losing week was sideways chop after a big fall. 88 of the last 95 trades were shorts, and stops were hit 40 times (-$721), against 14 the week before.
- New `tradedesk/basket.py`: one account runs several slow strategies. On each coin the first member to signal opens the trade, and that member's own exit rule and stop manage it.
- Seven daily and 4-hour accounts traded almost never, holding about $12,500 idle. They now run inside one basket, "Basket: 7 slow trend strategies". 2-year test with fees: +12.9% last year, +10.7% the year before, worst drop 7.5%. Their old accounts are retired; all seven had $0 results.
- New backtester option `stop_streak` / `streak_pause_h`: after N stops in a row on one coin, the account opens nothing new on that coin for a while. Tested on 12 fast accounts over 2 years with fees. It helped little: the best setting (2 stops, 48 h) beat the original in both years on 7 of 12 accounts, mostly by small margins. Only one new account uses it.
- The six freed shares went to new paper accounts. Each beat its parent in both years of the 2-year test with fees and made fewer trades (so less fee drag). Five of the six are versions of the strong-trend (ADX 30) method:
  - strong trend + 2-bar exit + skip quiet markets;
  - safe spin-off + skip quiet markets;
  - strong trend + 2-bar exit, weekdays only;
  - strong trend + stop 2.5 + skip quiet markets;
  - strong trend + stop 2.5, weekdays only;
  - strong trend + stop 2.5 + pause after 2 stops.
- "Skip quiet markets" means `min_atr_frac` 0.005: no new trade when bars are under 0.5% of price.
- The account count stays at 28 sharing the budget, so no existing account's dollar history changed.
- The EMA pullback account is back on paper at the owner's request, with its history kept.

## 2026-11-30: phone alerts, weekly summary, live trade chart

- New `tradedesk/alerts.py`. After each paper update the desk writes `state/alerts.json`, which the phone app turns into notifications. It alerts on:
  - a closed trade that made 2% or more of its account;
  - a closed trade that lost 1.25% or more, which only happens when a stop slipped or the price gapped past it;
  - an open trade that is up 2.5% or more, once per trade.
- When sister accounts take the same trade, they share one alert. The first scan only records existing trades, so it sends nothing. Trades that closed more than 6 hours ago never alert.
- The weekly summary is written after the Monday shake-up (or 3 hours after its time slot if the shake-up did not run) to `state/weekly/<week>.json`, and it sends one alert. It covers:
  - the week's change, trades, win rate and fees;
  - the best and worst accounts, and the biggest win and loss;
  - which strategies were cut or added, and what the desk learned.
- The weekly totals count only the accounts running now. Accounts retired that week are listed separately and are not counted.
- New `tradedesk/livechart.py` gives the phone the candles around one trade, plus its entry, stop and take-profit. It reads the latest Coinbase spot price from public data, with no keys.
- New API routes: `/api/alerts`, `/api/weekly`, `/api/trade_chart` and `/api/price`. An unknown account or trade now returns 404 with a reason instead of "desk busy".
- None of this can place an order or change a rule.

## 2026-11-27: realistic spot fees, $100 pilot mirror, phone check-in

- Spot fees raised to 1.20% taker / 0.60% maker, the highest published Coinbase Advanced rate for the lowest volume tier (published 2026 figures range from 0.60% to 1.20% taker). Perp fees stay at 0.06% or $0.15 per contract, above every published rate.
- The pilot mirror is now $100 and runs daily momentum (90 days, 2.5 ATR stop). Its old trend ensemble lost money in both test years at spot fees; this was the only kind of strategy that stayed positive at $100 with these fees. It buys only, so it waits while coins fall.
- The phone API records which device last connected (device name and time, never the token) in state/app/clients.json.

## 2026-11-25: paper accounts no longer freeze after a 10% dip

- The per-account drawdown brake on paper accounts is off (owner's request). It froze the owner's original account on Nov 20 for good, because nothing ever resumed it, so it missed every trade after. Paper accounts replay from their start, so the account's result now includes those trades.
- The owner's drawdown rules (7.5% / 10% / 15%) are unchanged and still guard the real-money side, and the whole paper desk still turns the kill switch on at 15%.

## 2026-11-25: full audit, equal-start replay, year-check fix

- Every account replayed from the desk's first day (Nov 9) so new accounts are compared fairly with the owner's original. The original is still first over that window (+35% in the replay), but loses 73% and 89% over the last two full years.
- Fixed the weekly rotation's one-year check: it ran with the paper drawdown brake on, so the first 10% dip froze the test for the rest of the year. It passed a 1h+30m swing that loses 41% a year and rejected v2 versions that make 50-90%. The check now runs without the brake (as the lab already did). New test.
- Retired the 1h+30m swing (added by the faulty check) and the 1h EMA pullback (long-term loser). Added two chop accounts that only trade strong trends (ADX 30+), which improved all three chop accounts in both test years.

## 2026-11-19: sweep of every paper account, losing chop versions removed
- Backtested all 31 accounts with costs on the last year, the year before and the last 90 days.
- Removed at the owner's request: the plain chop version (0 of 10 paper trades won, -58% last year), the
  chop + 4h trend versions without the volume filter (weekdays, ADX 20, wide stop: 0 of 10 paper trades won
  between them), chop + 4h trend + volume (-3.5% last year, 38% worst drop) and the spot rotation (lost in
  every window).
- Lesson: the chop rule only helps on top of the v2 filters (1.8x volume, ADX 20, skip quiet markets, wide
  stop). Without the volume filter the confirmed entry comes late, after the move, and gets stopped out.
- Two new sub-strategies of the owner's method: v2 + chop rules (+49% / +15% / +16%) and v2 + 2-bar exit
  (+57% / +5% / +12%), last year / year before / last 90 days, with fees.
- Shake-up picks: a fast pick must also make money over the last year, every pick must have made money on
  its test, and no pick may copy a running account's settings.

## 2026-11-15: \$50,000 paper budget, owner's rules on paper, 20 new accounts
- `paper_total_usd` (default \$50,000) is split evenly across the paper accounts (the \$50 pilot mirror keeps
  its own \$50). Accounts are still simulated at \$10,000 and shown at their share: every trade and every
  percentage is unchanged, only dollar amounts scale.
- Paper accounts follow the owner's `risk_pct` (never above 1%) and `max_trades_per_day` (per account, from
  2026-11-15 on, so no past trade is removed).
- 20 new paper accounts picked by a two-year test with costs, grouped into categories (`category` in the
  roster); the owner's method family grows to 9.

## 2026-11-14: the owner's method gets a family
- MTFQuick: `entry_confirm` (agreement must hold k closed bars), `exit_tf` (exit on the 30m or 1h flip),
  `chop_mode` (after 2+ 1h flips in 24h, trade only 4h+1h agreement and exit on 1h). All off by default.
- Three sub-strategy paper accounts beside the protected original: chop rules; + 4h trend and 1.8x volume;
  + a 3.5x ATR stop. Account pages list the family (`family` in the roster, `/api/account`).

## 2026-11-14: lab, realistic costs, account detail
- `tradedesk/lab.py`: diagnoses the top strategies over a year with costs, grows versions one change at a
  time, checks each on the year before (holdout) and a shadow run since paper start, and carries winners
  into the next generation and the weekly shake-up.
- Costs: perp fee is now 0.06% or $0.15 per contract, whichever is larger; stop exits pay 0.04% slippage.
- `/api/account`: how each account trades (leverage, shorting, size, cost per trade), plain-English
  explanation, stats, splits and the lab. New `trend_gate_h` switch for higher-timeframe trend filters.

## 2026-11-13: strategy bank, first batch
- `tradedesk/library.py`: 26 researched strategies (daily momentum, 4h breakouts and trails, hourly pullbacks,
  volatility and seasonality rules, 15m/5m breakouts), untested until the desk tests them; they join the
  weekly shake-up pool. Pair trades and data-dependent ideas are parked.
- Winner improvements as off-by-default switches on EMA pullback and 4-timeframe alignment; the study tests
  them as v2 challengers.
- `indicators.py`: ADX, MACD. Fix: the study's weekday tag counted Fridays as weekends.

## 2026-11-13: study and improve
- `tradedesk/study.py`: tags every paper trade with its market context (session, weekday, trend, volatility,
  coin, side), reports where each account makes and loses money, and builds improved versions of winning
  accounts (one setting changed, or skipping a losing group), judged on data the parent never paper-traded.
- The weekly run studies first; qualified improvements compete for open slots as "v2" accounts.
- Only losing accounts can be cut. Family memory now counts running accounts too.
- `tradedesk/library.py` and `research/strategy_bank/` for researched strategies; `python -m tradedesk study`.

## 2026-11-09: weekly paper shake-up
- `tradedesk/rotation.py`: every Monday the desk ranks the paper accounts, retires the bottom three
  (after a 6-day fast / 27-day slow trial; the $50 pilot mirror is protected), tests up to three
  settings of every strategy family on recent data with costs, and starts the best three as new paper
  accounts. Retired results stay in the all-accounts total and feed a per-family memory.
- Paper accounts now live in `state/paper/roster.json`; retired ones in `state/paper/retired/`.
- `python -m tradedesk rotate` (`--dry-run`, `--force`), `GET /api/rotation`, skill `trading-rotation`.
- New `pb_fast_scalp10` account (trades about every 10 minutes, small size). Fast-account notes now
  state their real trade frequency.

## 2026-11-09: paper trading started
- `tradedesk/paper.py`: five paper books on the research portfolio engine, replayed hourly from a fixed
  start (2026-11-09 07:00 UTC). Same code as the backtest.
  - perp books ($10,000 each): trend ensemble, vol-managed trend, vol-filtered breakout
  - spot books: weekly rotation ($10,000) and a $50 spot pilot mirror
- `portfolio.run`: `close_at_end=False` keeps positions open for paper; `kill_at` flattens and blocks entries.
- The desk runs the paper books every hour. The phone API shows total paper equity and each book.

## 2026-11-09: Ultimate Claude Trading Skill
### Added
- **Accounting:** `tradedesk/portfolio.py`, a shared mark-to-market ledger (cash, positions, fees, signed
  funding, whole contracts, gross-exposure caps, drawdown tiers).
- **Statistics:** `tradedesk/metrics.py`
  - Sharpe, Sortino, Calmar, ES5, underwater time
  - hourly and daily drawdown on marked equity
  - block bootstrap, deflated Sharpe
- **Strategies:** `tradedesk/candidates.py`: vol-managed trend, vol-filtered breakout, weekly strength rotation.
- **Research:** `research/corrected_tournament.py`
  - leak-free walk-forward (1,095-day train / 180-day test)
  - benchmarks, risk-matched buy-and-hold
  - cost, risk and drawdown-policy stress
  - experiment registry
- **Reporting:** `research/summarize_corrected.py` (ranking with a deflated Sharpe across all trials) and
  `research/make_charts.py` (SVG evidence).
- **MNQ:** opening-range experiment (Pine v6, Python parity, synthetic tests).
- **Docs:** methodology, math, risk, setup, sources, funding, ORB, security, contributing.

### Changed
- **Desk:** owner drawdown tiers (7.5% warn → half risk, 10% block, 15% flatten + halt) on **marked**
  paper equity. Default risk is 0.5% per trade.
- **Reports:** old reports moved to `reports/legacy/` as HISTORICAL LEGACY RESULTS (closed-trade drawdown).

### Results
- 77 trials registered. All candidate/market pairs were positive OOS, but none is statistically proven
  (deflated Sharpe < 0.95). Spot versions are cost-fragile.

## 2026-11-07: initial release
- tradedesk engine, 8 Claude Code skills, blueprint, first tournaments.
