from datetime import date, time

import pytest

import execution_rules as ex

C = 0.40  # entry credit per share -> TP debit 0.20, SL debit 0.80
ARGS = dict(time_exit=time(12, 0), hard_exit=time(15, 0), tp_capture=0.5, sl_multiple=2.0)


def ev(now, debit=None, high=None):
    return ex.evaluate_exit(C, now, debit=debit, debit_high=high, **ARGS)


def test_levels():
    assert ex.take_profit_debit(0.4, 0.5) == pytest.approx(0.2)
    assert ex.stop_debit(0.4, 2.0) == pytest.approx(0.8)
    with pytest.raises(ValueError):
        ex.take_profit_debit(0.4, 1.0)
    with pytest.raises(ValueError):
        ex.stop_debit(0.4, 1.0)


def test_boundaries_inclusive():
    assert ev(time(10, 30), 0.20)[0] == ex.TAKE_PROFIT
    assert ev(time(10, 30), 0.2001)[0] == ex.HOLD
    assert ev(time(10, 30), 0.80)[0] == ex.STOP_LOSS
    assert ev(time(10, 30), 0.7999)[0] == ex.HOLD


def test_time_precedence():
    assert ev(time(12, 0), 0.10)[0] == ex.TIME_EXIT
    assert ev(time(11, 59), 0.10)[0] == ex.TAKE_PROFIT
    assert ev(time(15, 0), 0.10)[0] == ex.HARD_EXIT
    assert ev(time(12, 0), None)[0] == ex.TIME_EXIT  # caller must still find a quote


def test_no_quote_holds_not_invented_exit():
    assert ev(time(10, 30), None) == (ex.HOLD_NO_QUOTE, "")


def test_intrabar_ambiguity_resolves_to_stop():
    action, note = ev(time(10, 30), 0.18, high=0.85)
    assert action == ex.STOP_LOSS
    assert note == "AMBIGUOUS_TP_AND_SL_RESOLVED_AS_STOP"
    action, note = ev(time(10, 30), 0.50, high=0.85)
    assert (action, note) == (ex.STOP_LOSS, "INTRABAR_STOP_TOUCH")


def test_intrabar_target_touch_not_credited():
    # bar close debit 0.30 (above TP); intrabar low not used for TP credit
    assert ev(time(10, 30), 0.30, high=0.35)[0] == ex.HOLD


def test_invalid_credit():
    with pytest.raises(ValueError):
        ex.evaluate_exit(0.0, time(10, 30), debit=0.1, **ARGS)


def test_effective_hard_exit_half_day():
    assert ex.effective_hard_exit(time(15, 0), time(13, 0)) == time(12, 30)
    assert ex.effective_hard_exit(time(15, 0), time(16, 0)) == time(15, 0)
    assert ex.effective_hard_exit(time(15, 0), None) == time(15, 0)


def test_position_happy_path():
    p = ex.Position("x")
    for s in ("approved", "submitted", "filled", "exit_requested", "exit_filled", "closed"):
        p.transition(s)
    assert p.counts_as_realized and p.is_terminal and not p.is_open


def test_position_invalid_transitions():
    p = ex.Position("x")
    with pytest.raises(ex.InvalidTransition):
        p.transition("filled")
    p.transition("approved")
    p.transition("submitted")
    p.transition("filled")
    p.transition("exit_requested")
    with pytest.raises(ex.InvalidTransition):
        p.transition("closed")  # unfilled exit is not a closed trade
    assert not p.counts_as_realized and p.is_open
    p.transition("filled")  # dead exit order -> back to open inventory
    assert p.is_open


def test_fill_book():
    b = ex.FillBook({"S": -2, "L": 2})
    b.add("S", -1, 0.40, 0.65)
    assert b.any_filled() and not b.is_complete()
    b.add("S", -1, 0.41, 0.65)
    b.add("L", 2, 0.05, 1.3)
    assert b.is_complete()
    assert b.fees == pytest.approx(2.6)
    with pytest.raises(ValueError):
        b.add("L", 1, 0.05)  # overfill
    with pytest.raises(KeyError):
        b.add("X", 1, 0.05)
    with pytest.raises(ValueError):
        ex.FillBook({"S": -1}).add("S", 1, 0.4)  # wrong side


def test_daily_risk_gate():
    g = ex.DailyRiskGate(1, 1, 50.0)
    assert g.can_enter(0) == (False, "RISK_GATE_NOT_RESET")
    g.reset(date(2024, 3, 13))
    assert g.can_enter(0) == (True, None)
    assert g.can_enter(1) == (False, "MAX_OPEN_POSITIONS")
    g.record_entry()
    assert g.can_enter(0) == (False, "MAX_ENTRIES_REACHED")
    g.reset(date(2024, 3, 14))
    g.record_pnl(-50.0)
    assert g.can_enter(0) == (False, "DAILY_LOSS_LIMIT")
    g.reset(date(2024, 3, 15))
    assert g.can_enter(0, unrealized=-60.0) == (False, "DAILY_LOSS_LIMIT")
