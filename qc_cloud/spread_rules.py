"""Contract selection, spread pricing and risk math (M06, M07, M08).

Pure Python: no LEAN imports. Units: prices and credits are USD PER SHARE;
multiply by the contract multiplier (100) and number of spreads for dollars.
"""
import math

CALL = "CALL"
PUT = "PUT"
EPS = 1e-9
SCENARIOS = ("mid", "quoted_side", "adverse")


def right_for_signal(signal):
    if signal == "BEAR_CALL_CREDIT":
        return CALL
    if signal == "BULL_PUT_CREDIT":
        return PUT
    raise ValueError("Unknown signal: %r" % (signal,))


# ------------------------------------------------------------------ strikes
def select_short_strike(strikes, spot, otm_pct, right):
    """First LISTED strike at or beyond spot*(1 +/- otm_pct), never crossing spot.

    Calls: smallest strike >= target and > spot. Puts: largest <= target and < spot.
    Returns (strike, reason).
    """
    if spot is None or spot <= 0 or otm_pct is None or otm_pct < 0:
        return None, "INVALID_INPUT"
    listed = sorted(set(float(k) for k in strikes if k is not None and k > 0))
    if right == CALL:
        target = spot * (1.0 + otm_pct)
        cands = [k for k in listed if k >= target - EPS and k > spot]
        return (cands[0], None) if cands else (None, "NO_SHORT_STRIKE")
    if right == PUT:
        target = spot * (1.0 - otm_pct)
        cands = [k for k in listed if k <= target + EPS and k < spot]
        return (cands[-1], None) if cands else (None, "NO_SHORT_STRIKE")
    raise ValueError("Unknown right: %r" % (right,))


def select_long_strike(strikes, short_strike, width, right, tol=1e-6):
    """The listed wing exactly `width` further OTM than the short strike."""
    if width is None or width <= 0:
        return None, "INVALID_WIDTH"
    want = short_strike + width if right == CALL else short_strike - width
    for k in strikes:
        if abs(float(k) - want) <= tol:
            return float(k), None
    return None, "WING_NOT_LISTED"


# ------------------------------------------------------------------ quotes
def validate_leg_quote(q, max_age_minutes, max_width=None):
    """q: dict(bid, ask, age, ff) or None. Returns reason or None if usable.

    A bid of 0 is allowed (far-OTM long legs); ask must be > 0.
    """
    if q is None:
        return "MISSING_QUOTE_BAR"
    if q.get("missing_side"):
        return "MISSING_QUOTE_SIDE"
    bid, ask = q.get("bid"), q.get("ask")
    if bid is None or ask is None:
        return "MISSING_QUOTE_SIDE"
    if q.get("ff"):
        return "STALE_FILL_FORWARD"
    if q.get("age", 0) > max_age_minutes + EPS:
        return "STALE_QUOTE"
    if bid < 0 or ask <= 0:
        return "NONPOSITIVE_QUOTE"
    if bid > ask + EPS:
        return "CROSSED_QUOTE"
    if max_width is not None and ask - bid > max_width + EPS:
        return "WIDE_QUOTE"
    return None


def _check(scenario):
    if scenario not in SCENARIOS:
        raise ValueError("Unknown fill scenario: %r" % (scenario,))


def entry_credit(short_bid, short_ask, long_bid, long_ask,
                 scenario="quoted_side", slippage_per_leg=0.0):
    """Net credit per share to OPEN (sell short leg, buy long leg).

    mid is a NON-EXECUTABLE benchmark. quoted_side = short bid - long ask.
    adverse = quoted_side minus slippage on each leg.
    """
    _check(scenario)
    if scenario == "mid":
        return (short_bid + short_ask) / 2.0 - (long_bid + long_ask) / 2.0
    credit = short_bid - long_ask
    if scenario == "adverse":
        credit -= 2.0 * slippage_per_leg
    return credit


def exit_debit(short_bid, short_ask, long_bid, long_ask,
               scenario="quoted_side", slippage_per_leg=0.0):
    """Net debit per share to CLOSE (buy back short leg, sell long leg)."""
    _check(scenario)
    if scenario == "mid":
        return (short_bid + short_ask) / 2.0 - (long_bid + long_ask) / 2.0
    debit = short_ask - long_bid
    if scenario == "adverse":
        debit += 2.0 * slippage_per_leg
    return debit


def validate_credit(credit, width, min_credit=None, min_ratio=None):
    """Reason string or None. ratio = credit / max payoff loss per share."""
    if credit is None or credit <= EPS:
        return "NONPOSITIVE_CREDIT"
    if credit >= width - EPS:
        return "CREDIT_GE_WIDTH"
    if min_credit is not None and credit < min_credit - EPS:
        return "CREDIT_BELOW_MIN"
    if min_ratio is not None and credit / (width - credit) < min_ratio - EPS:
        return "CREDIT_RATIO_BELOW_MIN"
    return None


# ------------------------------------------------------------------ risk
def spread_economics(width, credit, multiplier=100, quantity=1):
    if width <= 0:
        raise ValueError("width must be > 0")
    return {
        "max_gross_credit": credit * multiplier * quantity,
        "max_payoff_loss": (width - credit) * multiplier * quantity,
    }


def size_spreads(nav, risk_fraction, width, credit, multiplier=100, fees_per_spread=0.0):
    """Number of spreads whose idealized max loss + fees fits nav*risk_fraction."""
    per_spread = (width - credit) * multiplier + fees_per_spread
    if per_spread <= 0 or nav <= 0 or risk_fraction <= 0:
        return 0
    return int(math.floor(nav * risk_fraction / per_spread + 1e-12))


def realized_pnl(credit, debit, multiplier, quantity, fees):
    return (credit - debit) * multiplier * quantity - fees


def combo_limit_price_for_credit(credit, tick=0.01):
    """LEAN combo limit price for legs [short -1, long +1] and quantity > 0.

    Net combo price = sum(ratio * leg price) = -(credit), so a credit is a
    NEGATIVE limit. The credit is rounded DOWN to the tick (conservative).
    ASSUMPTION to verify in M1: see DATA_CAPABILITY_AUDIT.md item C3.
    """
    floored = math.floor(credit / tick + 1e-9) * tick
    if floored <= 0:
        raise ValueError("credit rounds to <= 0")
    return -round(floored, 2)


def net_premium_per_share(fills, spreads):
    """fills: [(signed_qty, price)]. +ve = net debit paid, -ve = net credit."""
    if spreads <= 0:
        raise ValueError("spreads must be > 0")
    return sum(q * p for q, p in fills) / float(spreads)


def classify_fill(qty, price, bid, ask):
    """Where a leg fill sits versus that leg's quote at fill time."""
    if bid is None or ask is None or ask <= 0:
        return "NO_QUOTE"
    if qty < 0:
        if price < bid - EPS:
            return "SELL_BELOW_BID"
        if abs(price - bid) <= EPS:
            return "SELL_AT_BID"
        if price < ask - EPS:
            return "SELL_INSIDE"
        return "SELL_AT_ASK_OR_BETTER"
    if price > ask + EPS:
        return "BUY_ABOVE_ASK"
    if abs(price - ask) <= EPS:
        return "BUY_AT_ASK"
    if price > bid + EPS:
        return "BUY_INSIDE"
    return "BUY_AT_BID_OR_BETTER"
