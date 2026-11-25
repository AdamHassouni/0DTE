# Decisions Needed

Every value below is a **hypothesis**. Values marked `UNSET` block the `BASELINE`
profile (`validate_config` refuses to run). The M1 toy values exist only so the
one-day smoke test can run. They are **not** recommendations and must not be
promoted to the baseline or to paper/live trading.

Freeze the baseline **before** looking at any broad-grid results.

## Blocking (UNSET in `BASELINE`)

| Key | Meaning | M1 toy value | Your choice |
|---|---|---|---|
| `short_otm_pct` | Short-strike distance from spot at entry | 0.003 (0.3%) | |
| `spread_width_usd` | Listed wing width | 2.0 | |
| `min_entry_credit_usd` | Min quoted-side credit per share | 0.05 | (decide after quote audit) |
| `min_credit_to_max_loss` | Min credit / (width − credit) | 0.0 | |
| `max_leg_bid_ask_width_usd` | Max per-leg quoted spread at entry | 0.50 | (decide after quote audit) |
| `limit_timeout_bars` | Minutes before an unfilled entry limit is cancelled | 5 | |
| `capital_base_usd` | Hypothetical starting NAV | 10,000 | |

## Provisional (set, but confirm)

| Key | Current | Alternatives |
|---|---|---|
| `underlying` | SPY | QQQ as separate replication |
| `sma_lookback_sessions` | 5 | 3 / 10 (separate experiments) |
| `sma_price_basis` | raw previous closes | rebased adjusted / prior opens (not implemented) |
| `opening_observation` | first completed 1-min close (known at 09:31) | official open (not implemented) |
| `entry_time_et` | 10:15 | 09:45 / 10:30 |
| `skip_early_close_days` | True | False (hard exit then = close − 30 min) |
| `profit_target_capture` | 0.50 (exit when debit ≤ 50% of credit) | 0.15 / 0.25 |
| `stop_debit_multiple` | 2.0 (exit when debit ≥ 2× credit) | 1.5 / 3.0 |
| `time_exit_et` / `hard_exit_et` | 12:00 / 15:00 | 11:30, 14:00 |
| `risk_fraction_nav` | 0.25% | |
| `daily_loss_fraction_nav` | 0.50% | |
| `fill_scenario` | quoted_side | mid (non-executable benchmark), adverse |
| `adverse_slippage_per_leg_usd` | 0.0 | must be > 0 for `adverse` |
| `max_quote_age_minutes` | 0 (current-minute, non-fill-forward only) | |
| `execution_delay_bars` | 1 | 2+ |
| `event_filter`, `volatility_regime_filter` | off (not implemented) | needs point-in-time calendar |

## Process decisions (needed before M5)

- Sample range: decide after the coverage audit (B10).
- Train / validation / untouched holdout boundaries.
- Small predeclared parameter grid.
- Formal go/no-go criteria after conservative costs: minimum expectancy, maximum drawdown, minimum trades, stress survival.
- Commission model to benchmark against.
