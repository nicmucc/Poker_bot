"""Run matches between bot specs, optionally in DUPLICATE mode.

Duplicate poker: the same card sequence is played once per seating rotation
(HU: A/B then B/A). Each bot holds every seat's cards once, so card luck
cancels and variance drops several-fold. Always use it for A/B decisions.

Stack modes (GameConfig.reset_stacks):
  True  -> every hand starts at starting_stack (cash/bankroll scoring)
  False -> stacks carry over; busted bots leave; ends at n_hands or one survivor
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from pokerbot.config import GameConfig
from pokerbot.engine import Engine
from pokerbot.interface import MatchInfo

from .registry import make_bot


@dataclass
class MatchResult:
    labels: List[str]
    n_hands: int
    per_hand: Dict[str, List[float]]          # per hand index, bb, averaged over rotations
    final_chips: Dict[str, float]             # elimination mode: avg final stack over rotations
    errors: Dict[str, int] = field(default_factory=dict)
    timeouts: Dict[str, int] = field(default_factory=dict)
    avg_think_ms: Dict[str, float] = field(default_factory=dict)
    max_think_ms: Dict[str, float] = field(default_factory=dict)
    bust_order: List[List[str]] = field(default_factory=list)

    def bb100(self, label: str) -> float:
        xs = self.per_hand[label]
        return 100 * sum(xs) / max(1, len(xs))


def unique_labels(specs: Sequence[str]) -> List[str]:
    out, seen = [], {}
    for s in specs:
        seen[s] = seen.get(s, 0) + 1
    cnt: Dict[str, int] = {}
    for s in specs:
        if seen[s] > 1:
            cnt[s] = cnt.get(s, 0) + 1
            out.append(f"{s}#{cnt[s]}")
        else:
            out.append(s)
    return out


def run_match(specs: Sequence[str], config: GameConfig, n_hands: int, seed: int = 0,
              duplicate: bool = True, action_timeout: Optional[float] = None,
              clock: Optional[float] = None) -> MatchResult:
    n = len(specs)
    assert n == config.n_players, f"{n} specs for a {config.n_players}-player config"
    labels = unique_labels(specs)
    rotations = [[(j + k) % n for j in range(n)] for k in range(n)] if duplicate else [list(range(n))]
    bb = config.big_blind

    tables = []
    for t, rot in enumerate(rotations):
        bots = [make_bot(specs[rot[j]], seed=seed * 7919 + t * 104729 + j) for j in range(n)]
        ids = [labels[rot[j]] for j in range(n)]
        for j, b in enumerate(bots):
            b.new_match(MatchInfo(player_ids=ids, seat=j, config=config, n_hands=n_hands))
        tables.append(dict(rot=rot, bots=bots, ids=ids, stacks=[config.starting_stack] * n,
                           alive=[True] * n, clocks=([clock] * n if clock else None),
                           engine=Engine(config, action_timeout=action_timeout), busted=[]))

    per_hand = {lab: [0.0] * n_hands for lab in labels}
    played = 0
    for h in range(n_hands):
        any_played = False
        for tb in tables:
            alive_seats = [j for j in range(n) if tb["alive"][j]]
            if len(alive_seats) < 2:
                continue
            any_played = True
            eng: Engine = tb["engine"]
            eng.hands_left = n_hands - h
            bots = [tb["bots"][j] for j in alive_seats]
            ids = [tb["ids"][j] for j in alive_seats]
            stacks = [config.starting_stack if config.reset_stacks else tb["stacks"][j] for j in alive_seats]
            button = h % len(alive_seats)
            clocks = [tb["clocks"][j] for j in alive_seats] if tb["clocks"] else None
            deck_rng = random.Random(seed * 1_000_003 + h)
            summary = eng.play_hand(bots, ids, stacks, button, deck_rng, hand_id=h, clocks=clocks)
            for k, j in enumerate(alive_seats):
                per_hand[tb["ids"][j]][h] += summary.payoffs[k] / bb / len(tables)
                if clocks:
                    tb["clocks"][j] = clocks[k]
                if not config.reset_stacks:
                    tb["stacks"][j] = summary.stacks_end[k]
                    if tb["stacks"][j] <= 0:
                        tb["alive"][j] = False
                        tb["busted"].append(tb["ids"][j])
        if not any_played:
            break
        played = h + 1

    per_hand = {k: v[:played] for k, v in per_hand.items()}
    final = {lab: 0.0 for lab in labels}
    for tb in tables:
        for j in range(n):
            final[tb["ids"][j]] += tb["stacks"][j] / len(tables)
    res = MatchResult(labels=labels, n_hands=played, per_hand=per_hand, final_chips=final,
                      bust_order=[tb["busted"] for tb in tables])
    think = {lab: 0.0 for lab in labels}
    dec = {lab: 0 for lab in labels}
    for tb in tables:
        e: Engine = tb["engine"]
        for lab in labels:
            res.errors[lab] = res.errors.get(lab, 0) + e.errors.get(lab, 0)
            res.timeouts[lab] = res.timeouts.get(lab, 0) + e.timeouts.get(lab, 0)
            think[lab] += e.think_time.get(lab, 0.0)
            dec[lab] += e.decisions.get(lab, 0)
            res.max_think_ms[lab] = max(res.max_think_ms.get(lab, 0.0), 1000 * e.max_think.get(lab, 0.0))
    for lab in labels:
        res.avg_think_ms[lab] = 1000 * think[lab] / dec[lab] if dec[lab] else 0.0
    return res
