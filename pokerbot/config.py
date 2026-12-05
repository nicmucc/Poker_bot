"""Game configuration: every rule that might change in the event's variant lives here.

On event day the rules-analyst agent maps the official rules onto a GameConfig
(see docs/RULES.md). If a rule can't be expressed here, extend this dataclass and
the engine together and add a test in tests/test_engine.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Optional, Tuple


@dataclass
class GameConfig:
    n_players: int = 2                       # seats at the table (2 = heads-up)
    starting_stack: int = 400                # chips per player at hand/match start
    small_blind: int = 1
    big_blind: int = 2
    ante: int = 0                            # per-player ante (dead money, not a bet)
    hole_cards: int = 2                      # cards per player
    board_cards: Tuple[int, ...] = (0, 3, 1, 1)  # cards dealt at the start of each street
    bet_limit: str = "nolimit"               # "nolimit" | "potlimit" | "limit"
    max_raises_per_street: Optional[int] = None  # None = unlimited (limit defaults to 4)
    reset_stacks: bool = True                # True: cash/duplicate style; False: stacks carry over
    omaha: bool = False                      # evaluator: exactly 2 hole + 3 board
    min_rank: int = 0                        # 0 = full deck; 4 = short deck (6+), ranks 2-5 removed
    variant_notes: str = ""                  # free text: anything non-standard

    @property
    def n_streets(self) -> int:
        return len(self.board_cards)

    @property
    def board_size(self) -> int:
        return sum(self.board_cards)

    def street_name(self, street: int) -> str:
        if self.board_cards == (0, 3, 1, 1):
            return ("preflop", "flop", "turn", "river")[street]
        return f"street{street}"

    def deck(self):
        return [c for c in range(52) if (c >> 2) >= self.min_rank]

    def stack_bb(self) -> float:
        return self.starting_stack / self.big_blind

    def to_dict(self) -> dict:
        return asdict(self)


HEADS_UP = GameConfig()
SIX_MAX = GameConfig(n_players=6)
