"""Small deterministic SYNTHETIC fixtures. Not market data."""
from datetime import date, timedelta

# Synthetic holiday set (Jan 2024: New Year and MLK day are real closures).
HOLIDAYS = {date(2024, 1, 1), date(2024, 1, 15)}


def is_open(d):
    return d.weekday() < 5 and d not in HOLIDAYS


def sessions_between(start, end):
    out, d = [], start
    while d <= end:
        if is_open(d):
            out.append(d)
        d += timedelta(days=1)
    return out


def daily_closes(sessions, start=470.0, step=1.0):
    return [(d, start + i * step) for i, d in enumerate(sessions)]


def strike_grid(lo, hi, step=1.0):
    n = int(round((hi - lo) / step))
    return [lo + i * step for i in range(n + 1)]
