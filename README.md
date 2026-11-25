# 0DTE SPY/QQQ SMA5 Credit Spread — LEAN research repo

This is a research project: a contrarian SMA5 0DTE vertical credit spread,
backtested on **QuantConnect LEAN in the Free cloud tier**. It contains no
broker code and no paper or live trading. The strategy is **not validated**.

- Source of truth: [PROJECT_SPEC_LEAN_v2.md](PROJECT_SPEC_LEAN_v2.md)
- Current state: [STATUS.md](STATUS.md)
- How to run in the cloud: [MANUAL_CLOUD_SYNC.md](MANUAL_CLOUD_SYNC.md)
- What is verified vs. only documented: [DATA_CAPABILITY_AUDIT.md](DATA_CAPABILITY_AUDIT.md)
- Open choices: [DECISIONS_NEEDED.md](DECISIONS_NEEDED.md)

## Layout

```text
qc_cloud/            # the ONLY files that go into the QuantConnect Cloud project
  main.py            # QCAlgorithm: M1 probe + combo smoke test (LEAN API lives here only)
  strategy_config.py # profiles BASELINE (has UNSETs) and M1_TOY; validation; hash
  signal_rules.py    # SMA5 from prior completed sessions, opening bar, signal, timing
  spread_rules.py    # strike selection, quote QA, credit/debit, sizing, P&L units
  execution_rules.py # exits + precedence, position state machine, fill book, risk gate
  audit_utils.py     # compact log formatting and 10 KB log budget
tests/               # offline pytest on synthetic fixtures (no cloud, no data)
experiments/         # run register, manifests, manually copied run summaries
```

## Local tests

```powershell
python -m pytest -q
```
