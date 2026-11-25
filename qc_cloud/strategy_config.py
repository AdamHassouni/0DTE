"""Versioned research parameters for the SMA5 0DTE credit-spread study (M01).

Pure Python: no LEAN imports. Safe to unit-test locally and to paste into the
QuantConnect Cloud IDE as a project file.

Unresolved user decisions are kept as UNSET (None). validate_config() refuses
to run a profile while any remain, so the research BASELINE cannot be run until
the user fills DECISIONS_NEEDED.md. M1_TOY holds clearly labelled toy values
for the one-day feasibility probe; it is NOT a research baseline and must never
be promoted to paper/live settings.
"""
import hashlib
import json
from datetime import time as dtime

UNSET = None
CONFIG_VERSION = "0.1.0"

# Values the user must choose before a research baseline may run.
USER_DECISION_KEYS = (
    "short_otm_pct",
    "spread_width_usd",
    "min_entry_credit_usd",
    "min_credit_to_max_loss",
    "max_leg_bid_ask_width_usd",
    "limit_timeout_bars",
    "capital_base_usd",
)

FILL_SCENARIOS = ("mid", "quoted_side", "adverse")

BASELINE = {
    "config_version": CONFIG_VERSION,
    "profile": "BASELINE",
    # market and signal (spec 8.1)
    "underlying": "SPY",
    "sma_lookback_sessions": 5,
    "sma_price_basis": "raw_close",
    "opening_observation": "first_minute_close",
    "signal_direction": "contrarian",
    "min_open_sma_distance_pct": 0.0,
    "max_corporate_action_jump": 0.25,
    "entry_time_et": "10:15",
    "skip_early_close_days": True,
    "allow_reentry": False,
    # option construction and liquidity (spec 8.2)
    "expiration_dte": 0,
    "strike_selector": "pct_otm",
    "short_otm_pct": UNSET,
    "spread_width_usd": UNSET,
    "min_entry_credit_usd": UNSET,
    "min_credit_to_max_loss": UNSET,
    "max_quote_age_minutes": 0,
    "max_leg_bid_ask_width_usd": UNSET,
    "max_chain_strikes_each_side": 30,
    "contract_multiplier": 100,
    # risk, exit and simulation (spec 8.3)
    "profit_target_capture": 0.50,
    "stop_debit_multiple": 2.0,
    "time_exit_et": "12:00",
    "hard_exit_et": "15:00",
    "risk_fraction_nav": 0.0025,
    "daily_loss_fraction_nav": 0.005,
    "max_open_positions": 1,
    "max_entries_per_day": 1,
    "fill_scenario": "quoted_side",
    "execution_delay_bars": 1,
    "adverse_slippage_per_leg_usd": 0.0,
    "limit_timeout_bars": UNSET,
    "capital_base_usd": UNSET,
    "fixed_quantity_override": UNSET,
}

# Toy values for the M1 smoke test ONLY (spec section 14, last paragraph).
M1_TOY = dict(BASELINE)
M1_TOY.update({
    "profile": "M1_TOY_NOT_RESEARCH",
    "short_otm_pct": 0.003,
    "spread_width_usd": 2.0,
    "min_entry_credit_usd": 0.05,
    "min_credit_to_max_loss": 0.0,
    "max_leg_bid_ask_width_usd": 0.50,
    "limit_timeout_bars": 5,
    "capital_base_usd": 10000.0,
    # 0.25% of $10k = $25 cannot fund one $2-wide spread; the toy run forces
    # one spread so the combo path is exercised. Logged as sized vs forced.
    "fixed_quantity_override": 1,
})

PROFILES = {"BASELINE": BASELINE, "M1_TOY": M1_TOY}


def load_profile(name, overrides=None):
    if name not in PROFILES:
        raise KeyError("Unknown profile: %s" % name)
    cfg = dict(PROFILES[name])
    for key, value in (overrides or {}).items():
        if key not in cfg:
            raise KeyError("Unknown config key: %s" % key)
        cfg[key] = value
    return cfg


def parse_time(text):
    """'HH:MM' (America/New_York) -> datetime.time. Raises ValueError."""
    parts = str(text).split(":")
    if len(parts) != 2:
        raise ValueError("Bad HH:MM time: %r" % (text,))
    hour, minute = int(parts[0]), int(parts[1])
    return dtime(hour, minute)


def unresolved_keys(cfg):
    return [k for k in USER_DECISION_KEYS if cfg.get(k) is UNSET]


def is_toy(cfg):
    return "TOY" in str(cfg.get("profile", ""))


def validate_config(cfg):
    """Return a list of error strings; empty list means runnable."""
    errors = ["UNSET:" + k for k in unresolved_keys(cfg)]

    def need(cond, msg):
        if not cond:
            errors.append(msg)

    need(cfg.get("underlying") in ("SPY", "QQQ"), "underlying must be SPY or QQQ")
    lb = cfg.get("sma_lookback_sessions")
    need(isinstance(lb, int) and lb >= 1, "sma_lookback_sessions must be int >= 1")
    need(cfg.get("sma_price_basis") == "raw_close", "only raw_close basis implemented")
    need(cfg.get("opening_observation") == "first_minute_close",
         "only first_minute_close opening implemented")
    need(cfg.get("signal_direction") in ("contrarian", "trend"),
         "signal_direction must be contrarian or trend")
    need(cfg.get("strike_selector") == "pct_otm", "only pct_otm selector implemented")
    need(cfg.get("expiration_dte") == 0, "only 0DTE implemented")
    need(cfg.get("contract_multiplier") == 100, "contract_multiplier must be 100")
    need(cfg.get("fill_scenario") in FILL_SCENARIOS, "bad fill_scenario")
    if cfg.get("fill_scenario") == "adverse":
        need((cfg.get("adverse_slippage_per_leg_usd") or 0) > 0,
             "adverse scenario needs adverse_slippage_per_leg_usd > 0")
    need(isinstance(cfg.get("execution_delay_bars"), int)
         and cfg["execution_delay_bars"] >= 1, "execution_delay_bars must be >= 1")
    need(0 < cfg.get("profit_target_capture", 0) < 1, "profit_target_capture in (0,1)")
    need(cfg.get("stop_debit_multiple", 0) > 1, "stop_debit_multiple must be > 1")
    need(0 < cfg.get("risk_fraction_nav", 0) <= 0.05, "risk_fraction_nav in (0,0.05]")
    need(0 < cfg.get("daily_loss_fraction_nav", 0) <= 0.10,
         "daily_loss_fraction_nav in (0,0.10]")
    need(cfg.get("max_open_positions") == 1, "only max_open_positions=1 supported")
    need(cfg.get("max_entries_per_day") == 1, "only max_entries_per_day=1 supported")
    need(cfg.get("allow_reentry") is False, "reentry not supported in baseline")
    need(cfg.get("max_quote_age_minutes", -1) >= 0, "max_quote_age_minutes >= 0")
    try:
        entry = parse_time(cfg["entry_time_et"])
        t_exit = parse_time(cfg["time_exit_et"])
        hard = parse_time(cfg["hard_exit_et"])
        need(dtime(9, 31) < entry < t_exit <= hard <= dtime(15, 30),
             "need 09:31 < entry < time_exit <= hard_exit <= 15:30")
    except (KeyError, ValueError) as exc:
        errors.append("bad time: %s" % exc)

    positives = ("short_otm_pct", "spread_width_usd", "max_leg_bid_ask_width_usd",
                 "limit_timeout_bars", "capital_base_usd")
    for key in positives:
        if cfg.get(key) is not UNSET:
            need(cfg[key] > 0, key + " must be > 0")
    for key in ("min_entry_credit_usd", "min_credit_to_max_loss"):
        if cfg.get(key) is not UNSET:
            need(cfg[key] >= 0, key + " must be >= 0")
    if cfg.get("fixed_quantity_override") is not UNSET:
        need(is_toy(cfg), "fixed_quantity_override allowed only in TOY profiles")
    return errors


def config_hash(cfg):
    blob = json.dumps(cfg, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]
