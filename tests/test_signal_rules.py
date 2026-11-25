from datetime import date, datetime

import pytest

import signal_rules as sr
from fixtures.synthetic import daily_closes, is_open, sessions_between


def test_previous_sessions_skips_weekend_and_holiday():
    # Tue 2024-01-16 follows MLK Monday (closed) and a weekend.
    got = sr.previous_sessions(date(2024, 1, 16), is_open, 5)
    assert got == [date(2024, 1, 8), date(2024, 1, 9), date(2024, 1, 10),
                   date(2024, 1, 11), date(2024, 1, 12)]


def test_previous_sessions_none_when_calendar_exhausted():
    assert sr.previous_sessions(date(2024, 1, 16), lambda d: False, 5) is None


def test_sma_uses_five_previous_completed_sessions_only():
    sess = sessions_between(date(2024, 1, 2), date(2024, 1, 16))
    closes = daily_closes(sess)  # includes 2024-01-16 itself (today)
    today = date(2024, 1, 16)
    expected = sr.previous_sessions(today, is_open, 5)
    sma, window, reason = sr.compute_sma(closes, today, 5, expected)
    assert reason is None
    assert [d for d, _ in window] == expected
    prior = [c for d, c in closes if d in expected]
    assert sma == pytest.approx(sum(prior) / 5)
    assert today not in [d for d, _ in window]


def test_sma_ignores_future_bars():
    sess = sessions_between(date(2024, 1, 2), date(2024, 1, 31))
    closes = daily_closes(sess)
    today = date(2024, 1, 16)
    a, _, _ = sr.compute_sma(closes, today, 5)
    b, _, _ = sr.compute_sma([x for x in closes if x[0] < today], today, 5)
    assert a == b


def test_sma_insufficient_history():
    closes = daily_closes(sessions_between(date(2024, 1, 2), date(2024, 1, 4)))
    assert sr.compute_sma(closes, date(2024, 1, 16), 5)[2] == "INSUFFICIENT_HISTORY"


def test_sma_missing_session_detected():
    sess = sessions_between(date(2024, 1, 2), date(2024, 1, 12))
    sess.remove(date(2024, 1, 10))  # data gap
    expected = sr.previous_sessions(date(2024, 1, 16), is_open, 5)
    reason = sr.compute_sma(daily_closes(sess), date(2024, 1, 16), 5, expected)[2]
    assert reason == "HISTORY_SESSION_MISMATCH"


def test_sma_duplicate_and_invalid():
    d = date(2024, 1, 10)
    assert sr.compute_sma([(d, 1.0), (d, 2.0)], date(2024, 1, 16), 1)[2] == \
        "DUPLICATE_SESSION_BAR"
    assert sr.compute_sma([(d, 0.0)], date(2024, 1, 16), 1)[2] == "INVALID_CLOSE"


def test_daily_bar_session_date_both_lean_conventions():
    assert sr.daily_bar_session_date(datetime(2024, 1, 12, 16, 0)) == date(2024, 1, 12)
    assert sr.daily_bar_session_date(datetime(2024, 1, 13, 0, 0)) == date(2024, 1, 12)
    assert sr.daily_bar_session_date(datetime(2024, 11, 29, 13, 0)) == date(2024, 11, 29)


def test_split_does_not_generate_spurious_signal():
    sess = sessions_between(date(2024, 1, 2), date(2024, 1, 12))
    closes = daily_closes(sess, start=400.0, step=0.5)
    # 2:1 split overnight: raw open halves, raw SMA does not.
    out = sr.build_daily_signal(closes, date(2024, 1, 16), 201.0)
    assert out["signal"] is None
    assert out["reason"] == "SUSPECTED_CORPORATE_ACTION"


def test_signal_mapping_contrarian():
    assert sr.signal_direction(101.0, 100.0) == (sr.BEAR_CALL, None)
    assert sr.signal_direction(99.0, 100.0) == (sr.BULL_PUT, None)
    assert sr.signal_direction(100.0, 100.0) == (None, "OPEN_EQUALS_SMA")
    assert sr.signal_direction(None, 100.0) == (None, "MISSING_INPUT")
    assert sr.signal_direction(-1.0, 100.0) == (None, "INVALID_INPUT")


def test_signal_trend_control_flips():
    assert sr.signal_direction(101.0, 100.0, "trend") == (sr.BULL_PUT, None)
    assert sr.signal_direction(99.0, 100.0, "trend") == (sr.BEAR_CALL, None)
    with pytest.raises(ValueError):
        sr.signal_direction(99.0, 100.0, "bogus")


def test_signal_min_distance():
    assert sr.signal_direction(100.05, 100.0, min_distance_pct=0.001) == \
        (None, "BELOW_MIN_DISTANCE")
    assert sr.signal_direction(100.2, 100.0, min_distance_pct=0.001)[0] == sr.BEAR_CALL


def test_build_daily_signal_missing_open():
    sess = sessions_between(date(2024, 1, 2), date(2024, 1, 12))
    out = sr.build_daily_signal(daily_closes(sess), date(2024, 1, 16), None)
    assert out["signal"] is None and out["reason"] == "NO_OPENING_OBSERVATION"
    assert out["sma"] is not None


def test_signal_frozen_once_per_day():
    st = sr.DailySignalState()
    st.freeze(date(2024, 1, 16), {"signal": sr.BULL_PUT})
    with pytest.raises(RuntimeError):
        st.freeze(date(2024, 1, 16), {"signal": sr.BEAR_CALL})
    assert st.get(date(2024, 1, 16))["signal"] == sr.BULL_PUT
