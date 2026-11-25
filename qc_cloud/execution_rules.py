"""Position state, exits and daily risk gates (M09, M10).

Pure Python: no LEAN imports.

Exit precedence (documented, spec section 7):
  HARD_EXIT > TIME_EXIT > HOLD_NO_VALID_QUOTE > STOP_LOSS > TAKE_PROFIT > HOLD
Intrabar ambiguity: if the bar's worst-case debit touched the stop, the stop
wins even when the close-based debit also satisfies the target. A target that
was touched only intrabar is NOT credited.
"""
from datetime import datetime, timedelta

HOLD = "HOLD"
HOLD_NO_QUOTE = "HOLD_NO_VALID_QUOTE"
TAKE_PROFIT = "TAKE_PROFIT"
STOP_LOSS = "STOP_LOSS"
TIME_EXIT = "TIME_EXIT"
HARD_EXIT = "HARD_EXIT"
EXIT_ACTIONS = (TAKE_PROFIT, STOP_LOSS, TIME_EXIT, HARD_EXIT)
EPS = 1e-9


def take_profit_debit(credit, capture):
    if not 0 < capture < 1:
        raise ValueError("capture must be in (0,1)")
    return credit * (1.0 - capture)


def stop_debit(credit, multiple):
    if multiple <= 1:
        raise ValueError("stop multiple must be > 1")
    return credit * multiple


def evaluate_exit(entry_credit, now, time_exit, hard_exit, tp_capture, sl_multiple,
                  debit=None, debit_high=None):
    """now/time_exit/hard_exit: datetime.time. debit: close-based exit debit
    per share (None if no valid quote). debit_high: bar worst-case debit.
    Returns (action, note)."""
    if entry_credit is None or entry_credit <= 0:
        raise ValueError("entry_credit must be > 0")
    if now >= hard_exit:
        return HARD_EXIT, ""
    if now >= time_exit:
        return TIME_EXIT, ""
    if debit is None:
        return HOLD_NO_QUOTE, ""
    tp = take_profit_debit(entry_credit, tp_capture)
    sl = stop_debit(entry_credit, sl_multiple)
    worst = debit if debit_high is None else max(debit, debit_high)
    if worst >= sl - EPS:
        note = ""
        if debit < sl - EPS:
            note = "INTRABAR_STOP_TOUCH"
        if debit <= tp + EPS:
            note = "AMBIGUOUS_TP_AND_SL_RESOLVED_AS_STOP"
        return STOP_LOSS, note
    if debit <= tp + EPS:
        return TAKE_PROFIT, ""
    return HOLD, ""


def effective_hard_exit(hard_exit, session_close, buffer_minutes=30):
    """Earlier of configured hard exit and (session close - buffer)."""
    if session_close is None:
        return hard_exit
    base = datetime(2000, 1, 1, session_close.hour, session_close.minute)
    cutoff = (base - timedelta(minutes=buffer_minutes)).time()
    return min(hard_exit, cutoff)


# ------------------------------------------------------------------ state
TRANSITIONS = {
    "candidate": ("approved", "rejected"),
    "approved": ("submitted", "rejected"),
    "submitted": ("accepted", "filled", "partially_filled", "cancelled", "rejected"),
    "accepted": ("filled", "partially_filled", "cancelled", "rejected"),
    "partially_filled": ("filled", "cancelled"),
    "filled": ("exit_requested",),
    "exit_requested": ("exit_filled", "exit_partially_filled", "filled"),
    "exit_partially_filled": ("exit_filled",),
    "exit_filled": ("closed",),
}
TERMINAL_STATES = ("rejected", "cancelled", "closed")
OPEN_STATES = ("partially_filled", "filled", "exit_requested", "exit_partially_filled")


class InvalidTransition(Exception):
    pass


class Position(object):
    def __init__(self, key):
        self.key = key
        self.state = "candidate"
        self.history = [("candidate", None)]
        self.data = {}

    def transition(self, new_state, note=None):
        if new_state not in TRANSITIONS.get(self.state, ()):
            raise InvalidTransition("%s -> %s" % (self.state, new_state))
        self.state = new_state
        self.history.append((new_state, note))

    @property
    def is_open(self):
        return self.state in OPEN_STATES

    @property
    def is_terminal(self):
        return self.state in TERMINAL_STATES

    @property
    def counts_as_realized(self):
        return self.state == "closed"


class FillBook(object):
    """Tracks leg fills of one combo package against expected signed quantities."""

    def __init__(self, expected):
        self.expected = dict(expected)
        self.fills = dict((k, []) for k in expected)
        self.fees = 0.0

    def add(self, key, qty, price, fee=0.0):
        if key not in self.expected:
            raise KeyError("Unexpected leg: %s" % key)
        exp = self.expected[key]
        new_total = self.filled(key) + qty
        if exp * qty <= 0 or abs(new_total) > abs(exp) + EPS:
            raise ValueError("Overfill or wrong side on %s" % key)
        self.fills[key].append((qty, price))
        self.fees += abs(fee)

    def filled(self, key):
        return sum(q for q, _ in self.fills[key])

    def is_complete(self):
        return all(abs(self.filled(k) - e) <= EPS for k, e in self.expected.items())

    def any_filled(self):
        return any(self.fills[k] for k in self.fills)

    def all_fills(self):
        out = []
        for k in self.fills:
            out.extend(self.fills[k])
        return out


class DailyRiskGate(object):
    def __init__(self, max_entries_per_day, max_open_positions, daily_loss_limit_usd):
        self.max_entries = max_entries_per_day
        self.max_open = max_open_positions
        self.loss_limit = daily_loss_limit_usd
        self.session = None
        self.entries = 0
        self.realized = 0.0

    def reset(self, session_date):
        self.session = session_date
        self.entries = 0
        self.realized = 0.0

    def can_enter(self, open_positions, unrealized=0.0):
        if self.session is None:
            return False, "RISK_GATE_NOT_RESET"
        if self.entries >= self.max_entries:
            return False, "MAX_ENTRIES_REACHED"
        if open_positions >= self.max_open:
            return False, "MAX_OPEN_POSITIONS"
        if self.realized + unrealized <= -self.loss_limit + EPS:
            return False, "DAILY_LOSS_LIMIT"
        return True, None

    def record_entry(self):
        self.entries += 1

    def record_pnl(self, pnl):
        self.realized += pnl
