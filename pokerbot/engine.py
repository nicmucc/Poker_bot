"""Reference poker engine (no-limit / pot-limit / limit; 2-10 players; side pots).

This is OUR simulator for local testing. On event day the official engine is
the source of truth: if they disagree, make ours match theirs (and add a test).

Bot failure policy (mirrors most competitions): an exception, timeout or
illegal action is converted to check (if free) else fold, and counted in
``Engine.errors``.
"""
from __future__ import annotations

import copy
import random
import time
from typing import Dict, List, Optional, Sequence

from .config import GameConfig
from .evaluator import evaluate, evaluate_omaha
from .interface import (CALL, CHECK, FOLD, RAISE, Action, ActionRecord, Bot,
                        HandSummary, Observation)


class Engine:
    def __init__(self, config: GameConfig, action_timeout: Optional[float] = None,
                 raise_errors: bool = False):
        self.cfg = config
        self.action_timeout = action_timeout
        self.raise_errors = raise_errors          # tests: surface bot exceptions
        self.errors: Dict[str, int] = {}
        self.timeouts: Dict[str, int] = {}
        self.think_time: Dict[str, float] = {}
        self.max_think: Dict[str, float] = {}
        self.decisions: Dict[str, int] = {}
        self.hands_left: Optional[int] = None

    # ------------------------------------------------------------------ hand
    def play_hand(self, bots: Sequence[Bot], ids: Sequence[str], stacks: Sequence[int],
                  button: int, deck_rng: random.Random, hand_id: int = 0,
                  clocks: Optional[List[float]] = None) -> HandSummary:
        cfg = self.cfg
        n = len(bots)
        assert n >= 2 and len(stacks) == n
        self._bots, self._ids, self._clocks = bots, list(ids), clocks
        self.n = n
        self.hand_id = hand_id
        self.button = button
        self.start_stacks = list(stacks)
        self.stacks = list(stacks)
        self.bets = [0] * n
        self.contrib = [0] * n
        self.folded = [False] * n
        self.all_in = [s == 0 for s in stacks]
        self.history: List[ActionRecord] = []
        self.street = 0
        self.raises_this_street = 0

        deck = cfg.deck()
        deck_rng.shuffle(deck)
        self.holes = [deck[i * cfg.hole_cards:(i + 1) * cfg.hole_cards] for i in range(n)]
        self._deck_rest = deck[n * cfg.hole_cards:]
        self.board: List[int] = []

        # antes + blinds
        if cfg.ante:
            for i in range(n):
                self._post(i, cfg.ante, "post_ante", is_bet=False)
        if n == 2:
            sb, bb = button, (button + 1) % n
        else:
            sb, bb = (button + 1) % n, (button + 2) % n
        self._post(sb, cfg.small_blind, "post_sb")
        self._post(bb, cfg.big_blind, "post_bb")
        self.current_bet = max(self.bets)
        self.last_raise = cfg.big_blind
        if cfg.bet_limit == "limit":
            self.raises_this_street = 1  # the big blind counts as the first bet

        for street in range(cfg.n_streets):
            self.street = street
            if street > 0:
                self._new_street()
            k = cfg.board_cards[street]
            self.board += self._deck_rest[:k]
            self._deck_rest = self._deck_rest[k:]
            if self._live_count() == 1:
                break
            if street == 0:
                first = (bb + 1) % n if n > 2 else button
            else:
                first = (button + 1) % n
            self._betting_round(first)
            if self._live_count() == 1:
                break
        return self._finish()

    # -------------------------------------------------------------- helpers
    def _post(self, i: int, amt: int, kind: str, is_bet: bool = True) -> None:
        amt = min(amt, self.stacks[i])
        pot_before = sum(self.contrib)
        self.stacks[i] -= amt
        self.contrib[i] += amt
        if is_bet:
            self.bets[i] += amt
        if self.stacks[i] == 0:
            self.all_in[i] = True
        self.history.append(ActionRecord(0, i, kind, amt, self.bets[i], pot_before))

    def _new_street(self) -> None:
        self.bets = [0] * self.n
        self.current_bet = 0
        self.last_raise = self.cfg.big_blind
        self.raises_this_street = 0

    def _live_count(self) -> int:
        return sum(1 for f in self.folded if not f)

    def _can_act(self, i: int) -> bool:
        return not self.folded[i] and not self.all_in[i]

    def legal(self, i: int) -> dict:
        cfg = self.cfg
        to_call = max(0, self.current_bet - self.bets[i])
        stack = self.stacks[i]
        can_check = to_call == 0
        can_call = to_call > 0 and stack > 0
        cap = cfg.max_raises_per_street
        if cap is None and cfg.bet_limit == "limit":
            cap = 4
        others_can_respond = any(self._can_act(j) for j in range(self.n) if j != i)
        can_raise = stack > to_call and others_can_respond and (cap is None or self.raises_this_street < cap)
        max_to = self.bets[i] + stack
        if cfg.bet_limit == "limit":
            unit = cfg.big_blind if self.street < max(2, cfg.n_streets // 2) else 2 * cfg.big_blind
            min_to = max_to_l = self.current_bet + unit
            min_to = min(min_to, max_to)
            max_to = min(max_to_l, max_to)
        else:
            min_to = self.current_bet + max(self.last_raise, cfg.big_blind)
            if cfg.bet_limit == "potlimit":
                pot_after_call = sum(self.contrib) + to_call
                max_to = min(max_to, self.current_bet + pot_after_call)
            min_to = min(min_to, max_to)   # short all-in raise allowed
        return dict(to_call=to_call, can_check=can_check, can_call=can_call, can_raise=can_raise,
                    min_to=min_to, max_to=max_to)

    def observation(self, i: int) -> Observation:
        lg = self.legal(i)
        return Observation(
            hand_id=self.hand_id, seat=i, n_players=self.n, button=self.button, street=self.street,
            hole=list(self.holes[i]), board=list(self.board), stacks=list(self.stacks),
            bets=list(self.bets), contributed=list(self.contrib), pot=sum(self.contrib),
            folded=list(self.folded), all_in=list(self.all_in), to_call=lg["to_call"],
            min_raise_to=lg["min_to"], max_raise_to=lg["max_to"], can_check=lg["can_check"],
            can_call=lg["can_call"], can_raise=lg["can_raise"], history=list(self.history),
            player_ids=list(self._ids), config=self.cfg,
            time_left=(self._clocks[i] if self._clocks else None),
            hands_left=self.hands_left,
        )

    def _query(self, i: int) -> Action:
        bot, bid = self._bots[i], self._ids[i]
        obs = self.observation(i)
        if self._clocks is not None and self._clocks[i] <= 0:
            # out of time bank: auto check/fold for the rest of the match
            self.timeouts[bid] = self.timeouts.get(bid, 0) + 1
            return Action.check() if obs.can_check else Action.fold()
        t0 = time.perf_counter()
        try:
            a = bot.act(obs)
        except Exception:
            if self.raise_errors:
                raise
            self.errors[bid] = self.errors.get(bid, 0) + 1
            a = Action.check() if obs.can_check else Action.fold()
        dt = time.perf_counter() - t0
        self.think_time[bid] = self.think_time.get(bid, 0.0) + dt
        self.max_think[bid] = max(self.max_think.get(bid, 0.0), dt)
        self.decisions[bid] = self.decisions.get(bid, 0) + 1
        if self._clocks is not None:
            self._clocks[i] -= dt
        if self.action_timeout is not None and dt > self.action_timeout:
            self.timeouts[bid] = self.timeouts.get(bid, 0) + 1
            a = Action.check() if obs.can_check else Action.fold()
        return self._sanitize(a, obs, bid)

    def _sanitize(self, a, obs: Observation, bid: str) -> Action:
        if not isinstance(a, Action) and hasattr(a, "kind"):
            # duck-typed action (e.g. a frozen champion's own Action class)
            try:
                a = Action(str(a.kind), int(getattr(a, "amount", 0)))
            except (TypeError, ValueError):
                pass
        ok = isinstance(a, Action)
        if ok:
            if a.kind == FOLD:
                return Action.check() if obs.can_check else a   # never fold for free
            if a.kind == CHECK and obs.can_check:
                return a
            if a.kind == CALL and obs.can_call:
                return a
            if a.kind == CALL and obs.can_check:
                return Action.check()
            if a.kind == RAISE and obs.can_raise and isinstance(a.amount, int):
                if obs.min_raise_to <= a.amount <= obs.max_raise_to:
                    return a
        if self.raise_errors:
            raise ValueError(f"illegal action {a!r} from {bid} in {obs.legal_kinds()} "
                             f"[{obs.min_raise_to},{obs.max_raise_to}]")
        self.errors[bid] = self.errors.get(bid, 0) + 1
        return Action.check() if obs.can_check else Action.fold()

    def _apply(self, i: int, a: Action) -> None:
        pot_before = sum(self.contrib)
        if a.kind == FOLD:
            self.folded[i] = True
            self.history.append(ActionRecord(self.street, i, FOLD, 0, self.bets[i], pot_before))
            return
        if a.kind == CHECK:
            self.history.append(ActionRecord(self.street, i, CHECK, 0, self.bets[i], pot_before))
            return
        if a.kind == CALL:
            amt = min(self.current_bet - self.bets[i], self.stacks[i])
        else:  # RAISE to a.amount
            amt = a.amount - self.bets[i]
            inc = a.amount - self.current_bet
            if inc >= self.last_raise:
                self.last_raise = inc
            self.current_bet = a.amount
            self.raises_this_street += 1
        self.stacks[i] -= amt
        self.bets[i] += amt
        self.contrib[i] += amt
        if self.stacks[i] == 0:
            self.all_in[i] = True
        self.history.append(ActionRecord(self.street, i, a.kind, amt, self.bets[i], pot_before))

    def _betting_round(self, first: int) -> None:
        n = self.n
        acted = set()
        if sum(1 for j in range(n) if self._can_act(j)) <= 1 and \
                all(self.bets[j] >= self.current_bet for j in range(n) if self._can_act(j)):
            return
        p = first
        guard = 0
        while True:
            guard += 1
            if guard > 10000:
                raise RuntimeError("betting round did not terminate")
            if self._live_count() == 1:
                return
            can = [j for j in range(n) if self._can_act(j)]
            if not can:
                return
            if all(j in acted and self.bets[j] == self.current_bet for j in can):
                return
            if len(can) == 1:
                # lone player with chips: only acts if facing a bigger (all-in) bet
                j = can[0]
                max_other = max(self.bets[k] for k in range(n) if k != j and not self.folded[k])
                if self.bets[j] >= max_other:
                    return
            if not self._can_act(p) or (p in acted and self.bets[p] == self.current_bet):
                p = (p + 1) % n
                continue
            a = self._query(p)
            self._apply(p, a)
            if a.kind == RAISE:
                acted = {p}
            else:
                acted.add(p)
            p = (p + 1) % n

    def _finish(self) -> HandSummary:
        n = self.n
        cfg = self.cfg
        live = [i for i in range(n) if not self.folded[i]]
        shown: Dict[int, List[int]] = {}
        winnings = [0] * n
        if len(live) == 1:
            winnings[live[0]] = sum(self.contrib)
        else:
            # complete the board if everyone is all-in before the river
            need = cfg.board_size - len(self.board)
            if need > 0:
                self.board += self._deck_rest[:need]
                self._deck_rest = self._deck_rest[need:]
            if cfg.omaha:
                vals = {i: evaluate_omaha(self.holes[i], self.board) for i in live}
            else:
                vals = {i: evaluate(self.holes[i] + self.board) for i in live}
            for i in live:
                shown[i] = list(self.holes[i])
            levels = sorted(set(c for c in self.contrib if c > 0))
            prev = 0
            for L in levels:
                slice_ = sum(min(c, L) - min(c, prev) for c in self.contrib)
                elig = [i for i in live if self.contrib[i] >= L]
                if not elig:
                    elig = live
                best = max(vals[i] for i in elig)
                winners = [i for i in elig if vals[i] == best]
                share, rem = divmod(slice_, len(winners))
                for w in winners:
                    winnings[w] += share
                # odd chips: first winner clockwise from the button
                order = sorted(winners, key=lambda s: (s - self.button - 1) % n)
                for k in range(rem):
                    winnings[order[k % len(order)]] += 1
                prev = L
        end = [self.stacks[i] + winnings[i] for i in range(n)]
        payoffs = [end[i] - self.start_stacks[i] for i in range(n)]
        assert sum(payoffs) == 0, (payoffs, self.contrib, winnings)
        summary = HandSummary(hand_id=self.hand_id, player_ids=list(self._ids), button=self.button,
                              board=list(self.board), shown=shown, history=list(self.history),
                              payoffs=payoffs, stacks_end=end, config=cfg,
                              stacks_start=list(self.start_stacks))
        for i, b in enumerate(self._bots):
            s = copy.copy(summary)
            s.my_seat = i
            s.my_hole = list(self.holes[i])
            try:
                b.hand_over(s)
            except Exception:
                if self.raise_errors:
                    raise
                bid = self._ids[i]
                self.errors[bid] = self.errors.get(bid, 0) + 1
        return summary
