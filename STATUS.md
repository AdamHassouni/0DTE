# STATUS — M0 complete locally · M1 code ready · M1 cloud gate NOT YET RUN

Date: 2026-11-25 · Config version 0.1.0 · M1_TOY config hash `bf50bcbe4586`

## Implemented
- **M0**: LEAN-first repo. The folder was empty, so there was no old simulator or crawler to deprecate. It contains 6 cloud-compatible `.py` files, with the LEAN API confined to `main.py`.
- **M1 probe** (`qc_cloud/main.py`), for one SPY session (default 2024-03-13):
  - logs underlying minute count, first-minute open, 5-session raw SMA with window dates checked against LEAN's calendar, and 0DTE chain size and strike range;
  - picks a toy 0.3%-OTM, $2-wide vertical on the contrarian side and checks both legs' current-minute, non-fill-forward bid and ask;
  - submits one `combo_limit_order` at the quoted-side credit (rounded down to the cent);
  - classifies each leg fill against its bid and ask, and flags fills at or before the decision minute;
  - exits with `combo_market_order` on TP / SL / 12:00 time exit, with a safety net 15 minutes before the close;
  - reconciles model P&L with the change in portfolio NAV and asserts flat inventory at the end.

## Tested offline (synthetic fixtures only)
`python -m pytest -q` → **75 passed**. Coverage includes:
- previous-5-session SMA across weekends and holidays, gaps, duplicates, and a poisoned "today" bar;
- split blocking, opening-bar availability, contrarian/trend mapping, and the signal freeze;
- strike order and listed-strike-only selection, quote QA reasons, credit/debit for mid/quoted/adverse, and monotonicity in quote width;
- ×100 units, max-loss sizing, P&L, and combo limit sign and rounding;
- exit precedence and boundaries, the ambiguous intrabar case resolving to the stop, the state machine, the fill book and daily gates;
- config validation and hash, the manifest matching the code, and cloud quota, Python 3.11 syntax and pure-import checks.

## Verified on QuantConnect Cloud
**Nothing yet.** No backtest has been run, and none is claimed.

## Not verifiable offline (needs the cloud run)
- `main.py` uses LEAN API calls I could not execute locally. They are written to the current snake_case Python API but have not been run. Likely breakpoints are the `self.history[TradeBar]` path (it falls back to a DataFrame), `exchange.hours.*` (wrapped in try), and `portfolio.items()` (has a fallback).
- The combo-limit credit sign convention (audit item C3) is an assumption.

## Manual action required from you
1. Follow `MANUAL_CLOUD_SYNC.md`: paste the 6 files and run one backtest with the default parameters.
2. Bring back the **full log text** (under 10 KB), the overview statistics, the Orders tab rows, and any build or runtime errors.
3. If the build fails, the error text alone is enough to fix it.

## Next gate
**M1 GO/NO-GO** is reviewed from that run evidence, using DATA_CAPABILITY_AUDIT items A2, B1–B7 and C1–C9.
Per spec §13.11, **work stops here**: no M2+ features and no optimization until the gate is reviewed.
