# Strategy import format (`tradedesk-strategy/1`)

The phone app's **Import strategies** screen (and `POST /api/import`) accepts strategies written as JSON.
Every import is **paper only**. Each one is tested over the last two years with fees before it may start, and
it starts only when the owner taps **Start**. Nothing in an import can place an order, move money or change a limit.

## Envelope

Any of these is accepted:

```json
{"strategies": [ {...}, {...} ]}
[ {...}, {...} ]
{...}
```

Up to 20 strategies per submit. Text around the JSON (for example a ChatGPT answer with ```json fences) is stripped.

## One strategy

| Field | Required | Meaning |
|---|---|---|
| `format` | no | `"tradedesk-strategy/1"` |
| `name` | yes | Up to 60 characters |
| `description` | no | One sentence shown on the account page (600 max) |
| `why` | no | Why it should work (600 max) |
| `struggles` | no | When it loses (600 max) |
| `source` | no | Where the idea came from (120 max) |
| `cadence` | no | `"fast"` = 5-minute bars (signal tf 5m and up), `"slow"` = hourly bars (tf 1h and up). Default fast |
| `mode` | no | `"perp"` (futures, long and short) or `"spot"` (buy only, higher fees). Default perp |
| `rules` | one of | A rule strategy (below) |
| `base` + `params` | one of | An existing engine strategy with changed settings (see the catalog in the app, or `GET /api/catalog`) |
| `filters` | no | Extra gates, below |

Give **either** `rules` **or** `base`, never both. `base` cannot be `basket` or `rules`.

### Filters

| Filter | Range | Effect |
|---|---|---|
| `adx_min` | 5–60 | Only trade when ADX(14) is at least this (strong trends only) |
| `min_atr_frac` | 0.0005–0.05 | Skip quiet markets: ATR / price must be at least this |
| `weekday_only` | 0 or 1 | 1 = new entries only Monday 00:00 to Friday 16:00 New York time |
| `trend_gate_h` | 1–24 | Only trade in the direction of EMA50 vs EMA200 on bars of this many hours |
| `daily_fast_ema` | 2–100 | Only trade when the daily EMA of this length is above (long) or below (short) the daily EMA50 |

## Rules

```json
"rules": {
  "tf": "1h",
  "long":  ["close > ema(200)@4h", "rsi(14) crosses_above 35"],
  "short": ["close < ema(200)@4h", "rsi(14) crosses_below 65"],
  "exit_long":  ["rsi(14) > 70"],
  "exit_short": ["rsi(14) < 30"],
  "stop_atr": 2.5,
  "target_r": 3,
  "max_hold_bars": 96
}
```

- `tf`: signal timeframe, one of `5m 15m 30m 1h 2h 4h 1d`. Must be at least the cadence's bar size.
- `long` / `short`: every condition must be true on a closed `tf` bar to enter. Leave `short` out for long only.
  Spot mode cannot have `short`.
- `exit_long` / `exit_short`: optional; any one true condition closes the trade.
- `stop_atr` (required, 0.3–10): stop = entry ∓ stop_atr × ATR(14) on `tf`.
- `target_r` (optional, 0.3–20): take profit at this many times the stop distance.
- `max_hold_bars` (optional, 1–5000): close after this many `tf` bars.
- At most 8 conditions per list.

### Conditions

`"<value> <op> <value>"` with ops `>` `<` `>=` `<=` `crosses_above` `crosses_below`.

A value is a number or one of:

`close open high low volume vwap`,
`ema(n) sma(n) rsi(n) atr(n) atr_pct(n) adx(n) plus_di(n) minus_di(n) roc(n)`,
`donchian_high(n) donchian_low(n) highest(n) lowest(n) volume_sma(n)`,
`bb_upper(n,k) bb_lower(n,k)`, `macd(f,s,g) macd_signal(f,s,g) macd_hist(f,s,g)`,
`supertrend(n,mult)` (+1 up, −1 down).

Modifiers, in this order: `@4h` another (equal or higher) timeframe, `[1]` one bar ago, `*1.5` scale.
Examples: `close > ema(50)@4h`, `volume > volume_sma(20)*1.5`, `close[1] < donchian_low(20)`,
`supertrend(10,3)@1h > 0`.

## What happens after submit

1. The desk checks each strategy and refuses bad ones with a plain reason.
2. A background test runs each over the last two years (year 1 and year 0 separately) with fees and funding.
3. **Pass** = compounded yearly return of at least 15% (the S&P bar). Anything near the S&P 500's ~10% is not worth crypto's risk.
4. Passed strategies show **Start**. Starting adds a paper account (category "Imported"). The $50k paper budget
   is re-split across all accounts, so every account's dollar figures rescale.
5. Duplicate rules cannot start twice.

The account then trades on paper like every other, and faces the weekly shake-up.
