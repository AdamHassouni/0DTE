# Experiment Protocol

The aim is to **accept or reject** the contrarian SMA5 0DTE credit-spread
hypothesis after realistic costs, not to produce a good-looking equity curve.
Full detail is in `PROJECT_SPEC_LEAN_v2.md` §9–10.

## Evidence tiers
- **A**: underlying-only conditional forward returns (directional check only).
- **B**: LEAN cloud backtest on historical minute option bid/ask bars. This is the primary evidence and the best achievable at $0.
- **C**: tick-level execution validation. Out of scope; never claim it.

## Validity gates (all must PASS before interpreting performance)
1. Data · 2. Causality · 3. Structure · 4. Economics · 5. Risk (flat inventory) ·
6. Reproducibility · 7. Robustness (predeclared OOS + stress).
A gate that hasn't been demonstrated is **UNVERIFIED**, never PASS.

## Run discipline
- One run per row in `experiments/RUN_REGISTER.csv`, giving the git commit, config hash, profile, date range, backtest ID and gate results.
- Freeze the config before running. Any change means a new config hash and a new run ID.
- Run serially on the single free node. Use `verbose=0` for long ranges.
- Run three cost scenarios for each candidate: `mid` (non-executable), `quoted_side`, `adverse`.
- Run controls: flipped direction (`signal_direction=trend`), plus no-filter and placebo variants once implemented.
- Hold out the most recent period, untouched, until the final evaluation. If it fails there, reject the candidate or restart with a new sealed holdout.

## Metrics per run
See spec §9.3. Never report only Sharpe or win rate. Always show net-after-cost
expectancy per spread and per dollar at risk, skip-reason counts, worst
session, and the cost decomposition.
