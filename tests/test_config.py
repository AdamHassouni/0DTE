import json
import os

import pytest

import strategy_config as sc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_baseline_refuses_to_run_with_unset_decisions():
    errors = sc.validate_config(sc.BASELINE)
    unset = sorted(e for e in errors if e.startswith("UNSET:"))
    assert unset == sorted("UNSET:" + k for k in sc.USER_DECISION_KEYS)
    assert len(errors) == len(unset)  # nothing else wrong with the baseline


def test_toy_profile_is_valid_and_labelled():
    assert sc.validate_config(sc.M1_TOY) == []
    assert sc.is_toy(sc.M1_TOY) and not sc.is_toy(sc.BASELINE)


def test_fixed_quantity_only_in_toy():
    cfg = dict(sc.M1_TOY, profile="RESEARCH")
    assert "fixed_quantity_override allowed only in TOY profiles" in sc.validate_config(cfg)


def test_bad_values_rejected():
    for key, val in (("entry_time_et", "08:00"), ("hard_exit_et", "15:59"),
                     ("stop_debit_multiple", 1.0), ("execution_delay_bars", 0),
                     ("fill_scenario", "magic"), ("expiration_dte", 1),
                     ("entry_time_et", "noon")):
        assert sc.validate_config(dict(sc.M1_TOY, **{key: val})), key
    assert sc.validate_config(dict(sc.M1_TOY, fill_scenario="adverse"))


def test_load_profile_and_overrides():
    cfg = sc.load_profile("M1_TOY", {"short_otm_pct": 0.005})
    assert cfg["short_otm_pct"] == 0.005
    assert sc.M1_TOY["short_otm_pct"] == 0.003  # source untouched
    with pytest.raises(KeyError):
        sc.load_profile("M1_TOY", {"nope": 1})
    with pytest.raises(KeyError):
        sc.load_profile("LIVE")


def test_hash_stable_and_sensitive():
    assert sc.config_hash(sc.M1_TOY) == sc.config_hash(dict(sc.M1_TOY))
    assert sc.config_hash(sc.M1_TOY) != sc.config_hash(dict(sc.M1_TOY, short_otm_pct=0.004))


def test_run_manifest_matches_code():
    path = os.path.join(ROOT, "experiments", "manifests", "M1_TOY.json")
    with open(path) as fh:
        manifest = json.load(fh)
    assert manifest["config_hash"] == sc.config_hash(sc.M1_TOY)
    assert manifest["config"] == json.loads(json.dumps(sc.M1_TOY))
