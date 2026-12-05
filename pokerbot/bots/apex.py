"""Apex: the champion bot. Exploitative EV-maximiser on top of a solid baseline.

Decision pipeline (every action):
  1. Track each opponent's RANGE through the hand (preflop: top-X% from their
     VPIP/PFR/3bet/shove stats; postflop: narrow by action using made-hand
     percentiles; see pokerbot/opponent.py).
  2. Equity vs those ranges by Monte Carlo (exact on the river), time-boxed.
  3. Enumerate candidate actions (fold/check/call/raise at several sizes) and
     estimate the EV of each with a one-street model:
         EV(bet X) = f(X)*pot + (1-f(X)) * (eq_called * R * final_pot - invest)
     where f(X) is the modelled fold probability (Bayesian, per opponent, per
     size bucket) and eq_called is equity vs the range that continues.
  4. Pick the max-EV action; apply variance/commitment guards; legalize.

Preflop (standard hold'em) uses position-aware opening ranges, exploit-adjusted
by opponents' fold/looseness stats, HU push/fold Nash when short, and equity
vs modelled range for every big (all-in-ish) decision.

Every number that matters is a parameter in DEFAULTS so the harness can sweep
it: e.g. ``python -m harness.gauntlet --hero "apex:call_margin=0.04"``.
"""
from __future__ import annotations

import sys
from typing import Dict, List, Optional, Tuple

from .. import preflop
from ..equity import equity
from ..interface import CALL, CHECK, FOLD, RAISE, Action, Bot, HandSummary, MatchInfo, Observation
from ..opponent import OpponentModel, cap_top, cum_board, narrow, replay
from ..ranges import Range
from ..safety import DEBUG, TimeBudget, legalize, safe_act
from .common import check_fold, clamp, open_size_to, size_to

DEFAULTS: Dict[str, float] = dict(
    think=0.04,            # default seconds per decision (no game clock)
    hard_cap=0.25,         # never think longer than this per action
    realize_ip=0.97,       # equity realisation factors (non-final streets)
    realize_oop=0.86,
    realize_multi=0.9,     # extra factor per additional live opponent
    call_margin=0.015,     # extra equity (as pot fraction) required to call
    pre_call_margin=0.02,  # same, preflop all-in-ish calls
    raise_fold_scale=0.7,  # opponents fold less to raises than to bets
    bluff_scale=1.0,       # multiplies modelled fold probability (lower = fewer bluffs)
    open_scale=1.0,        # widens/narrows opening ranges
    defend_scale=1.0,      # widens/narrows preflop defending
    three_bet_scale=1.0,
    pushfold_bb=12.0,      # HU effective stack (bb) at/below which push/fold charts drive preflop
    commit_eq=0.60,        # min eq-when-called to put >55% of stack in when SPR is high
    overbet=1.6,
)


class Apex(Bot):
    name = "apex"

    def __init__(self, seed: Optional[int] = None, **params):
        super().__init__(seed)
        self.p = dict(DEFAULTS)
        for k, v in params.items():
            if k not in self.p:
                raise KeyError(f"unknown Apex param {k!r}")
            self.p[k] = float(v)
        self.models: Dict[str, OpponentModel] = {}
        self.budget = TimeBudget(default=self.p["think"], hard_cap=self.p["hard_cap"])
        self._hkey = None
        self._ranges: Dict[int, Range] = {}
        self._done = 0
        self.last: dict = {}

    # ------------------------------------------------------------- lifecycle
    def new_match(self, info: MatchInfo) -> None:
        self._hkey = None

    def hand_over(self, s: HandSummary) -> None:
        for seat, pid in enumerate(s.player_ids):
            if seat != s.my_seat:
                self._model(pid).observe(s, seat)
        self._hkey = None

    def act(self, obs: Observation) -> Action:
        return safe_act(self._decide, obs, self._fallback)

    # ------------------------------------------------------------- helpers
    def _model(self, pid: str) -> OpponentModel:
        m = self.models.get(pid)
        if m is None:
            m = self.models[pid] = OpponentModel(pid)
        return m

    def _fallback(self, obs: Observation) -> Action:
        if len(obs.hole) == 2 and preflop.strength(obs.hole[0], obs.hole[1]) > 0.85:
            return Action.call() if obs.can_call else Action.check()
        return check_fold(obs)

    def _is_holdem(self, obs: Observation) -> bool:
        c = obs.config
        return len(obs.hole) == 2 and not c.omaha and c.board_cards[0] == 0 and c.min_rank == 0

    def _in_position(self, obs: Observation) -> bool:
        n = obs.n_players
        order = [(obs.button + 1 + i) % n for i in range(n)]
        live = [s for s in order if not obs.folded[s] and not obs.all_in[s]]
        return bool(live) and live[-1] == obs.seat

    # ------------------------------------------------------------- ranges
    def _opp_ranges(self, obs: Observation) -> List[Range]:
        key = (obs.hand_id, obs.seat, tuple(obs.hole))
        if self._hkey != key:
            self._hkey, self._ranges, self._done = key, {}, 0
        cfg = obs.config
        stacks_start = [obs.stacks[i] + obs.contributed[i] for i in range(obs.n_players)]
        dead = obs.hole
        # replay yields only non-post records; track progress by position in that stream
        stream = list(replay(obs.history, cfg, stacks_start))
        for rec, ctx in stream[self._done:]:
            if rec.seat == obs.seat or rec.kind == FOLD:
                continue
            m = self._model(obs.player_ids[rec.seat])
            r = self._ranges.get(rec.seat) or Range.full()
            if ctx.street == 0:
                r = self._preflop_narrow(r, rec, ctx, m)
            else:
                board = obs.board[:cum_board(cfg, ctx.street)]
                if rec.kind == RAISE:
                    keep = m.raise_vs_bet.mean if ctx.facing else m.bet_when_checked.mean
                    if ctx.allin:
                        keep *= 0.75
                    floor = max(0.04, min(0.4, m.bluff_shown.mean * 0.45))
                    r = narrow(r, board, dead, keep_top=max(0.06, keep), floor=floor)
                elif rec.kind == CALL:
                    keep = 1.0 - m.fold_vs_bet.mean
                    r = narrow(r, board, dead, keep_top=max(0.1, keep), floor=0.25, temp=0.12)
                    r = cap_top(r, board, dead, strength=0.45)
                elif rec.kind == CHECK:
                    r = cap_top(r, board, dead, strength=min(0.7, 0.35 + m.bet_when_checked.mean * 0.5))
            self._ranges[rec.seat] = r
        self._done = len(stream)
        return [self._ranges.get(s) or Range.full() for s in obs.active_opponents]

    @staticmethod
    def _apply_top(r: Range, pct: float, floor: float = 0.02) -> Range:
        top = Range.top_percent(pct).w
        return Range({c: w * (floor + (1 - floor) * top.get(c, 0.0)) for c, w in r.w.items()})

    def _preflop_narrow(self, r: Range, rec, ctx, m: OpponentModel) -> Range:
        if rec.kind == RAISE:
            if ctx.allin:
                pct = max(0.03, m.shove_pre.mean * 1.1) if ctx.raises_before == 0 else \
                    max(0.03, m.shove_pre.mean * 0.8)
            elif ctx.raises_before == 0:
                pct = max(0.04, m.pfr.mean)
            else:
                pct = max(0.025, m.threebet.mean * (0.6 ** (ctx.raises_before - 1)))
            return self._apply_top(r, min(1.0, pct))
        if rec.kind == CALL:
            out = self._apply_top(r, min(1.0, max(0.08, m.vpip.mean)), floor=0.03)
            # strongest hands usually raise instead of calling
            top = Range.top_percent(max(0.02, m.pfr.mean * 0.5)).w
            return Range({c: w * (1 - 0.5 * top.get(c, 0.0)) for c, w in out.w.items()})
        if rec.kind == CHECK:
            top = Range.top_percent(max(0.02, m.pfr.mean * 0.8)).w
            return Range({c: w * (1 - 0.65 * top.get(c, 0.0)) for c, w in r.w.items()})
        return r

    def _equity(self, obs: Observation, ranges: Optional[List[Range]], tl: float) -> float:
        cfg = obs.config
        if ranges is not None:
            return equity(obs.hole, obs.board, opp_ranges=ranges, iters=25000, time_limit=tl,
                          rng=self.rng, board_size=cfg.board_size)
        # Non-hold'em variants: no 2-card ranges; approximate stronger ranges with
        # extra "virtual opponents" per aggressive action this hand.
        aggr = sum(1 for a in obs.history if a.kind == RAISE and a.seat != obs.seat)
        n_virtual = min(8, len(obs.active_opponents) + aggr // 2)
        return equity(obs.hole, obs.board, n_opp=max(1, n_virtual), iters=25000, time_limit=tl,
                      rng=self.rng, board_size=cfg.board_size, omaha=cfg.omaha,
                      opp_hole_n=cfg.hole_cards)

    # ------------------------------------------------------------- decide
    def _decide(self, obs: Observation) -> Action:
        self._tl = self.budget.for_decision(obs)
        self.last = {"street": obs.street}
        if obs.street == 0 and self._is_holdem(obs):
            a = self._preflop(obs)
            if a is not None:
                return a
        return self._postflop(obs)

    # ------------------------------------------------------------- preflop
    def _preflop(self, obs: Observation) -> Optional[Action]:
        p = self.p
        c1, c2 = obs.hole
        s = preflop.strength(c1, c2)
        bb = obs.big_blind
        me = obs.seat
        n = obs.n_players
        opps = obs.active_opponents
        stack_total = obs.my_stack + obs.bets[me]
        eff_bb = obs.effective_stack() / bb
        acts = obs.street_actions(0)
        raises = [a for a in acts if a.kind == RAISE]
        to_call = obs.to_call
        facing_allin = to_call > 0 and any(obs.all_in[i] and obs.bets[i] > obs.bets[me] for i in opps)
        self.last.update(s=round(s, 3), eff_bb=round(eff_bb, 1), raises=len(raises))

        # (1) big decisions: decide by equity vs the modelled range
        if to_call > 0 and (facing_allin or to_call >= 0.4 * stack_total or not obs.can_raise):
            ranges = self._opp_ranges(obs)
            eq = self._equity(obs, ranges, self._tl)
            need = obs.pot_odds() + p["pre_call_margin"]
            self.last.update(eq=round(eq, 3), need=round(need, 3), path="pre_bigcall")
            if eq > need:
                if obs.can_raise and eq > 0.62 and len(opps) == 1:
                    return Action.raise_to(obs.max_raise_to)
                return Action.call()
            return Action.fold()

        live_two = len(opps) == 1
        # (2) heads-up short stack: push/fold Nash (+ exploit tweak)
        if live_two and eff_bb <= p["pushfold_bb"] and not raises:
            opp = self._model(obs.player_ids[opps[0]])
            if to_call > 0:  # we are SB/button, unopened
                f = preflop.pushfold(c1, c2, eff_bb, "push")
                if f is not None:
                    widen = opp.fold_vs_raise_pre.mean > 0.65 and opp.fold_vs_raise_pre.n >= 8
                    if f >= 0.5 or (widen and s > 0.25):
                        self.last["path"] = "pushfold"
                        return Action.raise_to(obs.max_raise_to)
                    return Action.fold()
            else:  # BB after a limp
                f = preflop.pushfold(c1, c2, eff_bb, "push")
                if f is not None and f >= 0.5 and s > 0.55:
                    return Action.raise_to(obs.max_raise_to)
                return Action.check()

        # (3) standard play
        order = [(obs.button + 3 + i) % n for i in range(n)] if n > 2 else [obs.button, (obs.button + 1) % n]
        voluntarily_acted = {a.seat for a in acts}
        my_idx = order.index(me)
        behind = [x for x in order[my_idx + 1:] if not obs.folded[x] and x not in voluntarily_acted]
        ip_post = self._in_position(obs) or (n == 2 and me == obs.button)

        if not raises:
            limpers = [a.seat for a in acts if a.kind == CALL]
            if obs.can_check:  # big blind, limped pot
                thr = 0.30 if limpers else 0.0
                if s >= 1 - thr * p["open_scale"] and obs.can_raise:
                    return Action.raise_to(open_size_to(obs, 3.5 + len(limpers)))
                return Action.check()
            if n == 2:
                open_pct = 0.80
            else:
                open_pct = {1: 0.50, 2: 0.45, 3: 0.30, 4: 0.22, 5: 0.17}.get(len(behind), 0.13)
            if behind:
                fvr = sum(self._model(obs.player_ids[x]).fold_vs_raise_pre.mean for x in behind) / len(behind)
                open_pct *= 0.75 + 0.6 * fvr     # folders behind -> steal more
            if limpers:
                open_pct *= 0.7
            open_pct = min(0.95, open_pct * p["open_scale"])
            self.last.update(path="open", open_pct=round(open_pct, 3))
            if s >= 1 - open_pct:
                mult = (2.5 if n == 2 else 3.0) + len(limpers)
                return Action.raise_to(open_size_to(obs, mult))
            return Action.fold()

        # facing raise(s)
        raiser = raises[-1].seat
        rm = self._model(obs.player_ids[raiser])
        ranges = self._opp_ranges(obs)
        eq = self._equity(obs, ranges, self._tl)
        R = 0.95 if ip_post else 0.80
        if len(opps) > 1:
            R *= p["realize_multi"] ** (len(opps) - 1)
        po = obs.pot_odds()
        if len(raises) == 1:
            raiser_pct = max(0.04, min(0.95, rm.pfr.mean))
            tb_pct = min(0.22, max(0.03, 0.25 * raiser_pct + 0.02)) * p["three_bet_scale"]
            self.last.update(eq=round(eq, 3), R=R, po=round(po, 3), tb_pct=round(tb_pct, 3), path="vs_raise")
            if s >= 1 - tb_pct and obs.can_raise:
                mult = 3.0 if ip_post else 3.6
                to = obs.bets[raiser] * mult + obs.big_blind * (len(opps) - 1) * 2
                if to >= 0.4 * stack_total:
                    to = obs.max_raise_to
                return Action.raise_to(clamp(to, obs.min_raise_to, obs.max_raise_to))
            if eq * R * p["defend_scale"] > po + p["pre_call_margin"] and to_call <= 0.25 * stack_total:
                return Action.call()
            return Action.fold()
        # 3-bet or more
        rng_pct = max(0.025, rm.threebet.mean * (0.6 ** (len(raises) - 2)))
        jam_pct = min(0.15, max(0.025, rng_pct * 0.55))
        self.last.update(eq=round(eq, 3), po=round(po, 3), jam_pct=round(jam_pct, 3), path="vs_3bet")
        if s >= 1 - jam_pct and obs.can_raise:
            if stack_total / bb > 60:
                return Action.raise_to(clamp(obs.bets[raiser] * 2.3, obs.min_raise_to, obs.max_raise_to))
            return Action.raise_to(obs.max_raise_to)
        if eq * R > po + 0.03 and to_call <= 0.3 * stack_total:
            return Action.call()
        return Action.fold()

    # ------------------------------------------------------------- postflop
    def _postflop(self, obs: Observation) -> Action:
        p = self.p
        cfg = obs.config
        me = obs.seat
        opps = obs.active_opponents
        holdem = self._is_holdem(obs)
        ranges = self._opp_ranges(obs) if holdem else None
        eq = self._equity(obs, ranges, self._tl * 0.5)
        pot, to_call, stack, my_bet = obs.pot, obs.to_call, obs.my_stack, obs.bets[me]
        models = [self._model(obs.player_ids[s]) for s in opps]
        last_street = obs.street == cfg.n_streets - 1
        ip = self._in_position(obs)
        R = 1.0 if last_street else (p["realize_ip"] if ip else p["realize_oop"])
        if len(opps) > 1:
            R *= p["realize_multi"] ** (len(opps) - 1)
        others_can_act = any(not obs.all_in[s] for s in opps)
        if not others_can_act:
            R = 1.0
        eff = obs.effective_stack()
        preflop_street = obs.street == 0

        eqc_cache: Dict[int, float] = {}

        def eq_called(f_list: List[float]) -> float:
            """Equity vs the part of each range that continues (keep_top = 1 - f_i)."""
            if ranges is None:
                return max(0.0, eq - 0.18 * (sum(f_list) / len(f_list)))
            key = int(round(sum(f_list) / len(f_list) * 20))  # cache by 5% buckets
            if key not in eqc_cache:
                if not obs.board or len(obs.board) < 3:
                    eqc_cache[key] = eq
                else:
                    nr = [narrow(r, obs.board, obs.hole, keep_top=max(0.08, 1 - f), floor=0.15, temp=0.1)
                          for r, f in zip(ranges, f_list)]
                    eqc_cache[key] = equity(obs.hole, obs.board, opp_ranges=nr, iters=25000,
                                            time_limit=self._tl * 0.25, rng=self.rng,
                                            board_size=cfg.board_size)
            return eqc_cache[key]

        cands: List[Tuple[float, Action, float]] = []  # (ev, action, chips invested)
        if to_call > 0:
            call_amt = min(to_call, stack)
            Rc = 1.0 if (call_amt >= stack or last_street) else R
            ev_call = eq * Rc * (pot + call_amt) - call_amt - p["call_margin"] * (pot + call_amt)
            cands.append((0.0, Action.fold(), 0))
            cands.append((ev_call, Action.call(), call_amt))
            if obs.can_raise and others_can_act:
                bettor_bet = max(obs.bets[s] for s in opps)
                sizes = [0.75, 1.0]
                tos = sorted({size_to(obs, k) for k in sizes} | {obs.max_raise_to})
                for X in tos:
                    invest = X - my_bet
                    frac = (X - bettor_bet) / max(1, pot + to_call)
                    fl = [min(0.95, m.fold_prob(frac, preflop_street) * p["raise_fold_scale"] * p["bluff_scale"])
                          for m in models]
                    f = 1.0
                    for x in fl:
                        f *= x
                    ec = eq_called(fl)
                    Rr = 1.0 if (X >= obs.max_raise_to or last_street) else R
                    final_pot = pot + invest + min(X - bettor_bet, eff)
                    ev = f * pot + (1 - f) * (ec * Rr * final_pot - invest)
                    cands.append((ev, Action.raise_to(X), invest))
        else:
            ev_check = eq * R * pot
            cands.append((ev_check, Action.check(), 0))
            if obs.can_raise and others_can_act:
                sizes = [0.33, 0.5, 0.75, 1.0]
                if eff > pot * 2:
                    sizes.append(p["overbet"])
                tos = sorted({size_to(obs, k) for k in sizes} | {obs.max_raise_to})
                for X in tos:
                    invest = X - my_bet
                    frac = invest / max(1, pot)
                    fl = [min(0.95, m.fold_prob(frac, preflop_street) * p["bluff_scale"]) for m in models]
                    f = 1.0
                    for x in fl:
                        f *= x
                    ec = eq_called(fl)
                    Rb = 1.0 if (X >= obs.max_raise_to or last_street) else R
                    final_pot = pot + 2 * invest
                    ev = f * pot + (1 - f) * (ec * Rb * final_pot - invest)
                    cands.append((ev, Action.raise_to(X), invest))

        cands.sort(key=lambda t: t[0], reverse=True)
        best_ev, best, inv = cands[0]
        # commitment guard: don't stack off light when stacks are deep relative to the pot
        spr = eff / max(1, pot)
        if inv > 0.55 * (stack + 0) and spr > 2.5 and best.kind == RAISE:
            fl = [m.fold_prob(1.0, preflop_street) for m in models]
            if eq_called(fl) < p["commit_eq"]:
                for ev, a, i in cands[1:]:
                    if i <= 0.55 * stack or a.kind != RAISE:
                        best_ev, best, inv = ev, a, i
                        break
        self.last.update(eq=round(eq, 3), R=round(R, 3), path="ev",
                         cands=[(round(e, 1), str(a)) for e, a, _ in cands[:5]], choice=str(best))
        if DEBUG:
            print(f"[apex] h{obs.hand_id} {obs.street_name} {self.last}", file=sys.stderr)
        return best
