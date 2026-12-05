"""Small helpers shared by bots."""
from __future__ import annotations

import random
from typing import Optional

from .. import preflop
from ..equity import equity
from ..interface import Action, Observation


def clamp(x: float, lo: int, hi: int) -> int:
    return int(max(lo, min(hi, round(x))))


def size_to(obs: Observation, frac_pot: float) -> int:
    """Raise-to amount for a bet/raise of ``frac_pot`` x (pot after calling)."""
    current = obs.bets[obs.seat] + obs.to_call
    target = current + frac_pot * (obs.pot + obs.to_call)
    return clamp(target, obs.min_raise_to, obs.max_raise_to)


def open_size_to(obs: Observation, bb_mult: float) -> int:
    """Preflop open/raise to ``bb_mult`` big blinds (or x the current bet when facing a raise)."""
    bb = obs.big_blind
    current = obs.bets[obs.seat] + obs.to_call
    target = bb * bb_mult if current <= bb else current * bb_mult
    return clamp(target, obs.min_raise_to, obs.max_raise_to)


def bet_or(obs: Observation, to: int) -> Action:
    if obs.can_raise:
        return Action.raise_to(clamp(to, obs.min_raise_to, obs.max_raise_to))
    return passive(obs)


def passive(obs: Observation) -> Action:
    if obs.can_check:
        return Action.check()
    return Action.call()


def check_fold(obs: Observation) -> Action:
    return Action.check() if obs.can_check else Action.fold()


def n_live_opps(obs: Observation) -> int:
    return len(obs.active_opponents)


def hole_strength(obs: Observation) -> float:
    """Preflop strength in [0,1] (1 = AA). Only meaningful for 2-card hands."""
    if len(obs.hole) != 2:
        return 0.5
    return preflop.strength(obs.hole[0], obs.hole[1])


def raw_equity(obs: Observation, iters: int = 300, rng: Optional[random.Random] = None) -> float:
    """Equity vs random hands of all live opponents (what naive bots use)."""
    n = max(1, n_live_opps(obs))
    if not obs.board and len(obs.hole) == 2 and not obs.config.omaha:
        return preflop.equity_vs_random(obs.hole[0], obs.hole[1], n)
    return equity(obs.hole, obs.board, n_opp=n, iters=iters, rng=rng,
                  board_size=obs.config.board_size, omaha=obs.config.omaha,
                  opp_hole_n=obs.config.hole_cards)
