"""SMA5 / opening-price / daily-signal rules (M04, M05) and timing helpers.

Pure Python: no LEAN imports. All times are America/New_York, naive datetimes,
as LEAN presents them to the algorithm (self.time).
"""
from datetime import time as dtime, timedelta

BEAR_CALL = "BEAR_CALL_CREDIT"  # open above SMA (contrarian) -> short call vertical
BULL_PUT = "BULL_PUT_CREDIT"    # open below SMA (contrarian) -> short put vertical

SESSION_OPEN = dtime(9, 30)
ONE_MINUTE = timedelta(minutes=1)


# ------------------------------------------------------------------ calendar
def previous_sessions(session_date, is_open, count, max_lookback_days=40):
    """The `count` trading sessions strictly before session_date, oldest first.

    is_open(date) -> bool is the exchange calendar (LEAN's in the cloud).
    """
    out = []
    day = session_date - timedelta(days=1)
    steps = 0
    while len(out) < count and steps < max_lookback_days:
        if is_open(day):
            out.append(day)
        day -= timedelta(days=1)
        steps += 1
    if len(out) < count:
        return None
    return sorted(out)


def daily_bar_session_date(end_time):
    """Map a LEAN daily-bar END time to its session date.

    LEAN daily bars end either at the session close (16:00, or 13:00 on half
    days) with precise end times, or at 00:00 of the following day.
    """
    if (end_time.hour, end_time.minute, end_time.second) == (0, 0, 0):
        return (end_time - timedelta(days=1)).date()
    return end_time.date()


# ------------------------------------------------------------------ SMA
def compute_sma(daily_closes, session_date, lookback=5, expected_prior_sessions=None):
    """SMA of the `lookback` previous COMPLETED sessions' closes.

    daily_closes: iterable of (session_date, close). Bars dated on or after
    session_date are ignored (never use today's or future prices).
    Returns (sma, window, reason) where reason is None on success.
    """
    prior = sorted((d, c) for d, c in daily_closes if d < session_date)
    dates = [d for d, _ in prior]
    if len(set(dates)) != len(dates):
        return None, [], "DUPLICATE_SESSION_BAR"
    window = prior[-lookback:]
    if len(window) < lookback:
        return None, window, "INSUFFICIENT_HISTORY"
    if expected_prior_sessions is not None:
        expected = sorted(expected_prior_sessions)[-lookback:]
        if [d for d, _ in window] != expected:
            return None, window, "HISTORY_SESSION_MISMATCH"
    if any(c is None or c <= 0 for _, c in window):
        return None, window, "INVALID_CLOSE"
    return sum(c for _, c in window) / float(lookback), window, None


def suspected_corporate_action(window_closes, open_price, max_jump=0.25):
    """True if any consecutive step in closes..open moves more than max_jump.

    On a raw-price basis a split makes the SMA and today's open incomparable;
    such a session must not produce a signal until rebasing is implemented.
    """
    seq = list(window_closes) + [open_price]
    for a, b in zip(seq, seq[1:]):
        if a <= 0 or abs(b / a - 1.0) > max_jump:
            return True
    return False


# ------------------------------------------------------------------ opening
def opening_bar_usable(bar_start, bar_end, now):
    """True only for the completed 09:30-09:31 bar, and only at/after 09:31."""
    return (bar_start.time() == SESSION_OPEN
            and bar_end - bar_start == ONE_MINUTE
            and now >= bar_end)


# ------------------------------------------------------------------ signal
def signal_direction(open_price, sma_value, mode="contrarian", min_distance_pct=0.0):
    """Returns (signal, reason). signal is BEAR_CALL, BULL_PUT or None."""
    if open_price is None or sma_value is None:
        return None, "MISSING_INPUT"
    if open_price <= 0 or sma_value <= 0:
        return None, "INVALID_INPUT"
    if open_price == sma_value:
        return None, "OPEN_EQUALS_SMA"
    if abs(open_price - sma_value) / sma_value < min_distance_pct:
        return None, "BELOW_MIN_DISTANCE"
    above = open_price > sma_value
    if mode == "contrarian":
        return (BEAR_CALL if above else BULL_PUT), None
    if mode == "trend":
        return (BULL_PUT if above else BEAR_CALL), None
    raise ValueError("Unknown signal mode: %s" % mode)


def build_daily_signal(daily_closes, session_date, open_price, lookback=5,
                       mode="contrarian", min_distance_pct=0.0,
                       expected_prior_sessions=None, max_jump=0.25):
    """Full pre-trade pipeline for one session. Returns a dict (never raises
    on data problems; the reason field explains every no-signal outcome)."""
    out = {"session": session_date, "sma": None, "open": open_price,
           "signal": None, "reason": None, "window": []}
    sma_value, window, reason = compute_sma(daily_closes, session_date, lookback,
                                            expected_prior_sessions)
    out["window"] = window
    if reason:
        out["reason"] = reason
        return out
    out["sma"] = sma_value
    if open_price is None:
        out["reason"] = "NO_OPENING_OBSERVATION"
        return out
    if suspected_corporate_action([c for _, c in window], open_price, max_jump):
        out["reason"] = "SUSPECTED_CORPORATE_ACTION"
        return out
    out["signal"], out["reason"] = signal_direction(open_price, sma_value, mode,
                                                    min_distance_pct)
    return out


class DailySignalState(object):
    """Freezes exactly one signal decision per session."""

    def __init__(self):
        self.frozen = {}

    def freeze(self, session_date, result):
        if session_date in self.frozen:
            raise RuntimeError("Signal already frozen for %s" % session_date)
        self.frozen[session_date] = result
        return result

    def get(self, session_date):
        return self.frozen.get(session_date)


# ------------------------------------------------------------------ timing
def bar_is_usable(bar_end, decision_time):
    """A bar may inform a decision only once it has ended."""
    return bar_end <= decision_time


def latest_usable_bar(bars, decision_time):
    """bars: iterable of objects/tuples whose [0] is end time. Latest usable."""
    usable = [b for b in bars if bar_is_usable(b[0], decision_time)]
    return max(usable, key=lambda b: b[0]) if usable else None


def earliest_fill_time(decision_time, delay_bars, bar_minutes=1):
    return decision_time + timedelta(minutes=delay_bars * bar_minutes)


def fill_time_is_causal(fill_time, decision_time, delay_bars, bar_minutes=1):
    """A fill is causal only at or after decision + delay (no same-bar fills)."""
    return fill_time >= earliest_fill_time(decision_time, delay_bars, bar_minutes)
