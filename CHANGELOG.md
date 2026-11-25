# Changelog

## 0.1.0 — 2026-11-25 (M0 + M1 code, cloud run pending)
- New LEAN-first repository built from spec v2.0. There was no earlier code, so nothing was deprecated.
- Pure-logic modules: config/profiles, SMA5 signal, spread selection and pricing, exits and risk, audit.
- M1 cloud probe `qc_cloud/main.py`: 0DTE data facts, one combo-limit credit-spread entry, combo-market exit, fill classification, causality flag, P&L reconciliation and flat-inventory check.
- 75 offline tests.
- Docs: MANUAL_CLOUD_SYNC, DATA_CAPABILITY_AUDIT, DECISIONS_NEEDED, EXPERIMENT_PROTOCOL, STATUS.
