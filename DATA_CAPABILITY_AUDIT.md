# Data & Capability Audit — M1

Status key: **VERIFIED** = confirmed by a real run on the user's Free account
(include the backtest ID) · **DOCUMENTED** = official docs only ·
**NOT TESTED** · **BLOCKED**.

Last updated: 2026-11-25. **No cloud run has been performed yet. Nothing is VERIFIED.**

## A. Platform / free-tier

| # | Item | Status | Evidence / how M1 checks it |
|---|---|---|---|
| A1 | Free org can run Python backtests on B-MICRO node | DOCUMENTED | Spec §15 [1][2]; run itself verifies |
| A2 | 6-file multi-module project imports (`import signal_rules`) | NOT TESTED | Build succeeds + `INIT` line appears |
| A3 | ≤25 files, <32 KB each | VERIFIED (local only) | `tests/test_cloud_quota.py`; main.py ≈22.5 KB |
| A4 | Log ≤10 KB/backtest | NOT TESTED | `SUMMARY_LOG used=` (soft cap 7000 B, hard 9500 B) |
| A5 | Order count ≤10,000 | NOT TESTED | ≤4 leg orders/session in M1 |
| A6 | Project parameters readable via `get_parameter` | NOT TESTED | `INIT start=/end=` match what was set |
| A7 | CLI / API | BLOCKED (by design) | Paid tier only; not used |
| A8 | Local bulk option data download | BLOCKED (by design) | Licensed/paid; not used |

## B. Data

| # | Item | Status | How M1 checks it |
|---|---|---|---|
| B1 | SPY minute TradeBars on probe date | NOT TESTED | `DAY und_min=` ≈390 |
| B2 | Opening 09:30–09:31 bar delivered at 09:31 | NOT TESTED | `SIGNAL open=` not `-` |
| B3 | Daily history, raw scale, 5 prior sessions match LEAN calendar | NOT TESTED | `SESSION hist= nhist= cal=1`; `SIGNAL sma= w0= w1=` and no `HISTORY_SESSION_MISMATCH` |
| B4 | Which daily-bar time convention history uses | NOT TESTED | `SESSION hist=typed` (bar start date) or `dataframe` (end-time mapping) |
| B5 | 0DTE contracts in universe with `expiration(0,0)` | DOCUMENTED | `CHAIN n= kmin= kmax=`, `DAY n0dte=` |
| B6 | Minute QuoteBars with bid AND ask for both chosen legs | DOCUMENTED | `ENTRY_SUBMIT sb= sa= lb= la=`; else `SKIP SHORT_/LONG_MISSING_*` |
| B7 | Quote freshness (non-fill-forward) at 10:15 | NOT TESTED | No `STALE_FILL_FORWARD` skip |
| B8 | Historical option resolution finer than minute | BLOCKED | Minute is the documented max |
| B9 | Universe-filter Greeks are previous-day values | DOCUMENTED | Not used for selection |
| B10 | Coverage over the intended multi-year range | NOT TESTED | Later: run longer range with `verbose=0` |

## C. Orders / fills / accounting

| # | Item | Status | How M1 checks it |
|---|---|---|---|
| C1 | `combo_limit_order` accepted on Free cloud | DOCUMENTED | `ENTRY_FILLED` or `ENTRY_NOT_FILLED_*` skip |
| C2 | Combo fills are atomic (both legs together) | DOCUMENTED | No `ENTRY_LEG_RISK`; both `FILL` lines same timestamp |
| C3 | **Sign convention**: credit spread = legs [short −1, long +1], qty>0, NEGATIVE limit | **ASSUMPTION** | If wrong, expect immediate fill at a bad price or never fill. Compare `ENTRY_FILLED credit` with `limit` |
| C4 | Same-bar fill (fill at decision timestamp) | NOT TESTED | `FLAG ENTRY_FILL_BEFORE_PERMITTED_TIME` if it happens; `lag_min` |
| C5 | Default fill price vs leg quotes (optimistic?) | NOT TESTED | `FILL cls=` and `SUMMARY_COUNTS ENTRY_SELL_AT_BID`/`_INSIDE`/`_AT_ASK_OR_BETTER` |
| C6 | Default fee model on options | NOT TESTED | `FILL fee=`, `EXIT_FILLED fees=` |
| C7 | `combo_market_order` exit fills and prices | NOT TESTED | `EXIT_FILLED debit=` vs `mark=` |
| C8 | Portfolio P&L reconciles with our unit math | NOT TESTED | `RECON diff≈0`; else `FLAG RECON_MISMATCH` |
| C9 | Ending inventory flat (no option/stock residue) | NOT TESTED | `SUMMARY flat=1`; no `RESIDUAL_INVENTORY` |
| C10 | Limit-order non-fill / timeout path | NOT TESTED | Only triggers if the limit is not reached within 5 bars |
| C11 | Wider bid/ask reduces spread P&L | VERIFIED (local math only) | `test_wider_quotes_never_improve_spread_pnl`; not yet in LEAN |

## Known limitations (true whatever the M1 result)

- Minute QuoteBars are per-minute aggregates. They are not an NBBO tick replay, and they say nothing about queue position, partial fills or the order of events within a minute.
- In a backtest, a combo fill when the price touches the limit does not prove a real combo order would have filled.
- Best achievable evidence at $0 is **Tier B** (spec §9.1). Tier C is out of scope.
