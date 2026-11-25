from datetime import date, datetime, timedelta

import signal_rules as sr
from fixtures.synthetic import daily_closes, sessions_between

D = date(2024, 3, 13)


def t(h, m, s=0):
    return datetime(2024, 3, 13, h, m, s)


def test_first_minute_close_available_only_after_bar_end():
    start, end = t(9, 30), t(9, 31)
    assert not sr.opening_bar_usable(start, end, t(9, 30, 59))
    assert sr.opening_bar_usable(start, end, t(9, 31))
    assert not sr.opening_bar_usable(t(9, 31), t(9, 32), t(9, 32))  # not the open bar


def test_bar_usable_only_after_end():
    assert sr.bar_is_usable(t(10, 15), t(10, 15))
    assert not sr.bar_is_usable(t(10, 16), t(10, 15))


def test_tempting_future_quote_not_used():
    # (end_time, credit). The 10:16 bar has a far better credit but is not
    # yet known at the 10:15 decision.
    bars = [(t(10, 14), 0.30), (t(10, 15), 0.31), (t(10, 16), 0.90)]
    chosen = sr.latest_usable_bar(bars, t(10, 15))
    assert chosen == (t(10, 15), 0.31)
    assert sr.latest_usable_bar(bars, t(10, 13)) is None


def test_no_same_bar_fill():
    decision = t(10, 15)
    assert not sr.fill_time_is_causal(decision, decision, 1)
    assert not sr.fill_time_is_causal(decision + timedelta(seconds=59), decision, 1)
    assert sr.fill_time_is_causal(t(10, 16), decision, 1)
    assert not sr.fill_time_is_causal(t(10, 16), decision, 2)
    assert sr.earliest_fill_time(decision, 2) == t(10, 17)


def test_sma_never_contains_today_even_if_supplied():
    sess = sessions_between(date(2024, 3, 1), D)
    closes = daily_closes(sess)
    closes_poisoned = [(d, 9999.0 if d == D else c) for d, c in closes]
    a = sr.compute_sma(closes, D, 5)[0]
    b = sr.compute_sma(closes_poisoned, D, 5)[0]
    assert a == b
