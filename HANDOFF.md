# HANDOFF — SMA5 0DTE project (read this first, before anything else)

Date: 2026-11-26 · Git: branch `master`, commit `c3e7a88` · Config version 0.1.0 · M1_TOY hash `bf50bcbe4586`

---

## 0. RULES FOR THE NEW CHAT (non-negotiable)

1. **This project runs on QuantConnect LEAN (Python), QuantConnect Cloud Free tier. Nothing else.**
2. **Alpaca is OUT of scope.** No Alpaca data, no Alpaca API, no `alpaca-py`, no broker code of any kind.
   `PROJECT_SPEC_LEAN_v2.md` mentions Alpaca only as the **old v1 plan that was replaced**
   (v1 = Alpaca data + custom Python simulator; v2 = QuantConnect LEAN). Alpaca might be looked at again
   only *after* a future paper-trading phase, which is far away. Do not plan, code or suggest Alpaca work.
3. **No custom backtester / simulator, no data crawler.** LEAN is the engine; QuantConnect-hosted minute
   option trade + quote bars are the data.
4. Ignore any older project, folder, memory or file about Alpaca, a custom simulator, or a data crawler.
   The only project is the folder containing this file.
5. USD 0 budget. No paid data, no paid QuantConnect tier, no live/funded orders, no automatic broker deployment.
6. Free tier means: no LEAN CLI / API / `lean cloud push`. Code reaches the cloud by **copy-paste into the
   QuantConnect web IDE**. Limits: ≤25 files, ≤32 KB each, ~10 KB of logs per backtest, 10k orders.
7. **Never fabricate or assume a QuantConnect result.** Only results the user pastes count.
8. **STOP AFTER M1** (spec §13.11): do not build M2+ features or optimise until the M1 gate is reviewed.
9. Default simulated fills are not real executions; no performance marketing claims.

## 1. Where we are

| Item | State |
|---|---|
| M0 — LEAN-first repo | Done |
| M1 — one-day feasibility probe (`qc_cloud/main.py`) | Code done; 75 offline tests pass (`python -m pytest -q`) |
| M1 cloud backtest "Square Blue Beaver" (SPY, 2024-03-13, profile M1_TOY) | Ran on QuantConnect; **results not read yet** |
| M1 GO/NO-GO | Waiting for those results |
| M2+ | Not started, on purpose |

Nothing is VERIFIED in the cloud yet. `DATA_CAPABILITY_AUDIT.md` items A1–A8, B1–B10, C1–C11 are all open.
Audit item **C3** (combo-limit sign: legs [short −1, long +1], qty > 0, limit = −credit, floored to $0.01) is an
unverified assumption.

## 2. Immediate next step (what the new chat should do)

1. Read, in this order: this file, `PROJECT_SPEC_LEAN_v2.md`, `STATUS.md`, `DATA_CAPABILITY_AUDIT.md`,
   `DECISIONS_NEEDED.md`, `MANUAL_CLOUD_SYNC.md`, `experiments/RUN_REGISTER.csv`.
2. Run `python -m pytest -q` → expect **75 passed**.
3. Take the M1 results the user pastes (from the QuantConnect web IDE):
   - backtest ID/URL and run time;
   - full **Logs** tab (tags: INIT, SESSION, CHAIN, SIGNAL, SKIP, ENTRY_SUBMIT, FILL, ENTRY_FILLED,
     EXIT_SUBMIT, EXIT_FILLED, RECON, DAY, FLAG, SUMMARY*);
   - **Overview** stats: Total Orders, Net Profit, Fees, End Equity, runtime stats `cfg`, `trades`, `flags`, `flat`;
   - **Orders** tab: symbol, quantity, fill price, time, status, fee;
   - any build/runtime errors verbatim.
4. From them: fill `DATA_CAPABILITY_AUDIT.md`, add the row to `experiments/RUN_REGISTER.csv`
   (run_id M1-SMOKE-001), save `experiments/summaries/M1-SMOKE-001.md`, update `STATUS.md`,
   then give the **M1 GO/NO-GO** against audit items A2, B1–B7, C1–C9.
5. If the build failed: fix only what the error says, note the change in `CHANGELOG.md`, user re-pastes the file.
6. Then: re-run once to check SUMMARY lines are identical (reproducibility).

## 3. QuantConnect project

- Project `SMA5_0DTE_M1` (Python, Free tier) in the user's QuantConnect account (Algorithm Lab).
- Exactly 6 cloud files, flat, no folders: `main.py`, `strategy_config.py`, `signal_rules.py`,
  `spread_rules.py`, `execution_rules.py`, `audit_utils.py` — copies of `qc_cloud/*.py`.
- Parameters (optional; defaults apply): `profile=M1_TOY`, `start_date=2024-03-13`, `end_date=2024-03-13`, `verbose=1`.
- Expected lint warnings (not blocking): missing AlgorithmImports in helper files, try/except & getattr
  discouraged, `Position` name clash.
- Do not export raw option quote/chain data from QuantConnect (licence). Our own log lines are fine.
- Known issue: on the user's work PC, Kaspersky Endpoint Security (IT-managed) rewrites the page CSP and breaks
  the results panel ("Could not register service workers … violates the Content Security Policy").
  Use another laptop; IT exception needed for `*.quantconnect.com`, `*.code-cdn.quantconnect.com`.

## 4. Files

| Path | Role |
|---|---|
| `qc_cloud/main.py` (22.6 KB) | `Sma5ZeroDteProbe(QCAlgorithm)` — the only file using the LEAN API |
| `qc_cloud/strategy_config.py` | `BASELINE` + `M1_TOY` profiles, `validate_config`, `config_hash` |
| `qc_cloud/signal_rules.py` | previous-5-session SMA, opening-bar availability, direction, causal timing |
| `qc_cloud/spread_rules.py` | strikes, quote QA, credit/debit (mid / quoted_side / adverse), sizing, P&L, combo price |
| `qc_cloud/execution_rules.py` | exit precedence, state machine, fill book, daily risk gate |
| `qc_cloud/audit_utils.py` | compact logs, reason counter, 10 KB log budget |
| `tests/` | 75 synthetic tests incl. free-tier quota check |
| `PROJECT_SPEC_LEAN_v2.md` | **source of truth** |
| `STATUS.md`, `DATA_CAPABILITY_AUDIT.md`, `DECISIONS_NEEDED.md`, `MANUAL_CLOUD_SYNC.md`, `EXPERIMENT_PROTOCOL.md`, `CHANGELOG.md`, `README.md` | project docs |
| `experiments/RUN_REGISTER.csv`, `experiments/manifests/M1_TOY.json` | run log, frozen toy config |

## 5. Strategy (short)

- Underlying SPY (QQQ later as a separate replication). 0DTE options, one trade per day, flat by 12:00.
- **Signal (known at 09:31):** first completed 1-min close vs mean of the previous 5 sessions' raw closes.
  Above → **bear call credit spread**; below → **bull put credit spread** (contrarian).
- **Entry 10:15 ET.** Short strike X% OTM, long strike $W further OTM; both legs need current-minute,
  non-fill-forward bid & ask. Credit = short bid − long ask. Fill ≥ 1 bar after decision.
- **Exits (precedence):** HARD_EXIT 15:00 > TIME_EXIT 12:00 > HOLD_NO_VALID_QUOTE > STOP (debit ≥ 2× credit)
  > TAKE_PROFIT (debit ≤ 50% of credit) > HOLD. Intrabar ambiguity → stop.
- **Risk:** 0.25% of NAV per trade, 0.5% daily loss cap, max 1 open, no re-entry, skip early-close days.
- **Fills:** quoted_side default; mid = benchmark only; adverse = stress.
- Breakeven win rate at TP 0.5 / SL 2.0: 66.7% before fees, ~72.4% with $2.60 round-trip fee.
- One $2-wide, $0.30-credit spread at 0.25% risk needs ≈ $68k capital.
- M1_TOY (smoke test only, not research): 0.3% OTM, $2 wide, min credit $0.05, max leg width $0.50,
  5-bar limit timeout, $10k capital, fixed 1 spread.

## 6. Open decisions (user)

- 7 blocking values for BASELINE: `short_otm_pct`, `spread_width_usd`, `min_entry_credit_usd`,
  `min_credit_to_max_loss`, `max_leg_bid_ask_width_usd`, `limit_timeout_bars`, `capital_base_usd`
  (credit and quote-width values only after the quote audit). Confirm risk per trade (0.25%).
- Offered, not yet answered: add a "Volatility and big-gap days" section to the Strategy Breakdown doc and plan
  gap (09:31 open vs prior close) and opening-range (09:30–10:15) logging for M2 — log and stratify first,
  commit to 1–2 filters in advance, test out of sample. **Do not implement before the M1 gate.**
- Before M5: sample range, train/validation/holdout, small predeclared grid, go/no-go criteria, commission model.

## 7. Claude Docs (user's account)

- Handoff: https://claude.ai/artifact/7FF4sBGRDoTnZgEPdBjjEV
- Project Notes: https://claude.ai/artifact/K2DFA7gnd781yEb4SMSaML
- Strategy Breakdown (34 settings, "Your choice" column): https://claude.ai/artifact/XKzYdqzokpKtT1zHRJbPEy
