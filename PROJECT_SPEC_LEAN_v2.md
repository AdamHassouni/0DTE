# 0DTE SPY/QQQ SMA5 Credit Spread - Codex Project Specification (LEAN / QuantConnect Free Cloud)

**Version:** 2.0 (supersedes `0DTE_SMA5_Codex_Project_Spec.md`)  
**Updated:** 2026-11-25  
**Status:** Implementation blueprint; strategy NOT validated  
**Primary execution environment for research:** QuantConnect Cloud, Free organization tier  
**Backtest engine:** Open-source QuantConnect LEAN (reuse its engine; do not build another engine)  
**Strategy authoring:** Python; Codex develops files locally, developer transfers supported `.py` files to QuantConnect Cloud IDE  
**Target underlyings:** SPY first, QQQ separately afterward  
**Historical research data:** QuantConnect-hosted US equities and US equity-options minute trade/quote bars  
**Maximum initial subscription/data budget:** USD 0  
**End of this project scope:** Backtesting, diagnostics and frozen out-of-sample validation. Paper trading is a **later, separate phase**.  
**Prohibited:** Any live/funded-account orders, automatic broker deployment, paywalled data purchases, marketing performance claims or treatment of default simulated fills as actual market executions.

> **INSTRUCTIONS FOR CODEX - READ FIRST:** This document is the current source of truth, replacing the earlier Alpaca-first/custom-backtester plan. Build the SMA5 strategy on LEAN's existing scheduling, data subscription, options universe, combo orders, cash accounting, portfolio model and result-reporting infrastructure. Use QuantConnect Free Cloud to run all official 0DTE options backtests. Do NOT create a custom event-driven portfolio backtesting engine, an Alpaca data crawler, a DuckDB copy of QuantConnect's protected historical options database, a Streamlit backtest execution system, or a brokerage connection in the pre-paper phase. Code changes should be compatible with manual transfer into QuantConnect's Cloud IDE without the paid CLI/API. Start with Milestone 0 and Milestone 1 only; stop and report what the free account actually supports before expanding scope.

---

## 1. What has changed from specification v1.0?

| Area | Original v1.0 | Current v2.0 decision |
|---|---|---|
| Backtesting engine | Custom event-driven Python simulator | **QuantConnect LEAN**, existing open-source engine |
| Primary historical options feed | Alpaca Basic indicative option data | **QuantConnect-hosted historical minute option trade + quote bars** |
| Historical two-leg bid/ask | Not reliably provided by Alpaca free endpoints | Historical **minute QuoteBars with bid and ask fields** in QuantConnect Cloud; not tick-level NBBO replay |
| Where backtests run | User's Windows PC | **QuantConnect Cloud Free backtesting node** |
| Role of Codex | Build nearly everything locally | Build strategy, pure-logic tests and QA locally; transfer `.py` modules to cloud |
| Strategy data model | External Parquet/DuckDB repository | LEAN's native `Slice`, `OptionChain`, `QuoteBar`, securities, orders and portfolio; lightweight audit records only |
| Options execution | Build a new simulator | LEAN combo orders plus **audited/conservative custom fill or slippage behavior where needed** |
| Reporting | Local custom dashboard | QuantConnect native report/stats/charts; optional local analysis of allowable exports |
| Alpaca | Main data + later broker | **Not needed before paper trading**; consider again afterward |
| QuantConnect paid CLI | Not originally central | **Not used**: official CLI and API access are paid-tier privileges |
| Dataset downloads | Download data to local machine | **Not assumed**; cloud datasets are for cloud use, not unrestricted free exports |

### Unchanged strategy hypothesis

This remains **Strategy #1 from the feasibility ranking** in the saved 0DTE research report: an intraday, same-day-expiration, **contrarian SMA5 vertical credit spread** on SPY or QQQ. It is NOT the iron condor (which is first in the report's separate catalogue table).

The practitioner source reported a favorable observational subset, but did not establish that our precise mechanical implementation is profitable. The goal is to reproduce a defensible experiment and to ACCEPT or REJECT the hypothesis after costs, not to manufacture a profitable equity curve.

---

## 2. Confirmed free-tier feasibility and limitations (documentation checked 2026-11-25)

| Requirement | Free-tier status | Non-negotiable nuance |
|---|---|---|
| Backtesting on hosted LEAN | **Yes** | One free B-MICRO cloud backtest node |
| Research notebooks | **Yes** | One free research node; use sparingly |
| US equities historical data | **Yes** | QuantConnect-hosted data within cloud, subject to historical resolution/availability |
| US equity-options historical data | **Yes** | Minute-level trade and quote bars, hosted in cloud |
| SPY/QQQ options and 0DTE contract universes | **Yes, supported by LEAN** | Prove exact historical date/contract coverage in first experiment |
| Python strategies and native spread orders | **Yes** | A two-leg order still needs fill-model and quote-synchrony audits |
| Results and standard reports | **Yes** | Free log size and usage limits apply |
| Free backtests per day | **Up to 200** | Free node adds about 20 seconds startup delay |
| Orders in a free-tier backtest | **10,000** | Keep debug/trade count within quota |
| Logs in free-tier backtest | **10 KB per backtest; 3 MB/day** | Aggregate compact stats, never dump full chains or every minute |
| Cloud files in a free project | **25 files max; 32 KB per file** | Keep runtime code small; use one manageable cloud project |
| QuantConnect cloud project files | `.py`, `.ipynb`, `.cs`, `.html`, `.css` supported | Keep this Markdown spec in local repository, not as a cloud project file |
| Historical options tick/second resolution | **No** | Minute resolution is the maximum supported for historical option backtests |
| Official LEAN CLI / cloud project API | **No on Free tier** | Manual Cloud IDE transfer required; do not silently rely on paid CLI/API |
| Bulk historical options data downloaded locally | **Not included** | Licensing, paid organization and/or dataset purchases apply |
| QuantConnect-hosted paper/live node | **Not part of this free pre-paper plan** | Separate decision and eligibility check later |

**Important distinction:** QuantConnect's options dataset page mentions a **one-year limit for a single trailing minute-resolution `History` request**. Do not confuse this with a prohibition on running a date-range backtest over more than one year of historical data. The first proof-of-concept must independently confirm the intended backtest range and available 0DTE contracts.

**Important distinction:** Historical minute `QuoteBar` data contains aggregated per-minute bid/ask values (often including OHLC by side). It is not a record of every contemporaneously executable tick/NBBO quote, and it cannot establish queue priority, partial fills or intraminute trigger ordering. 'Free quote bars available' is NOT equivalent to 'execution-grade tick data available.'

**Stop condition:** If a QuantConnect Free account cannot run a sample SPY 0DTE `QuoteBar` credit-spread experiment as documented, produce a capability report and STOP. Do not switch to synthetic pricing, another paid vendor or a custom backtester without explicit user approval.

---

## 3. System boundary and responsibility split

### 3.1 Local Codex development (free; no trading account required)

Codex should:

1. Maintain a local Git repository with source, tests, specifications, release notes and parameter decisions.
2. Write cloud-compatible Python strategy modules; keep LEAN-specific API usage isolated from pure rule logic when feasible.
3. Create **pure Python unit tests** for SMA5, timestamps, signal direction, strike order, risk math, config validation and no-trade policies, with synthetic fixtures.
4. Write a minimal step-by-step **MANUAL_CLOUD_SYNC.md** explaining which supported Python files to create or paste into QuantConnect Cloud IDE, and how to copy results back legally.
5. Define small run manifests and report templates rather than making historical options data export a dependency.
6. Record exactly which items have been tested locally versus validated by running actual LEAN cloud backtests.

Codex is not presumed to have a connected QuantConnect account, paid CLI access, browser automation, brokerage credentials or permission to place orders. Never fabricate a successful QuantConnect run.

### 3.2 QuantConnect Cloud (the authoritative backtesting environment)

LEAN should supply:

- Market session scheduling, exchange calendars and option market hours.
- Point-in-time data subscriptions and timestamped `Slice` events.
- US equity subscriptions, 0DTE equity-option universe, option-contract/chain objects.
- Portfolio cash/buying-power accounting and multi-leg/combo orders.
- Position and order-ticket state, modelled fees, fill and slippage machinery.
- Native backtest statistics, equity curve, order history and performance reports.

Strategy-specific code should supply:

- Exact SMA5/opening-price calculation and daily signal freeze.
- Option contract candidate filtering and two-leg pairing.
- Additional quote quality constraints; explicit credit and defined-loss tests.
- Conservative execution scenario configuration and timing assertions.
- Stop/target/time-exit/forced-close policy, and explicit reason codes.
- Independent audit trail and parameter/config hash.
- Backtest comparison protocol and acceptance/rejection criteria.

### 3.3 After this project (NOT in scope now)

A subsequent paper-trading phase may use Alpaca or a different supported brokerage, after separate evaluation of options approval, multi-leg order support, option market-data entitlement, risks, account jurisdiction, and paper fill limitations. Do not import or enable broker APIs during this project.

---

## 4. High-level software architecture

```text
LOCAL CODEX / GIT                                    QUANTCONNECT FREE CLOUD
-----------------                                   ----------------------
SPEC + DECISIONS.md                                  Free US equity + equity option data
CONFIG definitions                                               |
PURE SIGNAL + RISK LOGIC  ---- manual .py sync ----> LEAN algorithm + 0DTE option universe
TESTS (offline fixtures)                                         |
RESEARCH PROTOCOL                                   Daily SMA5 / open / filters
RELEASE NOTES                                                    |
                                                     Candidate credit spread
                                                                 |
                                                     Quote QA + risk approval
                                                                 |
                                                     LEAN combo/order/fill models
                                                                 |
                                                     Portfolio + exits + accounting
                                                                 |
                                                     Native backtest report
                                                                 |
                                                   Manual export of permitted
                                                   stats/aggregated trade results
```

**Constraint:** QuantConnect cloud project file quotas apply. Keep runtime source to roughly 3-8 `.py` files at first (all under 32 KB); retain full Markdown docs and offline test fixtures in local Git only. Do not assume locally installed arbitrary PyPI packages are available in the Cloud Python runtime.

### Module allocation

| ID | Module | Responsibility | LEAN reused vs our additions |
|---|---|---|---|
| M01 | Research configuration | Baselines, user assumptions, frozen run IDs | Our compact config; no broker credentials |
| M02 | Session/calendar | NY time, early close, trading schedule | LEAN exchange/session calendar + tests |
| M03 | Data subscription & QA | SPY/QQQ minute bars; same-day option quotes | LEAN subscription + our freshness checks |
| M04 | Feature engine | Prior-five-session SMA5, opening price, gap | Our rules, time-gated by LEAN data events |
| M05 | Signal engine | Contrarian direction, filters, one/day | Our rules; persistent daily decision state |
| M06 | Contract-selection engine | Same-day contracts, OTM distance, wing pairing | LEAN option universe + our pair selection |
| M07 | Spread pricing | Correct credit/debit, multipliers, limits | Native quote objects + our executable-side checks |
| M08 | Risk and sizing | Max defined loss, fees, portfolio risk limit | Our gates + LEAN buying-power model |
| M09 | Orders/fills | Enter/exit as vertical packages | LEAN combo order and audited fill/slippage models |
| M10 | Position management | TP, SL, noon exit, forced close | Our policy + LEAN order/portfolio state |
| M11 | Portfolio/accounting | Equity, options exposures, realized P&L | LEAN native portfolio/accounting; reconciliation |
| M12 | Research analytics | Costs, baselines, WFO/OOS, stress analysis | LEAN results + lightweight external summaries |
| M13 | Paper execution | Not yet | Explicitly excluded until new approval |

**Do not build:** a second event replay scheduler, synthetic order-book engine, universal broker adapter, historical options data lake, or production microservice before the research hypothesis has been validated.

---

## 5. Fully specified trading hypothesis

### 5.1 Instrument and scope

- Start with **SPY**. Run QQQ as an independent replication with its own volatility and strike/liquidity characteristics, not automatically identical fixed-dollar strike parameters.
- Trade only standard, unadjusted, American-style US equity ETF options with known multiplier (normally 100 shares). Check underlying, expiry, right, deliverable and strike compatibility.
- Select **contracts expiring on the current session date**. In LEAN, the options-universe expiration range `0..0` is the documented 0DTE selection. Subscribe widely enough to include both legs, but not every far OTM contract.
- Do not permit a naked option position by design. Hold both legs of the vertical in the simulated portfolio and handle package-order states.

### 5.2 Pre-open calculations with strict point-in-time history

At each trading session D:

1. Determine whether D is a full, shortened, holiday or closed trading session in America/New_York.
2. Compute `SMA5(D)` only from the **five previous COMPLETED trading sessions**. The baseline price basis is their daily closes; exact raw/adjusted normalization is a required design choice.
3. **Normalize consistently:** option strikes and intraday ETF prices are raw tradable prices. Do not compare a split-adjusted historical SMA to a raw intraday opening price unless it has been correctly rebased to the same scale. For the first version use a consistent raw-price basis with corporate-action checks, and audit any split/dividend effects explicitly.
4. Wait for a completed opening observation; do not use an official opening price until actually published and available to the algorithm.
5. Freeze one daily directional signal. Record source timestamps and the rejection reason on no-signal days.

**Provisional opening-price convention:** close of the first completed 09:30-09:31 ET minute bar. Its value becomes available at or after 09:31 ET, not at 09:30 ET. Other opening-price definitions require separate experiments.

### 5.3 Signal direction

- If `Open(D) > SMA5(D)`: bearish -> sell an OTM **call** at lower strike K_short, buy call at higher strike K_long.
- If `Open(D) < SMA5(D)`: bullish -> sell an OTM **put** at higher strike K_short, buy put at lower strike K_long.
- If equality, missing/revised history, invalid session or incomplete open observation: no trade.
- Optional signal-strength threshold (absolute or percentage distance from SMA5) is a separate research assumption, disabled initially.

### 5.4 Entry timing

- Provisional research entry: **10:15 ET**.
- Evaluate only on COMPLETED data available no later than decision time. An interval ending at 10:15 is different from one starting at 10:15.
- Define `decision_time`, `latest_underlying_end_time`, `latest_option_quote_end_time` and `earliest_permitted_fill_time` explicitly.
- Require at least one later eligible market-data event for a fill when using close-of-bar signals; do not use the same bar's close to both decide and fill before it was known.
- Maximum one new credit spread per underlying/session; one open position total by default; no reentry after exit in baseline.
- Skip when the option market is closed, chain unavailable, quote missing/stale, credit invalid, risk fails, or contract/filter restrictions are not satisfied.

### 5.5 Candidate strikes and same-day contract construction

Supported selectable methods:

1. **Percent out-of-the-money (OTM) from current underlying price** (baseline).
2. Target contemporaneous delta (later; only if intraday delta computation is explicitly validated).
3. ATR/expected-move distance (later research variant).

- Bearish call spread: short K above spot, long K greater than short K.
- Bullish put spread: short K below spot, long K less than short K.
- Same underlying, expiration, right, multiplier/deliverable conventions.
- Choose only **actual historically listed** strikes visible in the contemporaneous LEAN option chain. Do not enumerate strikes based on future sessions.
- Record intended target distance, chosen listed strikes, width, spot, quote timestamps, prices, liquidity fields and reasons for rejection.
- Exclude nonstandard/adjusted option contracts unless special logic is deliberately added and tested.
- Do NOT select strikes by default with LEAN's option-universe `delta` filter for 0DTE: documented filter Greeks are calculated with the **previous trading day's** information. Those are not current 10:15 intraday deltas. Re-evaluate an intraday Greek model separately if required.

### 5.6 Quotes, spread value, and payoff accounting

Define:

- `W` = absolute strike width, dollars per share.
- `C` = net **entry** premium CREDIT per share, based on actual simulated fills.
- `D` = net **exit** debit per share, based on actual simulated fills.
- `M` = documented multiplier, normally 100 shares for standard ETF options.
- `N` = number of complete spreads.

For a normally priced defined-risk credit vertical:

- `Max gross credit = C * M * N`.
- `Max payoff loss (idealized) = (W - C) * M * N`, before brokerage fees and exceptional operational/assignment events.
- `Realized closed P&L = (C - D) * M * N - commissions - fees - other modeled costs`.
- `Entry conservative quote CREDIT = short_leg_bid - long_leg_ask`.
- `Exit conservative quote DEBIT = short_leg_ask - long_leg_bid`.
- Reconcile LEAN order fill prices, leg quantities, actual contract multipliers and portfolio cash. Confirm units: per share vs per contract vs per spread.
- Do not silently overwrite LEAN fill results with custom hypothetical P&L values.

A credit vertical held to expiration has bounded *ideal payoff*, but ETF options can be assigned or exercised American-style, with stock delivery/pin/after-hours exposure. Baseline: **always force-close spreads well before expiration**. A stop price is NOT guaranteed.

---

## 6. Execution realism and mandatory bias controls

### 6.1 Fill approaches: run three cost scenarios

1. **Optimistic research benchmark:** idealized midpoint prices, clearly labelled NON-EXECUTABLE. This exists only to measure how much performance depends on favorable execution.
2. **Conservative baseline:** at minimum, entry at short bid / long ask and exit at short ask / long bid using sufficiently fresh, time-eligible quote bars; apply modeled commissions, nonfill eligibility and at least one post-signal execution interval where appropriate.
3. **Adverse stress:** baseline plus additional slippage/latency, lower fill probability, widened spreads, and worse stop fills on moving markets.

Avoid double-charging bid/ask if the chosen LEAN fill model already crosses the spread. Audit actual source logic. LEAN combo limit orders are supported, but a documented backtest fill when the combination price touches a limit is not proof that a real combo order would fill at that instant. Simulate no-fill cases; do not assume every marketable spread can be filled at a bar's favorable extreme.

**Initial implementation policy:** use LEAN native combo limit orders and brokerage/fee model. Before interpreting results, inspect/evaluate its default fill mechanics on options. Introduce a small, well-tested conservative fill/slippage override only if needed; **do not fork or replace the LEAN engine**. If realistic two-leg fills cannot be represented accurately with the observed minute data, label the results research-grade, not execution-validated.

### 6.2 Look-ahead/causality safeguards

- A daily SMA must not contain today's price.
- A time-stamped one-minute bar is usable only **after its end**.
- Option selection must use that time's available chain, never ex-post surviving/selected contracts.
- A decision at t cannot fill against a quote whose observation is not yet available at t.
- Macro-event flags must use a calendar known before the trade; future event outcomes may not enter filters.
- Repeated results based on a test set may not be relabelled out-of-sample after tuning.
- LEAN universe filter Greeks / IV are previous-day inputs unless separately verified; do not call them intraday observations.
- Intraminute order of stop versus target is unknown from minute OHLC. Do NOT credit a favorable touch without a defensible ordering rule; conservatively resolve ambiguity or classify as unresolvable.

### 6.3 Data quality controls

- Require a time-valid underlying observation and two time-valid option-leg quote observations.
- Reject stale, missing, crossed/locked inappropriately, zero/negative, mismatched expiration, invalid multiplier and off-market quotes.
- Preserve any last-known carry-forward quote behavior; an apparently present QuoteBar may contain a stale side. Its age must be tested.
- Never treat historical last option trade or quote midpoint as the executable exit cost without clear proxy labeling.
- Keep quote provenance: QuantConnect-hosted historical minute bars, timestamp, source, contract ID and bid/ask field choice.
- Record skips due to data/quote issues, not just trades. This supports missing-not-at-random bias analysis.

### 6.4 Other common backtest failures to audit

| Failure | Required mitigation |
|---|---|
| Survivorship and hindsight contract selection | Use contemporaneous chain and expired contracts as observed at the time |
| Same-bar and optimistic limit fills | Causal next-event check; test no-fill and adverse execution |
| Non-synchronous multi-leg quotes | Both legs must have acceptable freshness and same decision-time information set |
| Transaction costs undercounted | Explicit fee and quoted-spread decomposition; unit tests for decimal, USD/share, 100x contract multiplier |
| Unrealistic stops | Quote-based closing debit; gaps through stop; unknown intrabar order handled conservatively |
| Gamma/tail risk | Worst-day P&L, gap/stress tests, final-hour rules, extreme-move stratification |
| Assignment/exercise | Force-close, verify model's assignment behavior, audit any residual stock/option inventory |
| Margin/buying-power errors | Verify LEAN buying-power checks; never size based only on gross credit |
| Serial dependence / small sample | Performance by session, weekday, year, volatility regime; clustered-bootstrap uncertainty |
| Selection / parameter mining | Freeze baseline before runs; chronological holdout; small predeclared parameter grid |
| Mis-scaled returns | Compute both account equity returns and return on capital at risk; do not conflate premium yield with NAV return |
| Broker-paper fill optimism | A later paper stage is a separate validation, not confirmation of backtest execution |

---

## 7. Position management and risk policy

**Provisional research defaults, NOT proven optimal values:**

- `profit_target_credit_capture = 0.50` (closing debit <= half initial received credit).
- `stop_exit_debit_multiple = 2.00` (closing debit >= 2x initial received credit; loss roughly equal to initial credit before fees, not 2x max loss).
- `normal_time_exit_et = 12:00`.
- `emergency_liquidation_deadline_et = 15:00` if a longer-running experiment is later enabled; always earlier than applicable contract/broker cutoff and adjust for half-days.
- `max_risk_fraction_nav = 0.0025` (0.25% of initial/current NAV as predeclared sizing rule; illustrative only).
- `max_daily_loss_fraction_nav = 0.005` (0.50% initial/current NAV daily kill threshold; illustrative only).
- `max_open_positions = 1`, `max_entries_per_day = 1`, `reentry = false`.

At each eligible data event, evaluate the closing cost of the **whole spread** (not the price of one short option), then apply the chosen take-profit, stop, maximum holding period or normal time exit. Use a documented precedence order. If simultaneous target and stop eligibility is ambiguous from minute OHLC, never assume the profitable ordering. Disallow new entries after session risk limits. For stale/missing exit quotes, maintain inventory and record the inability to mark/exit, rather than assuming a successful close.

Each position has a state: `candidate -> approved -> submitted -> accepted -> filled/open OR rejected/cancelled -> exit_requested -> exit_filled/closed`. Handle unexpected partial fills, pending exit tickets, order rejection and end-of-day residual exposure, even if the default LEAN fill model usually fills whole packages immediately. Do not count an unfilled exit as a realized profitable trade.

Backtest end should assert **zero unintended option and stock positions**. On any residual inventory, flag the run as operationally failed and include all outstanding exposure in results.

---

## 8. User-adjustable strategy parameters and decisions

All parameter values are **hypotheses** and must be stored in a versioned configuration or central LEAN parameters. Do not bury them in branching logic. Preserve `unresolved` explicitly where appropriate. Freeze a first baseline *before seeing* broad-grid results.

### 8.1 Market and signals

| Setting | Alternatives | Provisional baseline |
|---|---|---|
| `underlying` | SPY / QQQ | SPY first |
| `sma_lookback_sessions` | 3 / 5 / 10 | 5 (core hypothesis) |
| `sma_price_basis` | Previous raw closes / properly rebased adjusted closes / prior opens | Five previous closes; consistent raw scale |
| `opening_observation` | Official opening print / first trade / first completed minute close | First completed minute close |
| `signal_direction` | Contrarian / trend-following control | Contrarian |
| `min_open_sma_distance_pct` | None / threshold | None |
| `entry_time_et` | 09:45 / 10:15 / 10:30 / etc. | 10:15 |
| `allowed_weekdays` | All / Mon-Wed / other | All regular sessions |
| `skip_early_close_days` | Yes / No | Yes initially |
| `event_filter` | Off / preannounced CPI-FOMC-NFP exclusions | Off until point-in-time calendar sourced |
| `volatility_regime_filter` | Off / VIX / realized-volatility bins | Off initially |
| `allow_reentry` | True / False | False |

### 8.2 Option construction and liquidity

| Setting | Alternatives | Provisional baseline |
|---|---|---|
| `expiration_dte` | 0 / other variant | 0 |
| `strike_selector` | Spot percent OTM / intraday delta / ATR | Percent OTM |
| `short_otm_pct` | 0.3%, 0.5%, 0.8%, etc. | **UNRESOLVED: user chooses first baseline** |
| `spread_width_usd` | Actual listed $1 / $2 / $5 / other | **UNRESOLVED: user chooses first baseline** |
| `min_entry_credit_usd_per_share` | > 0 with threshold | **UNRESOLVED: requires quote distribution audit** |
| `min_credit_to_max_payoff_loss` | Minimum positive threshold | **UNRESOLVED** |
| `max_quote_age` | Minute-bar age / side staleness | Conservative; define after prototype |
| `max_leg_bid_ask_width` | Absolute / percentage spread limit | **UNRESOLVED: audit first** |
| `min_option_liquidity` | Quote size / volume / OI if available | No invented field; verify availability |
| `max_chain_strikes_each_side` | 5 / 10 / 20 / selection window | Include selected strikes with manageable cost |

### 8.3 Risk, exit and simulation

| Setting | Alternatives | Provisional baseline |
|---|---|---|
| `profit_target_fraction_of_credit` | 0.15 / 0.25 / 0.50 / etc. | 0.50 |
| `stop_debit_multiple_of_credit` | 1.5 / 2.0 / 3.0 | 2.0 |
| `time_exit_et` | 11:30 / 12:00 / 14:00 | 12:00 |
| `hard_exit_et` | Conservative cutoff | 15:00 for later entry/exit variants |
| `risk_fraction_nav` | Max defined payoff loss / NAV | 0.25% illustrative |
| `daily_loss_fraction_nav` | Realized + marked unrealized / NAV | 0.50% illustrative |
| `max_positions` | 1 / >1 | 1 |
| `fill_scenario` | Mid / quoted-side / stressed | Quoted-side baseline |
| `execution_delay_bars` | 1 / 2 / more | >=1 for bar-close-driven decisions |
| `adverse_slippage_per_leg` | Absolute dollars or tick-equivalent | Explicit, tuned only from data, not profit |
| `limit_timeout_bars` | Fixed short timeout | **UNRESOLVED** |
| `commission_model` | Broker-specific / fee stress | LEAN model + explicit benchmark |
| `capital_base` | Fixed starting NAV | **UNRESOLVED; example $10,000 for tests** |

### 8.4 Backtest evaluation controls

| Setting | Research policy |
|---|---|
| `start_date` / `end_date` | Choose after a free-tier dataset/chain availability audit |
| `train_validation_test_boundaries` | Chronological, with a final untouched holdout |
| `portfolio_metric_basis` | Account NAV; record separately defined-loss capital usage |
| `trade_frequency` | One spread/day baseline; leave other rules for distinct experiments |
| `optimization_method` | Small predeclared parameter grid, not exhaustive search |
| `baseline_controls` | No SMA directional filter; flipped direction; fixed entry/exit windows |
| `evaluation_reporting` | Net after costs; total trades, sessions, skip rates and quote quality |
| `acceptance_thresholds` | Pre-register expectancy confidence, drawdown, costs, robustness; never pick post hoc |

### Hard nonconfigurable invariants

- No future observations in decisions, no same-bar favorable fills, and no missing data silently filled from the future.
- No naked option writing by design; defined-risk vertical structure only.
- No entry without valid 0DTE contracts and two valid option-leg market observations.
- No omission of commissions, assumed slippage, expiration or position risk from results.
- No automatic enabling of paper/live trading or paid data paths.
- No fitting parameters to the untouched final test period.

---

## 9. Backtest experiment protocol

### 9.1 Initial evidence tiers

- **Tier A - Signal test:** Underlying-only SMA5 conditional forward return; useful for the directional hypothesis, NOT options P&L.
- **Tier B - Minute options quote-bar backtest:** QuantConnect Cloud LEAN, real historical minute option bid/ask bars, defensible next-event fills and costs. This is the **primary free-tier backtest**.
- **Tier C - Tick/order-flow execution validation:** Requires finer data not provided by the free historical options offering. OUT OF SCOPE at $0; do not claim Tier C validation.

### 9.2 Suggested chronological evaluation

1. Inspect exact usable coverage, especially post-2022 SPY/QQQ daily-expiry availability and intraday quote completeness.
2. Define one frozen candidate and a SMALL, predeclared list of comparisons.
3. Use earliest usable span for development; a subsequent span for validation; **the most recent period stays untouched** until final evaluation. Do not prescribe exact calendar split until coverage is checked.
4. Run control tests: original SMA direction, flipped direction, no filter, no-trade placebo as appropriate.
5. Stress fill scenarios and strategy-specific edge under volatility/weekday/time-of-day strata.
6. Conduct strictly expanding or rolling **walk-forward** evaluation with session-block grouping; report the exact train/test boundaries and number of independent days.
7. Calculate uncertainty with day-clustered bootstrap or similar and quantify sensitivity to top worst 1% of sessions.
8. Only then use untouched holdout once; failure -> reject or restart with a new sealed holdout, never silently reoptimize against it.

### 9.3 Metrics required per run

- Trade count, eligible sessions, traded sessions, skipped sessions and reasons.
- Win rate, gross/net expectancy per spread and per dollar at risk, median P&L, average win/loss, payoff ratio and profit factor.
- Total account equity return, maximum drawdown, worst session, exposure/turnover and capital usage.
- Cost attribution: theoretical/mid vs quote-side baseline vs adverse stress.
- Conditional performance by year, month, weekday, entry hour, short strike distance, width and volatility regime.
- Sensitivity curves around each chosen parameter; report negative configurations too.
- Unfilled, rejected and anomalous spread counts; any open position at expiration or backtest end.
- Time-of-day distribution of exits, adverse excursions, stop fill slippage, and tail quantiles.
- Monte Carlo/bootstrap uncertainty and a clearly stated inference limitation due to sample size/correlation.

Do not output only total Sharpe/win rate. Explain whether results are economically material after quotes, fees and stress. Use the same spread-sizing unit across all reports.

### 9.4 QuantConnect free usage discipline

- Keep experiments **serial** on the one free node. Do not assume automated batch optimization is available on Free.
- Aim for a compact per-run summary to stay within 10 KB backtest logs; use native platform results for rich diagnostics.
- Respect maximum 10,000 orders/backtest; segment longer experiments if necessary, documenting how equity accounting carries between segments.
- Do not loop over full chains in debug logs, allocate enormous universes or write tens of thousands of plots.
- Do not use unsupported cloud-file extensions or exceed 25 files / 32 KB per file.
- Manually transfer only the strategy code; keep lengthy specifications and unit-test fixtures in the local repository.

---

## 10. Testing checklist and acceptance criteria

### Local pure-logic tests (no cloud credentials needed)

- 5 previous completed sessions only, including after weekends/holidays.
- Consistent normalization: split event does not generate a spurious SMA opening signal.
- First-minute close becomes available after the bar completes, not during the prior minute.
- Above-SMA yields short call vertical; below-SMA yields short put vertical; equal/missing -> no trade.
- For bearish calls, K_long > K_short; for bullish puts, K_long < K_short; both legs share expiry/multiplier.
- OTM % chooses the nearest VALID historically present strike without crossing spot.
- Compute credit, width, max payout loss, buying-power request, multiplier 100 and P&L in correct units.
- TP (debit < initial credit), SL (debit multiple), and time exit have correct boundary/priority semantics.
- A missing quote, stale side, invalid credit or unavailable expiry generates a logged skip reason, not an invented fill.
- Daily max-loss and one-trade/day rules block additional orders.

### Required cloud LEAN integration tests

- One known historical SPY 0DTE session receives actual minute OptionChain and QuoteBar data.
- Quote bars have valid bid and ask fields for BOTH proposed legs, with timestamps and plausible spreads.
- A baseline net-credit combo entry is **actually supported** by the free cloud backtester and can be reconciled leg-by-leg.
- Same-bar order-placement versus fill timing audit with next-interval enforcement; reproduce a test where a future quote would be tempting and assert it is NOT used early.
- Quantify default LEAN fill and commission assumptions; verify a wider simulated bid/ask **reduces**, never improves, spread P&L.
- Test limit order nonfill, late quote, wide quote, missing leg quote, rejected order and state transition wherever feasible; note which scenarios require model extensions.
- Force-close before expiration; verify resulting option and stock inventory is flat.
- Replay the same source revision and parameters twice; outputs match up to documented environment/data version changes.
- Run a short two-week/one-month experiment before expanding historical span; produce a performance report with explicit caveats.

### Backtesting validity GATES (all must pass before serious performance interpretation)

1. **Data gate:** Actual usable SPY 0DTE minute quote bars for selected historical dates.
2. **Causality gate:** Verified zero look-ahead for all indicators, chain selection and fills.
3. **Structure gate:** Both legs complete a properly sized, same-expiration credit vertical.
4. **Economics gate:** Quote-side fills and appropriate commissions affect the portfolio correctly.
5. **Risk gate:** No positions unintentionally held through option expiration or unknown residual exposure.
6. **Reproducibility gate:** Config and code revision are recorded, outputs can be reproduced.
7. **Robustness gate:** Candidate meets predeclared out-of-sample and execution-stress criteria; otherwise it is rejected/unverified.

A failed gate should report FAIL or UNVERIFIED, not default to PASS.

---

## 11. Repo layout and libraries (no code implementation mandated by this document)

**Proposed small local Git repository:**

```text
0dte-sma5-lean/
  README.md
  PROJECT_SPEC_LEAN_v2.md              # this document (local only)
  DECISIONS_NEEDED.md
  EXPERIMENT_PROTOCOL.md
  DATA_CAPABILITY_AUDIT.md
  MANUAL_CLOUD_SYNC.md
  CHANGELOG.md
  qc_cloud/
    main.py                             # QCAlgorithm / LEAN entry point
    strategy_config.py                  # small portable research parameters
    signal_rules.py                     # pure signal rules
    spread_rules.py                     # spread selection and risk math
    execution_rules.py                  # position/exits/fill scenario controls
    audit_utils.py                      # concise logging/metadata
  tests/
    fixtures/                           # small deterministic synthetic fixtures
    test_signal_rules.py
    test_spread_rules.py
    test_causality.py
    test_risk_and_exits.py
  experiments/
    RUN_REGISTER.csv                    # config/version/result references, not bulk QC data
    summaries/                          # permitted manually entered/exported aggregates
```

Cloud IDE project should use only compatible `qc_cloud/*.py` modules, not `.md`/`.csv` docs. Keep individual source files under Free file-size quota. Adapt the file count if imports/IDE execution reveal limitations; do not force a complex package layout into the hosted editor.

**Libraries / dependencies:**

| Environment | Tool | Role |
|---|---|---|
| QuantConnect Cloud | **LEAN Python API (`QCAlgorithm`)** | Historical data, scheduling, option universe, orders, portfolio, reporting |
| QuantConnect Cloud | Python standard library | Dates, typed structures, enums, math, small state, logging if supported |
| Local Codex | `pytest` | Deterministic pure-logic unit tests |
| Local Codex | `ruff` (optional) | Lint/format portable `.py` modules |
| Local analysis (optional) | `pandas`, `numpy` | Allowed summary stats and experiment comparison |
| Local analysis (optional) | `scipy`, `matplotlib` | Inference/visuals for manually exported aggregate results |
| Git | Version control | Reproducible source tags and frozen configs |

**Removed as initial dependencies:** `alpaca-py`, `pyarrow`, `duckdb`, `exchange_calendars` (cloud uses LEAN calendars), `pydantic` and `tenacity` unless later justified. Do not add Streamlit yet: QuantConnect already has a results UI. Do not assume all local dependencies are installed on the QuantConnect cloud nodes.

---

## 12. Revised development milestones (everything before paper trading happens around LEAN)

| Milestone | Scope | Success / stop gate |
|---|---|---|
| **M0 - Project conversion** | Convert previous spec to LEAN-first repository, organize configs, tests and manual cloud workflow | Local syntax/tests pass; old custom simulator/Alpaca ingestion is not required |
| **M1 - FREE CLOUD FEASIBILITY POC** | First SPY 0DTE quote-bar subscription, one session, two eligible legs, probe native LEAN combo order and fill reporting | **GO only if actual free account provides expected data, objects and functionality** |
| **M2 - SMA5 signal** | Previous-five-day price basis, opening-time causality, daily signal, eligibility log | Independent local tests and cloud event-time tests pass |
| **M3 - Contract/spread construction** | Same-day chain, OTM strike selection, width/credit/liquidity filters, defined-loss sizing | Historical listed strikes; correct cash/contract risk mathematics |
| **M4 - Execution realism** | Audited combo orders, conservative/stressed fills, stops, time exit, expiration protection | No fake same-bar profitable fills; no unresolved inventory |
| **M5 - Research validation** | Chronological OOS, small parameter grid, walk-forward, fee/slippage stress, frozen holdout and clear reject/accept report | Reproducible out-of-sample result with all backtesting caveats |
| **M6 - Paper trading** | New independent scope; account/approvals/broker integration to be evaluated later | Not authorized by this file |

**Milestone handoffs:** After each milestone, Codex writes `STATUS.md` locally with what was implemented, what was tested offline, what was verified on the user's QuantConnect Cloud account, blockers, instructions for any manual action, and the next gate. Don't claim a cloud gate passed until a real backtest report or user-provided run evidence confirms it.

---

## 13. FIRST CODEX WORK ORDER (START HERE; M0 + M1 only)

1. Inspect repository contents. Preserve useful work, but identify/delete or deprecate the **custom event-driven backtester** and initial Alpaca data crawler plans. Do not delete user code or data without reviewing impact.
2. Create a minimal LEAN-compatible Python strategy scaffold and pure logic modules; do not attempt full strategy optimization or paper trading.
3. Build a small, versioned baseline parameter manifest and `DECISIONS_NEEDED.md` with unchosen strike distance, wing width, credit/liquidity thresholds, fill assumptions, sample range, and account capital.
4. Write offline deterministic tests for timestamps, 5 completed sessions, above/below SMA directional mapping, put/call strike order, spread payout math and no-trade behavior. Use synthetic fixtures.
5. Create `MANUAL_CLOUD_SYNC.md` describing how to create a free QuantConnect organization/project, enter `.py` files into the web IDE, configure the intended date window and run a backtest. **No `lean login`, `lean init`, `lean cloud push`, official CLI, or API required on Free.**
6. Make a **M1 data feasibility probe** for a single historical SPY regular session, ideally one date with confirmed 0DTE, that logs only a few summary facts: underlying minute data present, same-day contracts present, valid two-leg bid/ask quote bars present, timestamps/contract IDs, and cloud run cost/limits. Do not log full proprietary chain data.
7. Add a small LEAN **combo-limit order smoke test** with minimal hypothetical account capital and strict same-day flat exit. It is a simulator-only backtest, not paper or live trading. Determine whether default combo fills are optimistic and document source assumptions.
8. In `DATA_CAPABILITY_AUDIT.md`, record every item as VERIFIED (with actual run result), DOCUMENTED (official docs only), NOT TESTED or BLOCKED. Include free-tier restrictions and quote-bar limitations. Never confuse a documented feature with account-verified access.
9. Ensure source files are each under **32 KB**, cloud project has **<=25 supported files**, log output stays within quota, and total backtest orders remain within Free limit.
10. Report local test output and step-by-step manual actions required from the user to complete cloud validation; if access is not available, stop at documented tests and request the **minimum necessary** run result/evidence. **DO NOT** assume Codex can launch QuantConnect cloud backtests directly without the paid API/CLI.
11. **STOP AFTER M1.** Do not build further strategy features or begin optimization until the data-and-causality feasibility gate is reviewed.

### Required initial deliverables

- Minimal Git-compatible local repository and LEAN cloud-compatible Python starter project.
- Unit tests for baseline indicators, signal selection and credit spread arithmetic.
- `MANUAL_CLOUD_SYNC.md` with free cloud transfer instructions.
- `DATA_CAPABILITY_AUDIT.md` with documented vs verified capabilities.
- `DECISIONS_NEEDED.md` and an example baseline run manifest.
- `STATUS.md` reporting exactly what was and was not run, with links/identifiers for any user-confirmed cloud backtest.
- Zero broker access and zero paid subscription assumptions.

### Explicit success condition for M1

A single SPY 0DTE session processed in a **real free QuantConnect cloud backtest** with demonstrably time-valid underlying and two option-leg quote bars, and a correctly accounted (or explicitly rejected) simulated two-leg credit-spread transaction. If this cannot be achieved, provide precise blocker information; do not continue to infer profitability.

---

## 14. User decisions that remain open

Before freezing M3/M4, request or record choices for:

- SPY-only baseline vs also QQQ.
- Five previous daily closes vs opening-price SMA interpretation.
- Opening auction vs first completed 1-minute bar.
- Entry time(s), weekdays and macro-event avoidance.
- First **OTM short-strike distance** and **listed wing width**.
- Minimum credit, maximum quote age, bid/ask width and liquidity thresholds.
- Profit target, stop debit multiple, normal exit and emergency cutoff.
- Hypothetical capital, max loss/trade, daily loss budget, maximum concurrent positions.
- Fill assumptions, permitted trade time, test sample, parameter grid and out-of-sample boundaries.
- Formal go/no-go criteria after conservative costs.

The deliberately unresolved values should be marked `UNSET` until chosen. For a one-day M1 smoke test, Codex may use clearly labelled toy values that are not treated as the research baseline and cannot be promoted to live/paper settings.

---

## 15. Official documentation and source notes

Checked 2026-11-25. These are *documentation citations*, not evidence that the user's account has already run a successful cloud backtest.

1. QuantConnect organizations, Free-tier backtests/research/datasets and paid-tier API/CLI:  
   https://www.quantconnect.com/docs/v2/cloud-platform/organizations/tier-features
2. Free B-MICRO node, 200 backtests/day, 20-second startup, free order/log limits:  
   https://www.quantconnect.com/docs/v2/cloud-platform/backtesting/deployment
3. QuantConnect US Equity Options historical dataset, free cloud data, minute quote/trade bars and historical `History` limitations:  
   https://www.quantconnect.com/docs/v2/cloud-platform/datasets/quantconnect/us-equity-options
4. US equity-options data format including minute quote bid/ask:  
   https://www.quantconnect.com/docs/v2/lean-engine/data-format/equity-options
5. US equity-options universe, 0DTE filters and the previous-day nature of option-universe Greeks:  
   https://www.quantconnect.com/docs/v2/writing-algorithms/universes/equity-options
6. Combo limit orders and simulated simultaneous leg filling:  
   https://www.quantconnect.com/docs/v2/writing-algorithms/trading-and-orders/order-types/combo-limit-orders
7. Fill models, default assumptions and partial/stale fill warnings:  
   https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/trade-fills/key-concepts
8. Free Cloud IDE file extensions, 25-file and 32KB per-file quotas:  
   https://www.quantconnect.com/docs/v2/cloud-platform/projects/files
9. CLI explicitly requires a paid organization tier:  
   https://www.quantconnect.com/docs/v2/lean-cli/key-concepts/getting-started
10. Local data downloads are licensed/paid separately:  
    https://www.quantconnect.com/docs/v2/lean-cli/api-reference/lean-data-download
11. Original research baseline: saved report, `0DTE Options Strategies: Research Review, Data Requirements and Feasibility for SPY/QQQ`.

---

## 16. Final direction to Codex

**All research/backtesting phases before paper trading should now be centered on QuantConnect LEAN in the free cloud environment.** Keep our custom code limited to the SMA5 trading hypothesis, contract/risk selection, execution-model conservatism and independent validation; reuse LEAN for everything else. The first deliverable is **M0/M1 free-tier feasibility**, not a claimed profitable system. No paid plan, no local historical options bulk download, no Alpaca pre-paper dependency, no live or paper brokerage order submission, and no fabricated validation results.
