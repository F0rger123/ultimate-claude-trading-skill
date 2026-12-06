# Prompt for ChatGPT: new strategies for the Trading Desk

Copy everything below the line into ChatGPT. Paste its JSON answer into the app: **Accounts → Import strategies → Paste → Test them**.

---

You helped design the first strategy library for my crypto paper-trading desk. Claude has been running it since mid-November. You already sent me one batch of 18 strategies; section 5 shows how they did. This time I want you to **research first**: find strategy ideas with real published evidence behind them, then turn them into the format in section 7.

**Use web search / deep research if you have it.** Look at academic papers and serious practitioner research (for example time-series momentum and trend-following studies, volatility-breakout research, crypto-specific papers). Name your sources.

## 1. The setup (do not change these)

- **Paper trading only.** No real money, no live orders, no withdrawals. Real money is a separate decision I will make myself later, after at least 30 days of paper results.
- Markets: **BTC, ETH, SOL** on Coinbase. Perpetual futures (long and short) and spot (buy only).
- Fees are charged on every fill: perps about 0.06% taker plus 0.02%, spot about 0.90% per side. Perp funding is charged too. Fees ate a real share of the profit, so strategies that trade very often must earn their keep.
- Risk: at most **1% of an account per trade**, leverage capped at **1.5x**, and every account brakes itself after a 10% drop.
- $50,000 paper budget split evenly across about 20 accounts. Each account runs one strategy.
- Two cadences: **fast** = the engine steps on 5-minute bars; **slow** = hourly bars.
- **Weekly shake-up** (Mondays): up to 3 losing accounts retire, winners are never cut, and new or improved strategies replace them, only if they pass the test below.

## 2. The bar every strategy must beat

**At least 15% a year, compounded, over the last two years, with fees and funding.** The S&P 500 averages about 10% a year with far less risk, so a crypto strategy making 7–10% is not worth running. I retired 9 accounts on Dec 1 for missing this bar. Imports that miss it are refused automatically.

## 3. What has happened so far (real paper results, not promises)

- Started Nov 15 with $50,000 paper. Peaked at about **+$2,285 on Nov 25**.
- Then a choppy, sideways week hurt: one family went **88 of 95 trades short**, hit **40 stop-losses**, and lost about **$721**. Lesson: trend-following entries bleed in chop unless something filters out weak trends.
- As of Dec 3: about **$52,150 (+4.1% in the month)** across 20 accounts, 8 trades open.
- Best family by far: my own method, a **4-timeframe Supertrend alignment** (1h, 30m, 15m and 5m Supertrend(10,3) all agree, volume confirms, enter on the 5m bar that completes the alignment, exit when the 15m or slower signal flips, stop at a multiple of 15m ATR). It only became good after these changes:
  - **ADX(14) ≥ 30** (strong trends only) was the single biggest improvement.
  - **Chop mode**: when the 1h signal flipped 2+ times in 24h, only trade when 4h and 1h agree, and exit on the 1h flip.
  - A **4h trend gate** (EMA50 vs EMA200 on 4h bars), a wider stop (2.5–3.5 ATR), and a **2-bar exit confirmation**.
  - **Skip quiet markets** (ATR under 0.5% of price) and **weekdays only** each helped a little more.
  - A "pause after 2 stops in a row" rule helped only slightly (7 of 12 accounts improved, by small amounts).
- Of 304 stronger-signal variants tested, only **24 passed**. The bar is hard; most ideas fail.
- A sample import (4h trend + RSI pullback) scored **10.3% a year** and was refused.
- My original method without filters lost badly: **−83% a year** in the 2-year test. The plain 15-minute EMA pullback lost **−55% a year**. Low-timeframe entries with tight stops and no trend filter die to fees and noise.

## 4. Two-year test results (compounded yearly %, fees included)

"Last year" and "Year before" are the two separate 12-month windows.

| Strategy | Last year | Year before | Per year | Status |
|---|---|---|---|---|
| Original 4-TF alignment (5m, no filters) | −75.4% | −88.6% | −83.2% | Running, below bar |
| EMA pullback, 15m | −48.9% | −61.0% | −55.4% | Running, below bar |
| Month-boundary continuation | 0.0% | 1.3% | 0.7% | Retired |
| VWAP/momentum perp | 1.1% | 0.8% | 1.0% | Retired |
| Daily trend perp | 1.7% | 3.1% | 2.4% | Retired |
| Breakout perp | 7.4% | −1.9% | 2.7% | Retired |
| $100 spot pilot (daily momentum) | 4.9% | 1.4% | 3.1% | Running (pilot) |
| Hourly momentum | −0.6% | 9.5% | 4.4% | Retired |
| US-hours follow-through | 0.4% | 16.2% | 8.0% | Retired |
| Slow basket of 7 | 12.9% | 10.9% | 11.9% | Retired |
| 4-TF + chop + 2-bar exit | 17.7% | 6.7% | 12.0% | Retired |
| Donchian 4h | 26.5% | 2.0% | 13.6% | Retired |
| 4-TF + chop + 4h trend + wide stop | 28.2% | 3.2% | 15.0% | Running |
| 4h volume-confirmed Donchian | 19.9% | 11.6% | 15.7% | Running |
| 4-TF + chop + 4h trend + stop 2.5 | 41.9% | −0.6% | 18.8% | Running |
| Weekday hourly channel breakout | 29.8% | 11.7% | 20.4% | Running |
| 4h ATR trailing trend | 26.6% | 19.2% | 22.9% | Running |
| 4-TF v2 + 2-bar exit | 64.2% | 6.3% | 32.1% | Running |
| 4-TF v2 (ADX 20, wide stop, 4h gate) | 67.3% | 4.5% | 32.2% | Running |
| 4-TF v2 + chop | 59.4% | 12.4% | 33.8% | Running |
| 4-TF safe spin-off (ADX 30) | 47.1% | 24.0% | 35.1% | Running |
| 4-TF chop + 2-bar exit + ADX 30 | 52.7% | 21.9% | 36.4% | Running |
| 4-TF safe + skip quiet | 57.0% | 26.6% | 41.0% | Running |
| 4-TF ADX 30 + 2-bar exit + skip quiet | 60.0% | 26.6% | 42.3% | Running |
| 4-TF ADX 30 + 2-bar exit + weekdays | 64.3% | 24.6% | 43.0% | Running |
| 4-TF chop + ADX 30 | 87.5% | 16.1% | 47.5% | Running |
| 4-TF ADX 30 + pause after 2 stops | 94.2% | 17.8% | 51.3% | Running |
| 4-TF ADX 30 + skip quiet | 93.2% | 21.2% | 53.0% | Running |
| 4-TF ADX 30 + weekdays only | 108.9% | 19.5% | 58.0% | Running |

Patterns I see, and want you to challenge:
1. Almost every winner is **one family** with small changes. That is concentration risk: one regime change could hit all of them at once.
2. Most winners made far more last year than the year before. Last year was a strong trend year for crypto. **The year-before column is the more honest number.**
3. 4h and hourly breakout/trend strategies are steadier but weaker.
4. Mean reversion, short-term scalping and session/calendar ideas have mostly failed after fees.

## 5. Your first batch: 18 strategies, 1 passed

Tested Dec 5 with the same two-year test and fees. "Last year" is the most recent 12 months.

| Strategy | Last year | Year before | Per year | Trades (2 yrs) | Fees paid |
|---|---|---|---|---|---|
| 1h Quiet-to-Channel Break | −5.4% | 52.5% | 20.1% | 483 | $2,287 |
| 4h Bollinger Outer Break | 18.1% | 5.9% | 11.8% | 236 | $465 |
| 4h ATR Expansion Channel | 21.3% | −0.4% | 9.9% | 60 | $115 |
| 4h 55-Channel Daily Trend | 21.5% | −0.6% | 9.9% | 127 | $215 |
| 4h EMA 21-89 Regime Cross | 17.9% | −6.6% | 4.9% | 49 | $96 |
| Daily 30-Channel Turtle | 9.8% | −0.7% | 4.5% | 30 | $23 |
| Daily Two-Horizon ROC Vote | 9.2% | −0.4% | 4.3% | 9 | $6 |
| 4h Three-Bar Continuation | 5.8% | 2.5% | 4.1% | 86 | $143 |
| 4h RSI Midline Momentum | 7.1% | −2.8% | 2.1% | 153 | $280 |
| 4h Relative Volume Channel | 10.4% | −6.1% | 1.8% | 135 | $224 |
| Daily 30-Day ROC Direction | 3.6% | −1.2% | 1.2% | 26 | $20 |
| Spot Daily 200-EMA Reclaim | −0.8% | −1.0% | −0.9% | 10 | $161 |
| 4h Daily-Trend Dip Reversion | 3.5% | −6.2% | −1.5% | 98 | $194 |
| Spot Daily 60-Day Momentum | −1.8% | −3.4% | −2.6% | 16 | $239 |
| Spot Daily 50-Day Channel | −3.7% | −3.4% | −3.5% | 16 | $251 |
| 4h MACD Histogram Turn | −5.3% | −2.9% | −4.1% | 180 | $336 |
| 1h DI Cross with 4h Bias | −14.7% | −5.3% | −10.1% | 195 | $726 |
| 1h RSI 40-60 Trend Reset | −12.9% | −20.2% | −16.6% | 794 | $3,177 |

What I take from it (challenge this):
- The one pass is lopsided: it lost money last year and made all its gain the year before. I do not trust it yet.
- Daily and 4h ideas lost little but also made little. With 1% risk per trade and few trades, returns stay small. They need more trades or a bigger edge per trade.
- The two worst traded the most and paid the most fees.
- Several ideas were textbook indicator rules with no evidence they still work on crypto today.

The passing rule, so you can build variations of it:
`tf 1h; long: close > highest(48)[1], atr_pct(14) < 0.015, close > ema(200)@4h; short: mirror with lowest(48)[1] and close < ema(200)@4h; exit: close crosses ema(30); stop 3.5 ATR; max hold 240 bars; adx_min 22`.

## 6. Engine strategies you can reuse with new settings

You can send `"base": "<id>", "params": {...}` instead of `rules` to retest an engine strategy with different settings. IDs:

`donchian_1h, donchian_4h, donchian_breakout, ema_cross_4h, ema_pullback, ema_pullback_1h, lib_15m_range_break, lib_15m_trend_resume, lib_1h_adx_cross, lib_1h_atr_expansion, lib_1h_ema50_reclaim, lib_1h_macd, lib_1h_roc_volcap, lib_1h_rsi2_daily, lib_1h_rsi_reset, lib_4h_atr_trail, lib_4h_bb_squeeze, lib_4h_ema_reclaim, lib_4h_volume_donchian, lib_5m_impulse, lib_5m_volume_break, lib_closing_range_breakout, lib_daily_ema_cross, lib_daily_roc, lib_month_boundary, lib_overlap_range_break, lib_return_vote, lib_tail_candle, lib_tsmom_atr, lib_us_hour_follow, lib_weekday_1h_breakout, lib_weekend_break, mtf_quick, mtf_swing, mtf_trend, rsi2_reversion, scalp10, trend_ensemble, tsmom_daily, turtle_daily, vol_filtered_breakout, vol_managed_trend, vwap_reclaim, weekly_strength_rotation`

My 4-TF method is `mtf_quick`. Its settings: `st_n, st_mult, vol_k, stop_atr, adx_min, weekday_only, exit_confirm, entry_confirm, exit_tf (900/1800/3600 seconds), chop_mode (0/1), chop_flips, trend_gate_h, min_atr_frac`. An unknown setting is refused with a list of the valid ones, so only use settings you are sure exist.

## 7. The exact format the desk reads

Reply with ONE JSON block:

```json
{"strategies": [{
  "format": "tradedesk-strategy/1",
  "name": "short name (max 60 chars)",
  "description": "one sentence: what it does",
  "why": "why it should work",
  "struggles": "when it loses",
  "cadence": "fast or slow",
  "mode": "perp or spot",
  "rules": {
    "tf": "5m|15m|30m|1h|2h|4h|1d",
    "long":  ["close > ema(200)@4h", "rsi(14) crosses_above 35"],
    "short": ["close < ema(200)@4h", "rsi(14) crosses_below 65"],
    "exit_long":  ["rsi(14) > 70"],
    "exit_short": ["rsi(14) < 30"],
    "stop_atr": 2.5,
    "target_r": 3,
    "max_hold_bars": 96
  },
  "filters": {"adx_min": 25, "min_atr_frac": 0.005, "weekday_only": 1, "trend_gate_h": 4}
}]}
```

Rules of the format:
- `cadence` "fast" = 5-minute bars, signal `tf` 5m or higher. "slow" = hourly bars, `tf` 1h or higher.
- Give **either** `rules` **or** `base` + `params`, never both.
- Every `long` / `short` condition must hold to enter (max 8). Any `exit_*` condition closes. `short` is optional; spot mode cannot short.
- `stop_atr` is required (0.3–10, uses ATR(14) on `tf`). `target_r` 0.3–20 and `max_hold_bars` 1–5000 are optional.
- A condition is `"<value> <op> <value>"`, ops: `> < >= <= crosses_above crosses_below`.
- Values: numbers, or `close open high low volume vwap`, `ema(n) sma(n) rsi(n) atr(n) atr_pct(n) adx(n) plus_di(n) minus_di(n) roc(n)`, `donchian_high(n) donchian_low(n) highest(n) lowest(n) volume_sma(n)`, `bb_upper(n,k) bb_lower(n,k)`, `macd(f,s,g) macd_signal(f,s,g) macd_hist(f,s,g)`, `supertrend(n,mult)` (+1 up / −1 down).
- Modifiers in this order: `@4h` (same or higher timeframe), `[1]` (one bar ago), `*1.5` (scale). Example: `volume > volume_sma(20)*1.5`, `close[1] < donchian_low(20)`, `supertrend(10,3)@4h > 0`.
- Filters (optional): `adx_min` 5–60, `min_atr_frac` 0.0005–0.05, `weekday_only` 0/1 (Mon 00:00 to Fri 16:00 New York), `trend_gate_h` 1–24 (EMA50 vs EMA200 on bars of that many hours), `daily_fast_ema` 2–100 (daily EMA n vs daily EMA50).
- Max 20 strategies per paste.

## 8. What I want from you

**Step 1: research (do this before writing any JSON).**
Find 8 to 12 strategy ideas that have real evidence behind them on crypto or on futures in general. Good places: academic papers (time-series momentum, trend following, volatility breakouts, volatility-managed positions, crypto momentum and reversal studies), and serious practitioner write-ups with long out-of-sample tests. Skip YouTube, "90% win rate" claims, and anything selling a course.

For each idea give, in a short list before the JSON:
- the source (title, authors or site, year) and one line on what it found;
- whether the evidence is on crypto or only on other markets;
- the holding period it was tested on;
- your estimate of trades per year per coin, and what fees would cost at that rate (perps ≈ 0.08% per side, spot ≈ 0.9% per side);
- whether you think the edge has likely faded since publication.

If you cannot find real evidence for an idea, say so and drop it. I would rather get 8 honest ideas than 20 made-up ones.

**Step 2: 12 to 20 strategies in the JSON format from section 7.**
- Each must come from an idea in step 1, and its `why` must name that idea's source.
- **Max 3 entry conditions per side.** More rules means more overfitting.
- Use round, standard numbers (20, 50, 100, 200; 2 or 3 ATR), not tuned ones like 47 or 2.85.
- Prefer 4h and daily timeframes. Use 1h only when the evidence is for intraday holding periods. No 5m or 15m ideas this time.
- Wide stops (2.5–4 ATR) and exits that let winners run.
- **Must earn in both years.** Most of your first batch made money in one year and lost in the other. Tell me why each idea should hold up in both a trending year and a choppy year.
- Include **3 to 5 variations of the passing Quiet-to-Channel Break** (section 5) aimed at fixing its weak last year, for example a 4h version, a daily trend filter, or a different quiet threshold. Say which change you expect to help and why.
- Up to 3 may be `base` + `params` retests of engine strategies from section 6.
- Not more variants of my 4-TF Supertrend family. I already have plenty.
- Fill in `why` and `struggles` honestly.

**Step 3: short recommendations** (plain words):
1. Is the concentration in one family dangerous, and what would you do about it?
2. How would you check whether last year's big numbers are real or overfit? What out-of-sample rule should I add?
3. Why do you think daily and 4h ideas made so little here, and is that fixable within 1% risk per trade?
4. What must be true before even a $100 real-money pilot is reasonable?

**Ground rules for your answer:**
- Never promise or imply profit. Backtests are not forecasts.
- Do not invent results, sources or numbers. If you have not tested something, say so. If you are not sure a paper exists, do not cite it.
- Warn me if any idea is likely overfit or likely already traded away.
- Keep the JSON valid. The desk refuses anything it cannot parse and tells me why.
