import pytest

import spread_rules as sp
from fixtures.synthetic import strike_grid

STRIKES = strike_grid(490.0, 510.0)


def test_right_for_signal():
    assert sp.right_for_signal("BEAR_CALL_CREDIT") == sp.CALL
    assert sp.right_for_signal("BULL_PUT_CREDIT") == sp.PUT
    with pytest.raises(ValueError):
        sp.right_for_signal(None)


def test_short_strike_pct_otm():
    # spot 500.4 * 1.003 = 501.90 -> 502 ; 500.4 * 0.997 = 498.90 -> 498
    assert sp.select_short_strike(STRIKES, 500.4, 0.003, sp.CALL) == (502.0, None)
    assert sp.select_short_strike(STRIKES, 500.4, 0.003, sp.PUT) == (498.0, None)


def test_short_strike_never_crosses_spot():
    assert sp.select_short_strike(STRIKES, 500.0, 0.0, sp.CALL)[0] == 501.0
    assert sp.select_short_strike(STRIKES, 500.0, 0.0, sp.PUT)[0] == 499.0


def test_short_strike_uses_only_listed_strikes():
    gappy = [k for k in STRIKES if k != 502.0]
    assert sp.select_short_strike(gappy, 500.4, 0.003, sp.CALL)[0] == 503.0
    assert sp.select_short_strike([], 500.4, 0.003, sp.CALL) == (None, "NO_SHORT_STRIKE")
    assert sp.select_short_strike(STRIKES, 0, 0.003, sp.CALL) == (None, "INVALID_INPUT")


def test_long_strike_order_and_listing():
    assert sp.select_long_strike(STRIKES, 502.0, 2.0, sp.CALL) == (504.0, None)
    assert sp.select_long_strike(STRIKES, 498.0, 2.0, sp.PUT) == (496.0, None)
    k_long, _ = sp.select_long_strike(STRIKES, 502.0, 2.0, sp.CALL)
    assert k_long > 502.0
    k_long, _ = sp.select_long_strike(STRIKES, 498.0, 2.0, sp.PUT)
    assert k_long < 498.0
    assert sp.select_long_strike(STRIKES, 509.0, 2.0, sp.CALL) == (None, "WING_NOT_LISTED")


def test_entry_and_exit_prices_by_scenario():
    # short 0.40/0.42, long 0.10/0.12
    assert sp.entry_credit(0.40, 0.42, 0.10, 0.12) == pytest.approx(0.28)
    assert sp.entry_credit(0.40, 0.42, 0.10, 0.12, "mid") == pytest.approx(0.30)
    assert sp.entry_credit(0.40, 0.42, 0.10, 0.12, "adverse", 0.01) == pytest.approx(0.26)
    assert sp.exit_debit(0.40, 0.42, 0.10, 0.12) == pytest.approx(0.32)
    assert sp.exit_debit(0.40, 0.42, 0.10, 0.12, "mid") == pytest.approx(0.30)
    assert sp.exit_debit(0.40, 0.42, 0.10, 0.12, "adverse", 0.01) == pytest.approx(0.34)
    with pytest.raises(ValueError):
        sp.entry_credit(0.4, 0.42, 0.1, 0.12, "bogus")


@pytest.mark.parametrize("widen", [0.0, 0.01, 0.05, 0.2])
def test_wider_quotes_never_improve_spread_pnl(widen):
    base_c = sp.entry_credit(0.40, 0.42, 0.10, 0.12)
    base_d = sp.exit_debit(0.20, 0.22, 0.05, 0.07)
    c = sp.entry_credit(0.40 - widen, 0.42 + widen, 0.10 - widen, 0.12 + widen)
    d = sp.exit_debit(0.20 - widen, 0.22 + widen, 0.05 - widen, 0.07 + widen)
    assert c <= base_c + 1e-12
    assert d >= base_d - 1e-12
    assert (c - d) <= (base_c - base_d) + 1e-12


def test_validate_leg_quote_reasons():
    ok = {"bid": 0.40, "ask": 0.42, "age": 0, "ff": False}
    assert sp.validate_leg_quote(ok, 0, 0.5) is None
    assert sp.validate_leg_quote(None, 0) == "MISSING_QUOTE_BAR"
    assert sp.validate_leg_quote({"missing_side": True}, 0) == "MISSING_QUOTE_SIDE"
    assert sp.validate_leg_quote(dict(ok, ask=None), 0) == "MISSING_QUOTE_SIDE"
    assert sp.validate_leg_quote(dict(ok, ff=True), 0) == "STALE_FILL_FORWARD"
    assert sp.validate_leg_quote(dict(ok, age=2), 1) == "STALE_QUOTE"
    assert sp.validate_leg_quote(dict(ok, ask=0.0, bid=0.0), 0) == "NONPOSITIVE_QUOTE"
    assert sp.validate_leg_quote(dict(ok, bid=0.50), 0) == "CROSSED_QUOTE"
    assert sp.validate_leg_quote(dict(ok, ask=1.5), 0, 0.5) == "WIDE_QUOTE"
    assert sp.validate_leg_quote(dict(ok, bid=0.0, ask=0.01), 0, 0.5) is None


def test_validate_credit():
    assert sp.validate_credit(0.0, 2.0) == "NONPOSITIVE_CREDIT"
    assert sp.validate_credit(-0.1, 2.0) == "NONPOSITIVE_CREDIT"
    assert sp.validate_credit(2.0, 2.0) == "CREDIT_GE_WIDTH"
    assert sp.validate_credit(0.04, 2.0, min_credit=0.05) == "CREDIT_BELOW_MIN"
    assert sp.validate_credit(0.10, 2.0, min_ratio=0.1) == "CREDIT_RATIO_BELOW_MIN"
    assert sp.validate_credit(0.30, 2.0, 0.05, 0.1) is None


def test_spread_economics_units():
    e = sp.spread_economics(2.0, 0.35, 100, 3)
    assert e["max_gross_credit"] == pytest.approx(105.0)
    assert e["max_payoff_loss"] == pytest.approx(495.0)
    with pytest.raises(ValueError):
        sp.spread_economics(0, 0.35)


def test_sizing_uses_max_loss_not_credit():
    assert sp.size_spreads(100000, 0.0025, 2.0, 0.35) == 1  # 250 / 165
    assert sp.size_spreads(100000, 0.0025, 2.0, 0.35, fees_per_spread=90) == 0
    assert sp.size_spreads(10000, 0.0025, 2.0, 0.35) == 0
    assert sp.size_spreads(1000000, 0.0025, 2.0, 0.35) == 15  # 2500 / 165
    assert sp.size_spreads(100000, 0.0025, 2.0, 2.5) == 0


def test_realized_pnl_units():
    assert sp.realized_pnl(0.35, 0.10, 100, 2, 2.6) == pytest.approx(47.4)
    assert sp.realized_pnl(0.35, 0.70, 100, 1, 1.3) == pytest.approx(-36.3)


def test_net_premium_from_fills():
    entry = [(-2, 0.40), (2, 0.05)]
    assert -sp.net_premium_per_share(entry, 2) == pytest.approx(0.35)
    exit_ = [(2, 0.12), (-2, 0.02)]
    assert sp.net_premium_per_share(exit_, 2) == pytest.approx(0.10)
    with pytest.raises(ValueError):
        sp.net_premium_per_share(entry, 0)


def test_combo_limit_price_sign_and_rounding():
    assert sp.combo_limit_price_for_credit(0.357) == -0.35
    assert sp.combo_limit_price_for_credit(0.35) == -0.35
    with pytest.raises(ValueError):
        sp.combo_limit_price_for_credit(0.004)


def test_classify_fill():
    assert sp.classify_fill(-1, 0.40, 0.40, 0.42) == "SELL_AT_BID"
    assert sp.classify_fill(-1, 0.41, 0.40, 0.42) == "SELL_INSIDE"
    assert sp.classify_fill(-1, 0.42, 0.40, 0.42) == "SELL_AT_ASK_OR_BETTER"
    assert sp.classify_fill(-1, 0.39, 0.40, 0.42) == "SELL_BELOW_BID"
    assert sp.classify_fill(1, 0.42, 0.40, 0.42) == "BUY_AT_ASK"
    assert sp.classify_fill(1, 0.41, 0.40, 0.42) == "BUY_INSIDE"
    assert sp.classify_fill(1, 0.40, 0.40, 0.42) == "BUY_AT_BID_OR_BETTER"
    assert sp.classify_fill(1, 0.43, 0.40, 0.42) == "BUY_ABOVE_ASK"
    assert sp.classify_fill(1, 0.43, None, 0.42) == "NO_QUOTE"
