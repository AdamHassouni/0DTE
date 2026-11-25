# region imports
from AlgorithmImports import *
# endregion
"""SMA5 0DTE credit spread -- M1 FREE-CLOUD FEASIBILITY PROBE + COMBO SMOKE TEST.

SIMULATION ONLY. No brokerage connection, no paper or live deployment.
Default profile M1_TOY uses labelled toy values that are NOT the research
baseline. Each log tag maps to an item in DATA_CAPABILITY_AUDIT.md (local).

Project parameters (Cloud IDE > Project panel > Parameters, all optional):
  profile=M1_TOY | start_date=YYYY-MM-DD | end_date=YYYY-MM-DD | verbose=1/0

Log tags: INIT SESSION SIGNAL SKIP ENTRY_SUBMIT FILL ENTRY_FILLED EXIT_SUBMIT
          EXIT_FILLED RECON DAY FLAG SUMMARY*
"""
from datetime import datetime, time as dtime

import audit_utils as au
import execution_rules as ex
import signal_rules as sr
import spread_rules as sp
import strategy_config as sc

PRIORITY = ("INIT", "FLAG", "SUMMARY", "RECON", "ENTRY_FILLED", "EXIT_FILLED", "DAY")


class Sma5ZeroDteProbe(QCAlgorithm):

    # ================================================================ setup
    def initialize(self):
        profile = self.get_parameter("profile") or "M1_TOY"
        self.cfg = sc.load_profile(profile)
        errors = sc.validate_config(self.cfg)
        if errors:
            raise ValueError("CONFIG_INVALID " + ";".join(errors))
        self.cfg_hash = sc.config_hash(self.cfg)
        start = self._date_param("start_date", "2024-03-13")
        end = self._date_param("end_date", "2024-03-13")
        self.set_start_date(start.year, start.month, start.day)
        self.set_end_date(end.year, end.month, end.day)
        self.set_cash(float(self.cfg["capital_base_usd"]))
        self.verbose = (self.get_parameter("verbose") or "1") != "0"
        self.budget = au.LogBudget()

        ticker = self.cfg["underlying"]
        equity = self.add_equity(ticker, Resolution.MINUTE,
                                 data_normalization_mode=DataNormalizationMode.RAW)
        self.und = equity.symbol
        option = self.add_option(ticker, Resolution.MINUTE)
        n = int(self.cfg["max_chain_strikes_each_side"])
        option.set_filter(lambda u: u.include_weeklys().strikes(-n, n).expiration(0, 0))
        self.canonical = option.symbol

        c = self.cfg
        self.entry_t = sc.parse_time(c["entry_time_et"])
        self.time_exit_t = sc.parse_time(c["time_exit_et"])
        self.hard_exit_cfg = sc.parse_time(c["hard_exit_et"])
        self.mult = float(c["contract_multiplier"])
        self.scen = c["fill_scenario"]
        self.slip = float(c["adverse_slippage_per_leg_usd"] or 0.0)
        self.risk = ex.DailyRiskGate(c["max_entries_per_day"], c["max_open_positions"],
                                     c["daily_loss_fraction_nav"] * c["capital_base_usd"])
        self.skips = au.ReasonCounter()
        self.flags = au.ReasonCounter()
        self.counts = au.ReasonCounter()
        self.pnls = []
        self.session = None
        self.schedule.on(self.date_rules.every_day(self.und),
                         self.time_rules.before_market_close(self.und, 15),
                         self._safety_net)
        self._log("INIT", profile=c["profile"], cfg=self.cfg_hash, ver=c["config_version"],
                  start=str(start), end=str(end), cash=c["capital_base_usd"],
                  fill=self.scen, toy=sc.is_toy(c),
                  executable=self.scen != "mid")

    def _date_param(self, name, default):
        return datetime.strptime(self.get_parameter(name) or default, "%Y-%m-%d").date()

    # ================================================================ logging
    def _log(self, tag, **fields):
        line = tag + " " + au.kv(**fields)
        priority = tag.startswith(PRIORITY)
        if (self.verbose or priority) and self.budget.allow(line, priority):
            self.log(line)

    def _flag(self, name, **fields):
        self.flags.add(name)
        self._log("FLAG", f=name, **fields)

    def _skip(self, reason):
        self.skips.add(reason)
        self.session["outcome"] = "SKIP:" + str(reason)
        self._log("SKIP", d=str(self.session["date"]), why=reason)

    # ================================================================ sessions
    def _start_session(self, d):
        if self.session is not None:
            self._end_session()
        self.counts.add("SESSIONS")
        lookback = self.cfg["sma_lookback_sessions"]
        hours = self.securities[self.und].exchange.hours
        close_t = None
        try:
            close_t = hours.get_next_market_close(datetime(d.year, d.month, d.day), False).time()
        except Exception:
            self._flag("SESSION_CLOSE_UNKNOWN")
        expected = None
        try:
            expected = sr.previous_sessions(
                d, lambda x: bool(hours.is_date_open(datetime(x.year, x.month, x.day))),
                lookback)
        except Exception:
            self._flag("CALENDAR_CHECK_UNAVAILABLE")
        closes, src = self._daily_closes(lookback + 5)
        self.risk.reset(d)
        self.session = {
            "date": d, "close_t": close_t,
            "early_close": close_t is not None and close_t < dtime(16, 0),
            "hard_exit_t": ex.effective_hard_exit(self.hard_exit_cfg, close_t),
            "expected": expected, "closes": closes, "hist_src": src,
            "open_px": None, "und_minutes": 0, "n0dte": None, "chain_first": None,
            "decided": False, "signal": None, "position": None, "outcome": "NO_DECISION",
        }
        self._log("SESSION", d=str(d), close=str(close_t), hist=src, nhist=len(closes),
                  cal=expected is not None)

    def _end_session(self):
        s = self.session
        pos = s["position"]
        if pos is not None and not pos.is_terminal:
            self._flag("POSITION_NOT_CLOSED_AT_SESSION_END", d=str(s["date"]), st=pos.state)
        self._log("DAY", d=str(s["date"]), und_min=s["und_minutes"], n0dte=s["n0dte"],
                  chain_t=s["chain_first"], open=s["open_px"], sig=s["signal"],
                  out=s["outcome"])

    def _daily_closes(self, count):
        out = []
        try:
            for b in self.history[TradeBar](self.und, count, Resolution.DAILY):
                out.append((b.time.date(), float(b.close)))  # bar START date = session
            return out, "typed"
        except Exception:
            out = []
        try:
            df = self.history(self.und, count, Resolution.DAILY)
            if getattr(df.index, "nlevels", 1) > 1:
                df = df.droplevel(0)
            for ts, row in df.iterrows():
                out.append((sr.daily_bar_session_date(ts.to_pydatetime()), float(row["close"])))
            return out, "dataframe"
        except Exception:
            self._flag("HISTORY_FAILED")
            return [], "none"

    # ================================================================ data loop
    def on_data(self, slice):
        today = self.time.date()
        if self.session is None or self.session["date"] != today:
            self._start_session(today)
        s = self.session
        if self.und in slice.bars:
            bar = slice.bars[self.und]
            if not bar.is_fill_forward:
                s["und_minutes"] += 1
                if s["open_px"] is None and sr.opening_bar_usable(bar.time, bar.end_time,
                                                                  self.time):
                    s["open_px"] = float(bar.close)
        chain = slice.option_chains.get(self.canonical)
        if chain is not None and s["n0dte"] is None:
            zero = [x for x in chain if x.expiry.date() == today]
            s["n0dte"] = len(zero)
            s["chain_first"] = self.time.strftime("%H:%M")
            if zero:
                ks = [float(x.strike) for x in zero]
                self._log("CHAIN", d=str(today), t=s["chain_first"], n=len(zero),
                          kmin=min(ks), kmax=max(ks))
        now_t = self.time.time()
        if not s["decided"] and now_t >= self.entry_t:
            if now_t < self.time_exit_t:
                self._decide(slice, chain)
            else:
                s["decided"] = True
                self._skip("ENTRY_WINDOW_MISSED")
        if s["position"] is not None:
            self._manage(slice, s["position"])

    def _quote(self, slice, symbol):
        if symbol not in slice.quote_bars:
            return None
        qb = slice.quote_bars[symbol]
        if qb.bid is None or qb.ask is None:
            return {"missing_side": True}
        return {"bid": float(qb.bid.close), "ask": float(qb.ask.close),
                "bid_low": float(qb.bid.low), "ask_high": float(qb.ask.high),
                "age": (self.time - qb.end_time).total_seconds() / 60.0,
                "ff": bool(qb.is_fill_forward)}

    # ================================================================ entry
    def _decide(self, slice, chain):
        s = self.session
        c = self.cfg
        s["decided"] = True
        sig = sr.build_daily_signal(s["closes"], s["date"], s["open_px"],
                                    c["sma_lookback_sessions"], c["signal_direction"],
                                    c["min_open_sma_distance_pct"], s["expected"],
                                    c["max_corporate_action_jump"])
        s["signal"] = sig["signal"]
        win = sig["window"]
        self._log("SIGNAL", d=str(s["date"]), t=self.time.strftime("%H:%M"), sma=sig["sma"],
                  open=s["open_px"], sig=sig["signal"], why=sig["reason"],
                  w0=str(win[0][0]) if win else None, w1=str(win[-1][0]) if win else None)
        if s["early_close"] and c["skip_early_close_days"]:
            return self._skip("EARLY_CLOSE_SESSION")
        if sig["signal"] is None:
            return self._skip(sig["reason"])
        ok, why = self.risk.can_enter(open_positions=0)
        if not ok:
            return self._skip(why)
        if chain is None:
            return self._skip("NO_CHAIN")
        if self.und not in slice.bars or slice.bars[self.und].is_fill_forward:
            return self._skip("NO_FRESH_UNDERLYING_BAR")
        spot = float(slice.bars[self.und].close)
        right = sp.right_for_signal(sig["signal"])
        lean_right = OptionRight.CALL if right == sp.CALL else OptionRight.PUT
        by_k = {}
        for x in chain:
            if x.expiry.date() != s["date"] or x.right != lean_right:
                continue
            if x.symbol.underlying != self.und:
                continue
            k = float(x.strike)
            if k in by_k:
                self._flag("DUPLICATE_STRIKE", k=k)
                return self._skip("NONSTANDARD_CHAIN")
            by_k[k] = x
        if not by_k:
            return self._skip("NO_0DTE_CONTRACTS")
        k_s, why = sp.select_short_strike(list(by_k), spot, c["short_otm_pct"], right)
        if why:
            return self._skip(why)
        k_l, why = sp.select_long_strike(list(by_k), k_s, c["spread_width_usd"], right)
        if why:
            return self._skip(why)
        cs, cl = by_k[k_s], by_k[k_l]
        for x in (cs, cl):
            if float(self.securities[x.symbol].symbol_properties.contract_multiplier) != self.mult:
                return self._skip("NONSTANDARD_MULTIPLIER")
        qs, ql = self._quote(slice, cs.symbol), self._quote(slice, cl.symbol)
        for tag, q in (("SHORT_", qs), ("LONG_", ql)):
            why = sp.validate_leg_quote(q, c["max_quote_age_minutes"],
                                        c["max_leg_bid_ask_width_usd"])
            if why:
                return self._skip(tag + why)
        credit = sp.entry_credit(qs["bid"], qs["ask"], ql["bid"], ql["ask"], self.scen, self.slip)
        width = abs(k_l - k_s)
        why = sp.validate_credit(credit, width, c["min_entry_credit_usd"],
                                 c["min_credit_to_max_loss"])
        if why:
            return self._skip(why)
        nav = float(self.portfolio.total_portfolio_value)
        sized = sp.size_spreads(nav, c["risk_fraction_nav"], width, credit, self.mult)
        qty = int(c["fixed_quantity_override"] or sized)
        if qty < 1:
            return self._skip("SIZE_ZERO")
        try:
            limit = sp.combo_limit_price_for_credit(credit)
        except ValueError:
            return self._skip("CREDIT_BELOW_TICK")

        pos = ex.Position(str(s["date"]))
        pos.data.update({
            "short": cs.symbol, "long": cl.symbol, "k_s": k_s, "k_l": k_l, "right": right,
            "qty": qty, "width": width, "quote_credit": credit, "limit": limit,
            "decision_time": self.time, "decision_utc": self.utc_time, "nav0": nav,
            "entry_book": ex.FillBook({str(cs.symbol): -qty, str(cl.symbol): qty}),
            "max_debit": None,
        })
        pos.transition("approved")
        pos.transition("submitted")
        s["position"] = pos  # set before submit: order events may arrive synchronously
        self.risk.record_entry()
        self._log("ENTRY_SUBMIT", d=str(s["date"]), t=self.time.strftime("%H:%M"),
                  spot=spot, right=right, ks=k_s, kl=k_l, sb=qs["bid"], sa=qs["ask"],
                  lb=ql["bid"], la=ql["ask"], credit=credit, limit=limit, qty=qty,
                  sized=sized, toy=sc.is_toy(c))
        legs = [Leg.create(cs.symbol, -1), Leg.create(cl.symbol, 1)]
        pos.data["entry_tickets"] = list(self.combo_limit_order(
            legs, qty, limit, tag="ENTRY|" + str(s["date"])))

    # ================================================================ manage
    def _manage(self, slice, pos):
        c = self.cfg
        if pos.state in ("submitted", "accepted", "partially_filled"):
            waited = (self.time - pos.data["decision_time"]).total_seconds() / 60.0
            if waited >= c["limit_timeout_bars"] and not pos.data.get("cancel_sent"):
                pos.data["cancel_sent"] = True
                for t in pos.data.get("entry_tickets", []):
                    t.cancel("ENTRY_TIMEOUT")
            return
        if pos.state != "filled":
            return
        qs, ql = self._quote(slice, pos.data["short"]), self._quote(slice, pos.data["long"])
        debit = high = None
        max_age = c["max_quote_age_minutes"]
        if sp.validate_leg_quote(qs, max_age) is None and sp.validate_leg_quote(ql, max_age) is None:
            debit = sp.exit_debit(qs["bid"], qs["ask"], ql["bid"], ql["ask"], self.scen, self.slip)
            high = sp.exit_debit(0, qs["ask_high"], ql["bid_low"], 0, "quoted_side", self.slip)
            prev = pos.data["max_debit"]
            pos.data["max_debit"] = high if prev is None else max(prev, high)
        else:
            self.counts.add("EXIT_MARK_UNAVAILABLE_MIN")
        action, note = ex.evaluate_exit(pos.data["credit"], self.time.time(), self.time_exit_t,
                                        self.session["hard_exit_t"], c["profit_target_capture"],
                                        c["stop_debit_multiple"], debit, high)
        if action not in ex.EXIT_ACTIONS:
            return
        if debit is None and action != ex.HARD_EXIT:
            self.counts.add("EXIT_WAIT_NO_QUOTE")
            return
        if debit is None:
            self._flag("EXIT_WITHOUT_VALID_QUOTE")
        self._submit_exit(pos, action, note, debit)

    def _submit_exit(self, pos, action, note, mark):
        qty = pos.data["qty"]
        short, long_ = pos.data["short"], pos.data["long"]
        pos.transition("exit_requested", action)
        pos.data.update({"exit_reason": action, "exit_note": note, "exit_mark": mark,
                         "exit_book": ex.FillBook({str(short): qty, str(long_): -qty})})
        self._log("EXIT_SUBMIT", d=str(self.session["date"]), t=self.time.strftime("%H:%M"),
                  why=action, note=note, mark=mark)
        legs = [Leg.create(short, 1), Leg.create(long_, -1)]
        self.combo_market_order(legs, qty, tag="EXIT|" + action)

    def _safety_net(self):
        s = self.session
        if s is None:
            return
        pos = s["position"]
        if pos is not None and pos.state == "filled":
            self._flag("SAFETY_NET_EXIT")
            self._submit_exit(pos, ex.HARD_EXIT, "SAFETY_NET", None)
        idle = pos is None or pos.is_terminal
        for sym in self._invested():
            if sym.security_type == SecurityType.OPTION and idle:
                self._flag("STRAY_OPTION_LIQUIDATED", sym=str(sym))
                self.liquidate(sym)
        if self.portfolio[self.und].invested:
            self._flag("UNEXPECTED_STOCK_POSITION")
            self.liquidate(self.und)

    def _invested(self):
        try:
            return [k for k, h in self.portfolio.items() if h.invested]
        except Exception:
            return [kvp.key for kvp in self.portfolio if kvp.value.invested]

    # ================================================================ orders
    def on_order_event(self, oe):
        if self.session is None:
            return
        pos = self.session["position"]
        order = self.transactions.get_order_by_id(oe.order_id)
        tag = (order.tag or "") if order is not None else ""
        phase = tag.split("|")[0]
        if pos is None or phase not in ("ENTRY", "EXIT"):
            if oe.status == OrderStatus.FILLED:
                self._flag("UNTRACKED_FILL", tag=tag, sym=str(oe.symbol))
            return
        if phase == "ENTRY" and tag != "ENTRY|" + pos.key:
            self._flag("ENTRY_EVENT_WRONG_SESSION", tag=tag)
            return
        if oe.status in (OrderStatus.FILLED, OrderStatus.PARTIALLY_FILLED):
            self._on_fill(pos, phase, oe)
        elif oe.status in (OrderStatus.CANCELED, OrderStatus.INVALID):
            self._on_dead(pos, phase, oe)

    def _on_fill(self, pos, phase, oe):
        book = pos.data["entry_book" if phase == "ENTRY" else "exit_book"]
        qty, px = float(oe.fill_quantity), float(oe.fill_price)
        fee = float(oe.order_fee.value.amount)
        try:
            book.add(str(oe.symbol), qty, px, fee)
        except (KeyError, ValueError) as err:
            self._flag("FILL_BOOK_ERROR", err=str(err)[:60])
            return
        sec = self.securities[oe.symbol]
        bid, ask = float(sec.bid_price), float(sec.ask_price)
        cls = sp.classify_fill(qty, px, bid, ask)
        self.counts.add(phase + "_" + cls)
        leg = "S" if oe.symbol == pos.data["short"] else "L"
        self._log("FILL", ph=phase, leg=leg, q=qty, px=px, bid=bid, ask=ask, fee=fee,
                  cls=cls, t=self.time.strftime("%H:%M:%S"))
        if phase == "ENTRY" and not sr.fill_time_is_causal(
                oe.utc_time, pos.data["decision_utc"], self.cfg["execution_delay_bars"]):
            self._flag("ENTRY_FILL_BEFORE_PERMITTED_TIME", t=self.time.strftime("%H:%M:%S"))
        n = pos.data["qty"]
        if not book.is_complete():
            if phase == "ENTRY" and pos.state == "submitted":
                pos.transition("partially_filled")
            elif phase == "EXIT" and pos.state == "exit_requested":
                pos.transition("exit_partially_filled")
            return
        net = sp.net_premium_per_share(book.all_fills(), n)
        if phase == "ENTRY":
            pos.data["credit"] = -net
            pos.data["entry_fees"] = book.fees
            pos.transition("filled")
            if -net < pos.data["quote_credit"] - 1e-6:
                self._flag("ENTRY_CREDIT_BELOW_QUOTED_SIDE", got=-net, q=pos.data["quote_credit"])
            self._log("ENTRY_FILLED", credit=-net, quote_credit=pos.data["quote_credit"],
                      limit=pos.data["limit"], fees=book.fees,
                      lag_min=(self.time - pos.data["decision_time"]).total_seconds() / 60.0)
            return
        fees = pos.data["entry_fees"] + book.fees
        pnl = sp.realized_pnl(pos.data["credit"], net, self.mult, n, fees)
        pos.transition("exit_filled")
        pos.transition("closed")
        self.risk.record_pnl(pnl)
        self.pnls.append(pnl)
        self.session["outcome"] = "%s:%.2f" % (pos.data["exit_reason"], pnl)
        self._log("EXIT_FILLED", why=pos.data["exit_reason"], debit=net,
                  mark=pos.data["exit_mark"], max_debit=pos.data["max_debit"], fees=fees, pnl=pnl)
        nav_diff = float(self.portfolio.total_portfolio_value) - pos.data["nav0"]
        self._log("RECON", pnl_model=pnl, nav_diff=nav_diff, diff=nav_diff - pnl)
        if abs(nav_diff - pnl) > 0.02:
            self._flag("RECON_MISMATCH", diff=nav_diff - pnl)

    def _on_dead(self, pos, phase, oe):
        book = pos.data["entry_book" if phase == "ENTRY" else "exit_book"]
        status = str(oe.status)
        if phase == "ENTRY":
            if book.any_filled() and not book.is_complete():
                self._flag("ENTRY_LEG_RISK", st=status)
                for sym in (pos.data["short"], pos.data["long"]):
                    if self.portfolio[sym].invested:
                        self.liquidate(sym)
            if pos.state in ("submitted", "accepted", "partially_filled"):
                pos.transition("cancelled", status)
                self._skip("ENTRY_NOT_FILLED_" + status.upper())
        else:
            self._flag("EXIT_ORDER_DEAD", st=status)
            if pos.state == "exit_requested":
                pos.transition("filled", "exit_dead_retry")

    # ================================================================ end
    def on_end_of_algorithm(self):
        if self.session is not None:
            self._end_session()
        residual = self._invested()
        if residual:
            self._flag("RESIDUAL_INVENTORY", n=len(residual),
                       syms=";".join(str(x) for x in residual)[:120])
        total = sum(self.pnls)
        self._log("SUMMARY", cfg=self.cfg_hash, profile=self.cfg["profile"],
                  sessions=self.counts.get("SESSIONS"), trades=len(self.pnls), net=total,
                  flat=not residual, fill=self.scen)
        self._log("SUMMARY_SKIPS", s=self.skips.compact() or "NONE")
        self._log("SUMMARY_FLAGS", f=self.flags.compact() or "NONE")
        self._log("SUMMARY_COUNTS", c=self.counts.compact())
        self._log("SUMMARY_LOG", used=self.budget.used, dropped=self.budget.dropped)
        for k, v in (("cfg", self.cfg_hash), ("trades", len(self.pnls)),
                     ("flags", self.flags.total()), ("flat", not residual)):
            try:
                self.set_runtime_statistic(k, str(v))
            except Exception:
                pass
