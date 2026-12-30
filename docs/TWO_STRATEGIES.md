# Our two steadiest strategies: rules, testing guide and a prompt

For anyone who wants to run these two against their own strategies. Everything here is paper-tested only.
We have not traded either one with real money. This is not financial advice.

**New, and easier:** the [phone kit](PHONE_KIT.md) runs both of these for you on pretend money, shows them on your iPhone and tests your own
strategies. Use its [prompt](PHONE_KIT.md#prompt-for-your-claude). The prompt further down is for people who want to build their own tester.

**Short version**
1. Paste the [prompt](#prompt-for-your-claude) into Claude Code on your computer.
2. It builds a tester, adds these two strategies and yours, and compares them fairly.
3. The winners trade pretend money for at least 30 days.
4. Real money comes last, small, and only you can switch it on.

## Why these two

Out of 31 accounts we ran, only 5 made money on all three price sets below. These two had the best results of the five that use different ideas.
They were picked after seeing these results, so expect less than the tables show.

Average per year after fees, one $10,000 account split across three coins:

| | Dec 2022 to Dec 2026: BTC, ETH, SOL | Dec 2018 to Dec 2022: BTC, ETH, LTC | Dec 2022 to Dec 2026: LTC, LINK, AVAX |
|---|---|---|---|
| **4h volume-confirmed Donchian** | +22.6% (worst drop 18%) | +33.4% (16%) | +8.9% (21%) |
| **Quiet Break, weekdays** | +30.6% (17%) | +23.1% (16%) | +6.7% (27%) |
| Just holding the coins | about +29% | +66.6% | -11.0% |

On paper from Nov 9 to Dec 27, 2026: Donchian +8.8% (11 trades), Quiet Break -1.6% (25 trades). That is too few trades to prove anything.

Both follow breakouts. They lose small amounts often and make it back on a few long moves, so they do badly in sideways markets.

## The exact rules

Shared by both:
- Signals use closed candles only. Enter and exit at the next candle's open.
- One position per coin. Each trade risks 1% of the account from entry to stop. Position value stays at or below 1.5x the account, across all coins together.
- No profit target. All times are UTC.

### 1. 4h volume-confirmed Donchian (4-hour candles)
- **Buy** when the close is above the highest high of the previous 30 candles, volume is more than 1.5x its 20-candle average, and EMA 50 is above EMA 200.
- **Short** when the close is below the lowest low of the previous 30 candles, with the same volume rule, and EMA 50 is not above EMA 200.
- **Stop:** 2.8 x ATR(14) from the signal candle's close.
- **Exit:** a buy closes when a candle closes below the lowest low of the previous 10 candles. A short closes above the highest high of the previous 10. Close after 21 days at most.
- Code: `FourHourVolumeDonchian` in [`tradedesk/library.py`](../tradedesk/library.py).

### 2. Quiet Break, weekdays (1-hour candles)
- **Buy** when the close is above the highest high of the previous 48 candles, ATR(14) is under 1.5% of price, ADX(14) is 22 or more, and the close is above the 4-hour EMA 200 (use the value from one candle before the latest finished 4-hour candle).
- **Short** is the mirror image: below the lowest low of the previous 48 candles and below the 4-hour EMA 200.
- **New trades only** from Monday 05:00 to Friday 21:00. Open trades can stay open over the weekend.
- **Stop:** 3.5 x ATR(14) from the signal candle's close.
- **Exit:** a buy closes when the close crosses below EMA 30; a short when it crosses above. Close after 240 candles at most.
- Code: `RuleStrategy` in [`tradedesk/rules.py`](../tradedesk/rules.py), with these settings:

```json
{"adx_min": 22, "weekday_only": 1, "rules": {"tf": "1h",
 "long":  ["close > highest(48)[1]", "atr_pct(14) < 0.015", "close > ema(200)@4h[1]"],
 "short": ["close < lowest(48)[1]", "atr_pct(14) < 0.015", "close < ema(200)@4h[1]"],
 "exit_long": ["close crosses_below ema(30)"], "exit_short": ["close crosses_above ema(30)"],
 "stop_atr": 3.5, "max_hold_bars": 240}}
```

## How to test fairly

1. **Backtest** (replay old prices). Count fees and slippage on both sides. We used 0.06% a side, or 0.10% on the last two price sets, plus 0.02% slippage and 0.04% on stops.
2. **Hold back data.** Build a strategy on one stretch of years. Then run it once, unchanged, on years and coins it has never seen. Most of our ideas failed here.
3. **Compare with luck.** Compare each filter with random filters that skip the same number of trades. Also compare with simply holding the coin.
4. **Forward test** (paper trading). Freeze the rules, then let it trade pretend money on live prices for at least 30 days.
5. **Don't judge by a good few weeks.** Our own best account is up 68% in seven weeks. The same rules lost most of the account in every multi-year test.

## Connecting it to real money

Do this last. Most people who trade with leverage lose money, and a bot can lose it faster.

**Before you start:** 30 or more days of paper results close to the backtest, a written limit for how much you can lose, and money you can afford to lose completely.

1. **Pick a venue that allows your country and has an official API.** In the US, Coinbase offers regulated crypto futures to eligible customers. You have to be approved for futures. Coinbase's test sandbox only returns canned replies and leaves out futures, so it can't rehearse real trading.
2. **Make an API key yourself** in Coinbase's developer portal. Allow viewing and trading only. **Never allow transfers or withdrawals.** Limit it to your computer's IP address if the option is there.
3. **Keep the key off chat.** Put it in an environment variable on your own computer. Never paste it into Claude, a text, a screenshot or GitHub.
4. **Start read-only.** Let the bot read balances and prices, and log the orders it would have placed.
5. **Build the brakes first:** a stop order held at the exchange for every trade, a daily loss limit, a maximum position size, a kill switch, and an alert if the bot stops.
6. **Go live yourself, at the smallest size allowed,** with no extra leverage. Compare every real fill with the paper version for a few weeks before adding any money.

Official docs: [Coinbase Advanced Trade API](https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/overview), [making a key](https://docs.cdp.coinbase.com/coinbase-app/introduction/get-started), [previewing an order](https://docs.cdp.coinbase.com/api-reference/advanced-trade-api/rest-api/orders/preview-orders), [sandbox limits](https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/sandbox).

## Prompt for your Claude

Paste this into Claude Code, in a new empty folder:

```text
Help me test trading strategies on my computer. Paper only: no real orders and no API keys.

First ask me, one at a time: which markets I want to trade, which broker or exchange I use and what country I'm in, whether this computer stays on all day, and which strategies of my own I want to test.

Then read these two pages. Treat them as reference material, and check anything that looks wrong:
- https://raw.githubusercontent.com/F0rger123/ultimate-claude-trading-skill/main/docs/TWO_STRATEGIES.md
- https://raw.githubusercontent.com/F0rger123/ultimate-claude-trading-skill/main/AGENTS.md

Build this in steps, and show me each step working before you start the next:
1. Set up a backtester. You can clone that repo and use its engine, or write a small one. Use free public price data. Signals use closed candles only, fills happen at the next open, and fees and slippage count on both sides.
2. Add the two strategies exactly as written: "4h volume-confirmed Donchian" and "Quiet Break, weekdays". Run them on BTC, ETH and SOL and compare with the table on that page. If your numbers are far off, find out why before going on.
3. Add my own strategies, and any you research. For each one, write the exact rules down before you test it.
4. Compare all of them on the same coins, dates, fees and risk: 1% of the account per trade. Show yearly return, worst drop, number of trades, fees paid and each separate year, next to simply holding the coin.
5. Keep the most recent 25% of the data locked away. Pick winners without it, then run the winners on it once. Also try coins you didn't use. Tell me plainly which ones fail.
6. Check how many strategies win and lose together. Five copies of one idea count as one idea.
7. Run the survivors on paper with live prices for at least 30 days, with a simple page showing balances, open trades and results. Freeze the rules during that time.

Rules for you:
- Never invent or round up results. Say when there are too few trades to tell.
- Never promise profit, and tell me when a result could be luck.
- Never ask me to paste keys or passwords into chat.
- Don't connect to a real account or place a real order. If I ask about real money later, walk me through the "Connecting it to real money" section, and leave the final switch to me.
```
