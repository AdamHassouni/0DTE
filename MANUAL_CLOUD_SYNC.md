# Manual Cloud Sync (QuantConnect Free tier)

No `lean login`, `lean init`, `lean cloud push`, CLI or API is used. The Free
tier does not include them. Everything is copy and paste in the web IDE.

## One-time setup

1. Sign in at https://www.quantconnect.com and confirm your organization is on the **Free** tier.
2. **Algorithm Lab → Create New Algorithm → Python.** Name it `SMA5_0DTE_M1`.
3. The new project already has a `main.py`. Keep it; you will replace what's in it.

## Files to create in the Cloud project (exactly 6)

Create each file in the project panel with **New File** and use these exact names
(no folders). Paste the full contents of the matching local file:

| Cloud file | Local source |
|---|---|
| `main.py` | `qc_cloud/main.py` (replace the default contents) |
| `strategy_config.py` | `qc_cloud/strategy_config.py` |
| `signal_rules.py` | `qc_cloud/signal_rules.py` |
| `spread_rules.py` | `qc_cloud/spread_rules.py` |
| `execution_rules.py` | `qc_cloud/execution_rules.py` |
| `audit_utils.py` | `qc_cloud/audit_utils.py` |

Do **not** upload `.md`, `.csv`, `.json` or `tests/` files. Free projects allow
at most 25 files of 32 KB each. `pytest tests/test_cloud_quota.py` checks this locally.

Before pasting, run `python -m pytest -q` locally and record the git commit
hash, which goes in the run register.

## Parameters (optional)

Project panel → **Parameters**. If you leave these unset, the defaults apply:

| Name | Default | Notes |
|---|---|---|
| `profile` | `M1_TOY` | `BASELINE` refuses to run until DECISIONS_NEEDED.md is filled |
| `start_date` | `2024-03-13` | `YYYY-MM-DD` |
| `end_date` | `2024-03-13` | Keep to one session for the first run |
| `verbose` | `1` | `0` = priority lines only (use for longer ranges) |

## Run

1. Click **Backtest** (on Free, expect about 20 s of node startup).
2. If the build fails, copy the exact error text into `experiments/summaries/`.
   Do not change any logic to make it build without noting the change.

## What to copy back (only your own run outputs)

Create `experiments/summaries/M1-SMOKE-001.md` and paste into it:

1. Backtest ID / URL and date and time of the run.
2. **Logs tab**: the full log. It is under 10 KB by design and contains only
   our compact summary lines, never chain dumps.
3. **Overview statistics**: Total Orders, Net Profit, Fees, End Equity, and the
   runtime statistics `cfg`, `trades`, `flags`, `flat`.
4. **Orders tab**: for each order, the symbol, quantity, fill price, time,
   status and fee. Typing them in by hand is fine.
5. Any warnings or errors in the console.

Do not export or copy raw historical option quote or chain data. Licensing
restricts that data to cloud use.

Then add a row to `experiments/RUN_REGISTER.csv`.

## Re-run for reproducibility

Run the same code and parameters a second time and compare the SUMMARY lines.
They should be identical unless QuantConnect's data version changed.
