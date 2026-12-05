"""Never crash, never time out, never act illegally. Every bot action goes through here.

In a tournament a single exception or timeout usually means an auto-fold (or a
disqualification). A mediocre bot that always acts legally beats a brilliant
bot that crashes once per 1000 hands.
"""
from __future__ import annotations

import os
import sys
import time
import traceback
from typing import Callable, Optional

from .interface import CALL, CHECK, FOLD, RAISE, Action, Observation

DEBUG = bool(os.environ.get("POKERBOT_DEBUG"))


def legalize(a: Optional[Action], obs: Observation) -> Action:
    """Map any proposed action onto the closest legal one."""
    if a is None or not isinstance(a, Action):
        return Action.check() if obs.can_check else Action.fold()
    k = a.kind
    if k == RAISE:
        if obs.can_raise:
            amt = int(a.amount)
            amt = max(obs.min_raise_to, min(obs.max_raise_to, amt))
            return Action.raise_to(amt)
        k = CALL  # can't raise -> call
    if k == CALL:
        if obs.can_call:
            return Action.call()
        if obs.can_check:
            return Action.check()
        return Action.fold()
    if k == CHECK:
        if obs.can_check:
            return Action.check()
        return Action.fold()
    if k == FOLD:
        return Action.check() if obs.can_check else Action.fold()
    return Action.check() if obs.can_check else Action.fold()


def safe_act(fn: Callable[[Observation], Action], obs: Observation,
             fallback: Optional[Callable[[Observation], Action]] = None) -> Action:
    try:
        return legalize(fn(obs), obs)
    except Exception:
        if DEBUG:
            traceback.print_exc(file=sys.stderr)
        if fallback is not None:
            try:
                return legalize(fallback(obs), obs)
            except Exception:
                pass
        return Action.check() if obs.can_check else Action.fold()


class TimeBudget:
    """Per-decision thinking budget.

    If the game exposes a clock (obs.time_left) we spend a fraction of what is
    left per remaining decision; otherwise a fixed default. ``hard_cap`` protects
    against per-action timeouts.
    """

    def __init__(self, default: float = 0.04, hard_cap: float = 0.25, reserve: float = 0.15,
                 decisions_per_hand: float = 2.5):
        self.default = default
        self.hard_cap = hard_cap
        self.reserve = reserve
        self.dph = decisions_per_hand

    def for_decision(self, obs: Observation, weight: float = 1.0) -> float:
        b = self.default
        if obs.time_left is not None:
            hands_left = obs.hands_left if obs.hands_left else 500
            usable = max(0.0, obs.time_left * (1 - self.reserve))
            b = min(b * 3, usable / max(1.0, hands_left * self.dph))
        return max(0.002, min(self.hard_cap, b * weight))


class Stopwatch:
    def __init__(self):
        self.t0 = time.perf_counter()

    def elapsed(self) -> float:
        return time.perf_counter() - self.t0
