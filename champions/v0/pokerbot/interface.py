"""The contract between engine and bots. Adapters translate the official API to THIS.

Bots only ever see an ``Observation`` and return an ``Action``. Keep it that way:
it is what lets the same strategy code run in our simulator, in the official
engine (via pokerbot/adapters/), and in unit tests.

Raise semantics: ``Action("raise", X)`` means "make my total bet on this street X"
("raise TO"), never "raise BY". Adapters must convert if the official API differs.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .config import GameConfig

FOLD, CHECK, CALL, RAISE = "fold", "check", "call", "raise"


@dataclass(frozen=True)
class Action:
    kind: str            # fold | check | call | raise
    amount: int = 0      # raise: TOTAL street bet after the raise ("raise to")

    @staticmethod
    def fold() -> "Action":
        return Action(FOLD)

    @staticmethod
    def check() -> "Action":
        return Action(CHECK)

    @staticmethod
    def call() -> "Action":
        return Action(CALL)

    @staticmethod
    def raise_to(x: int) -> "Action":
        return Action(RAISE, int(x))

    def __str__(self) -> str:
        return f"{self.kind}({self.amount})" if self.kind == RAISE else self.kind


@dataclass
class ActionRecord:
    street: int
    seat: int
    kind: str            # fold | check | call | raise | post_sb | post_bb | post_ante
    amount: int          # chips put in by this action
    to: int = 0          # street bet total after the action (raise-to for raises)
    pot_before: int = 0  # pot (incl. all street bets) before the action


@dataclass
class Observation:
    hand_id: int
    seat: int
    n_players: int
    button: int
    street: int
    hole: List[int]
    board: List[int]
    stacks: List[int]            # chips behind (not yet committed)
    bets: List[int]              # committed this street
    contributed: List[int]       # committed this hand (incl. antes, blinds)
    pot: int                     # everything in the middle incl. current street bets
    folded: List[bool]
    all_in: List[bool]
    to_call: int
    min_raise_to: int
    max_raise_to: int
    can_check: bool
    can_call: bool
    can_raise: bool
    history: List[ActionRecord]
    player_ids: List[str]
    config: GameConfig
    time_left: Optional[float] = None       # seconds left on our clock, if the game has one
    hands_left: Optional[int] = None

    # ---- convenience ----
    @property
    def big_blind(self) -> int:
        return self.config.big_blind

    @property
    def my_stack(self) -> int:
        return self.stacks[self.seat]

    @property
    def active_opponents(self) -> List[int]:
        return [i for i in range(self.n_players) if i != self.seat and not self.folded[i]]

    @property
    def street_name(self) -> str:
        return self.config.street_name(self.street)

    def pot_odds(self) -> float:
        """Fraction of the final pot we must invest to call (break-even equity)."""
        if self.to_call <= 0:
            return 0.0
        c = min(self.to_call, self.my_stack)
        return c / (self.pot + c)

    def effective_stack(self) -> int:
        """Smallest of our stack and the biggest live opponent stack (chips behind + street bet)."""
        mine = self.stacks[self.seat] + self.bets[self.seat]
        opp = max((self.stacks[i] + self.bets[i] for i in self.active_opponents), default=0)
        return min(mine, opp)

    def street_actions(self, street: Optional[int] = None) -> List[ActionRecord]:
        s = self.street if street is None else street
        return [a for a in self.history if a.street == s and not a.kind.startswith("post")]

    def legal_kinds(self) -> List[str]:
        out = []
        if self.can_check:
            out.append(CHECK)
        else:
            out.append(FOLD)
        if self.can_call:
            out.append(CALL)
        if self.can_raise:
            out.append(RAISE)
        return out


@dataclass
class HandSummary:
    hand_id: int
    player_ids: List[str]
    button: int
    board: List[int]
    shown: Dict[int, List[int]]      # seat -> hole cards revealed at showdown
    history: List[ActionRecord]
    payoffs: List[int]               # chip delta per seat for this hand
    stacks_end: List[int]
    config: GameConfig
    my_seat: int = -1
    my_hole: List[int] = field(default_factory=list)
    stacks_start: List[int] = field(default_factory=list)


@dataclass
class MatchInfo:
    player_ids: List[str]
    seat: int
    config: GameConfig
    n_hands: Optional[int] = None


class Bot:
    """Base class. Override ``act``; optionally ``new_match`` and ``hand_over``."""

    name = "bot"

    def __init__(self, seed: Optional[int] = None, **kwargs):
        self.rng = random.Random(seed)

    def new_match(self, info: MatchInfo) -> None:
        pass

    def act(self, obs: Observation) -> Action:  # pragma: no cover - abstract
        raise NotImplementedError

    def hand_over(self, summary: HandSummary) -> None:
        pass
