"""Compact audit/logging helpers. Pure Python: no LEAN imports.

Free tier: 10 KB of logs per backtest, 3 MB/day. LogBudget keeps routine lines
under a soft cap and reserves headroom for priority lines (FLAG, SUMMARY).
"""


def fmt(value):
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, float):
        text = "%.4f" % value
        text = text.rstrip("0").rstrip(".")
        return text if text not in ("", "-0") else "0"
    if value is None:
        return "-"
    return str(value).replace(" ", "_")


def kv(**fields):
    return " ".join("%s=%s" % (k, fmt(v)) for k, v in fields.items())


class ReasonCounter(object):
    def __init__(self):
        self.counts = {}

    def add(self, reason, n=1):
        self.counts[reason] = self.counts.get(reason, 0) + n

    def get(self, reason):
        return self.counts.get(reason, 0)

    def total(self):
        return sum(self.counts.values())

    def compact(self, limit=15):
        items = sorted(self.counts.items(), key=lambda kv_: (-kv_[1], kv_[0]))
        text = ",".join("%s:%d" % (k, v) for k, v in items[:limit])
        if len(items) > limit:
            text += ",+%d_more" % (len(items) - limit)
        return text


class LogBudget(object):
    def __init__(self, soft_limit=7000, hard_limit=9500):
        self.soft = soft_limit
        self.hard = hard_limit
        self.used = 0
        self.dropped = 0

    def allow(self, line, priority=False):
        size = len(line.encode("utf-8")) + 1
        limit = self.hard if priority else self.soft
        if self.used + size > limit:
            self.dropped += 1
            return False
        self.used += size
        return True
