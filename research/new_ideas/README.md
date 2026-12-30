# New ideas, December 30, 2026

The owner asked for ideas the desk had never looked at. About 90 were tested, most of them once at settings fixed in advance. Paper research only. Everything here is a replay of old prices with fees; none of it is a promise.

**Rules written before the results:** at least 15% a year over eight years, money made in both halves, at least 6 of 8 years up, still positive at double costs, and better than 99% of random versions of itself.

| Idea | Result |
| --- | --- |
| **US buyers paying more** (Bitcoin on Coinbase against Binance) | **Passed.** Now `tradedesk/premium.py` |
| **Coins near their high** (buy the 4 nearest, short the 4 furthest, of the 20 most traded) | **Passed.** Now `tradedesk/nearhigh.py` |
| The best five on 10 to 20 coins | More in 2019-2022, less since. The three coins the desk uses did better per worst drop |
| Who is the aggressor, buyers or sellers | Breakouts with sellers in charge make almost nothing, but skipping them does not raise the total |
| Other coin-against-coin rankings (13) | Failed. The 14 and 28-day strongest coins stopped working after 2022 |
| Buying crashes, riding or fading spikes (12) | Failed. Too small after fees |
| Weekends, Mondays, month ends, hours of the day | Failed. The evening hours do rise, but fees are larger than the move |
| Shorting newly listed coins | Failed. One year lost 79% |
| Stocks, gold, bonds, oil: trends, dips, breakouts (20) | None reached 15%. Buying weak closes on SPY and QQQ made 11 to 12% a year since 2007, but only 1 to 5% over the last three years with real order times |

## The two that passed

**US buyers.** All 56 versions of the two averages made money in both halves. The real dates beat all 3,000 random ones. In the desk's own fair test it passes 6 of 6: +26.0%, +13.7% and +20.1% a year on the main, older and other coins, worst drops 11%, 23% and 14%. It lost 13% in 2022.

**Coins near their high.** All 17 versions of the daily rule made 19% to 43% a year at full size, and the first test beat all 150 random pickers. The desk runs it at 70% size: about 23% a year, worst drop 37%, 10% down in 2022. The coin list is made month by month from what was traded then, and coins that later died are in it. Weak points: many of these coins are hard to short from the US, shorts are assumed to cost nothing to hold, and the best years were 2019 and 2020.

**Together with the best five** (`together.py`, August 2019 to December 2026, the desk's own engine):

| | A year | Worst drop | Losing quarters |
| --- | --- | --- | --- |
| Best five | 23.9% | 18% | 8 of 29 |
| Best five plus both, one seventh each | 22.9% | 12% | 7 of 29 |

The yearly gain hardly changes. The falls get smaller, because the second account moves almost independently of the best five (0.07) and the first only partly with them (0.51).

**Caution:** the best results out of 90 tries look better than they are. Both accounts were behind on paper from November 9 to December 30: about 0% and -8%.

## Run it again

Needs `numpy`. Work inside this folder. `get_prices.py` takes about 15 minutes; it reads public prices and needs no key.

```
python get_prices.py
python make_trades.py
python coins_calendar_premium.py
python more_coins_flow_crashes.py
python premium_break.py
python premium_luck.py
python near_high_trades.py
python near_high_daily.py
python other_markets.py
python stock_dips.py
python together.py
```

`premium_break.py` must run before `premium_luck.py`. The Coinbase candles come from the desk's `data/` folder and need to go back to 2019 for the full result.
